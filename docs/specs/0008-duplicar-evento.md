# Spec 0008: Duplicar evento (API y botón)  ·  Issue #22

## Objetivo
La persona organizadora repite una función sin rearmarla: desde la lista de eventos toca «Duplicar» y llega a un borrador nuevo con la misma configuración, los mismos lugares y los mismos gastos, al que solo le falta la fecha (RN-6).

## Alcance
- Incluye:
  - Caso de uso y ruta para duplicar un evento propio en cualquier estado, con su caso en la prueba de aislamiento (RN-1, RNF-2).
  - Copia de los lugares activos y los gastos vigentes en filas nuevas (RN-7), con el registro `creado` de cada gasto copiado (RN-31).
  - Botón «Duplicar» en cada tarjeta de la lista, que abre el borrador nuevo con un aviso de lo que falta.
  - Contrato y tipos regenerados (ADR 0011). Docs: `requerimientos.md`, `modelo-datos.md` y `arquitectura.md`.
- Fuera de alcance:
  - Botón en el detalle del evento, elegir qué se copia o poner la fecha al duplicar.
  - Guardar o mostrar de qué evento salió el duplicado, y borrar o archivar borradores.

## Diseño

### Decisiones de la entrevista
| Tema | Decisión | Por qué |
| --- | --- | --- |
| Nombre | El mismo, sin «(copia)» | Lo normal es repetir la función en otra fecha. El enlace público se forma con el nombre y no cambia después |
| Descripción | Se copia; se aclara en RN-6 | Evita reescribirla en cada función. Si menciona una fecha, se corrige en el borrador |
| Reintentos | Sin clave por intento: ante la duda, se relee la lista y se avisa | Igual que al crear un evento, y sin migración. Un borrador de más no afecta cobros |
| Al tocar | Duplica de inmediato, sin confirmación | No es destructivo (RNF-11) y abre el resultado |

Decisiones tomadas al escribir la spec:

| Tema | Decisión | Por qué |
| --- | --- | --- |
| Estado y fecha del original | Se duplica en borrador, publicado, en pausa y ya pasado | Lo más común es repetir una función que ya ocurrió |
| Bloqueo | El original se lee con `evento_bloqueado` (ADR 0004) | Lugares y gastos se editan con ese mismo bloqueo: la copia no sale a medias |
| `vencer_pendientes` | No se llama | Copiar no depende de la ocupación: un lugar ocupado se copia y nace libre |
| Historial del gasto copiado | `creado`, con `{concepto, monto}` y actor `organizadora` | Lo pide la spec 0007: el historial del duplicado explica su total. No es copiar el historial del original |
| Etiquetas internas de entrada general | Se copian tal cual, aunque haya huecos | Quien compra no las ve y el cupo es el número de lugares activos (ADR 0005) |

### Qué se copia
| Entidad | Se copia | No se copia |
| --- | --- | --- |
| Evento | `cuenta`, `nombre`, `descripcion`, `modalidad`, `filas`, `columnas`, `precio_base`, `max_por_apartado`, `vigencia_horas`, `prorroga_horas`, `pregunta_nota` | `id`, `slug_publico` (recibe el suyo), `estado` (nace `borrador`), `inicio`, `cierre_apartados`, `creado_en` |
| Lugar, solo activos | `etiqueta`, `etiqueta_normalizada`, `fila`, `columna`, `precio` (nulo sigue siendo el precio base, RN-12) | `id`, `evento`, `activo` (nace activo) |
| Gasto, solo vigentes | `concepto`, `monto` | `id`, `evento`, `anulado` (nace vigente), `clave_intento` (nula) |

No se copian apartados, ventas, asignaciones, llegadas ni registros del historial. Al no tener apartados, el duplicado permite cambiar de modalidad (RN-8).

### Contrato
`POST /api/admin/eventos/{id}/duplicar/`, nombre `admin-evento-duplicar`, sin cuerpo (si llega, se ignora).

| Código | Caso |
| --- | --- |
| 201 `Evento` | El duplicado, con la misma forma que al crear. Cada petición crea uno nuevo |
| 401 · 403 | Sin sesión · CSRF |
| 404 | No existe o es de otra cuenta, con la misma respuesta (RN-1) |

Otros métodos: 405. No hay 400 ni 409: todo evento guardado se puede duplicar.

### Datos
Sin migraciones ni campos nuevos.

### Caso de uso (`aplicacion/duplicar.py`)
**`duplicar_evento(cuenta, evento_id, ahora=None) -> Evento`**, todo en una transacción:
1. `evento_bloqueado(cuenta, evento_id)`; si no es de la cuenta, `EventoNoEncontrado`.
2. `crear_evento(...)` con los campos copiados, sin inicio ni cierre: valida, genera el slug y reintenta si choca.
3. Fija `modalidad`, `filas` y `columnas`.
4. `copiar_lugares` y `copiar_gastos`, por `id` ascendente para conservar el orden de las listas, con `bulk_create`.

El número de consultas es fijo, sin importar cuántos lugares o gastos haya.

### Pantalla
**Lista (`Eventos.tsx`)**
- Cada tarjeta tiene un botón «Duplicar», cuyo nombre accesible incluye el evento («Duplicar Función de marzo»).
- Mientras duplica, el botón tocado dice «Duplicando…» y todos los «Duplicar» quedan bloqueados.
- Con el 201 abre `/admin/eventos/<nuevo>`.
- Si falla, el mensaje sale en esa tarjeta, arriba del botón, y recibe el foco: al releer, el borrador nuevo puede entrar más arriba y sacar la tarjeta de la vista.

| Caso | Mensaje |
| --- | --- |
| Red o 5xx, con la lista releída | «No pudimos confirmar si se duplicó. Busca un borrador nuevo sin fecha en tus eventos antes de intentarlo otra vez.» |
| Red o 5xx, y la lista no se pudo releer | «No pudimos confirmar si se duplicó ni actualizar tus eventos. Recarga la página antes de intentarlo otra vez.» |
| Red o 5xx, sin conexión | «No hay conexión. Cuando vuelva, revisa si ya hay un borrador nuevo antes de intentarlo otra vez.» |
| Cualquier otro | El mensaje del servidor |

- Tras un fallo dudoso, los botones siguen bloqueados hasta que termina el intento de releer la lista.
- Si la persona sale y vuelve a la lista:
  - Con el duplicado en curso: «Duplicando tu evento…» arriba de la lista y los botones bloqueados. Al terminar no la mueve de pantalla: dice «Duplicamos Función de marzo.» con el enlace «Abrir el duplicado». El aviso recibe el foco.
  - Si falló sin que lo viera: el mensaje de la tabla sale arriba de la lista, una vez que la lista cargó, y recibe el foco. Si es el mensaje del servidor, va precedido de «No pudimos duplicar tu evento.»: ahí no se ve de qué botón vino. Si la sesión caducó entretanto, su error ya se borró y se trata como dudoso.
  - «Abrir el duplicado» también lleva al aviso del detalle.

**Detalle (`EventoDetalle.tsx`)**
- Al llegar desde «Duplicar» (estado de navegación) y sin fecha de inicio, muestra arriba «Este es tu evento duplicado. Ponle fecha de inicio y revisa sus datos antes de publicarlo.». Hace falta porque el nombre es idéntico al del original.
- El aviso recibe el foco al abrir: queda a la vista aunque la lista estuviera desplazada, y los lectores de pantalla lo leen. Desaparece con el primer cambio o acción, como los demás avisos, y no vuelve con «Atrás» ni al recargar.

### Archivos e interfaces
- `backend/sala_llena/aplicacion/duplicar.py` (nuevo): `duplicar_evento`.
- `backend/sala_llena/aplicacion/lugares.py`: `copiar_lugares(cuenta, origen, destino)`.
- `backend/sala_llena/aplicacion/gastos.py`: `copiar_gastos(cuenta, origen, destino, ahora)`, con un solo `registrar_en_historial` para todos.
- `backend/sala_llena/api/eventos.py`: `VistaDuplicar`. `api/urls.py`: la ruta.
- `frontend/src/api/eventos.ts`:
  - `useDuplicarEvento()` con `useGuardar`: recibe el `id` del original; `destino` es `claveEvento` del nuevo; `releer` y `relacionadas`, la lista.
  - Clave de guardado propia, `["eventos", "duplicar"]`: con `claveEventos`, «Crear evento» tomaría el duplicado como suyo y lo abriría.
  - La consulta de la lista se separa en `consultaEventos` para usarla en `releer`.
- `frontend/src/api/guardado.ts`: `useGuardadoPrevio` devuelve también el `error` del fallo, se exporta `esDudoso` (red o 5xx) y `releidaBasta` evita pedir dos veces la lista tras un fallo dudoso.
- `frontend/src/paginas/admin/Eventos.tsx`, `Eventos.module.css` y `EventoDetalle.tsx`: lo descrito, con `useSinActualizar` para saber si la lista se releyó.
- `frontend/src/api/openapi.yaml` y `esquema.d.ts`: regenerados con `bash scripts/contrato`.
- Docs:
  - `requerimientos.md`, RN-6: se copian también el nombre y la descripción; se duplica un evento en cualquier estado; solo los lugares activos y los gastos vigentes; cada vez que se duplica se crea otro borrador.
  - `modelo-datos.md`: cada gasto copiado lleva su registro `creado`.
  - `arquitectura.md`: respuesta de `duplicar` y pantalla.
- Dependencias nuevas: ninguna.

### Pruebas (se escriben antes que el código y citan su regla)
- `tests/aplicacion/test_duplicar.py` (RN-6, RN-7):
  - Copia cada campo de la tabla, con valores distintos a los de defecto; nace en borrador, sin fechas y con otro slug.
  - Una prueba compara la tabla con los campos de `Evento`, `Lugar` y `Gasto`: un campo nuevo la hace fallar hasta decidir si se copia.
  - Numerada con pasillos y precios propios; entrada general con huecos en las etiquetas; evento sin lugares configurados; cuadrícula sin lugares.
  - No copia lugares inactivos ni gastos anulados, y un original sin gastos da un duplicado sin gastos.
  - Con ventas, un apartado pendiente y llegadas en el original: el duplicado tiene todo libre, `modalidad_editable` es verdadero, y el original no cambia en ninguna tabla.
  - Independencia: editar o anular un gasto y cambiar lugares en uno no toca al otro, en ambos sentidos.
  - Funciona en borrador, publicado, en pausa y pasado; duplicar un duplicado, también.
  - RN-31: un `creado` por gasto copiado, en el evento nuevo, y nada más.
  - RN-1: evento de otra cuenta → `EventoNoEncontrado`, sin crear nada.
  - Si falla la copia de gastos, no queda evento ni lugares.
  - Mismo número de consultas con 1 y con 500 lugares, y con 1 y con 50 gastos.
- `tests/aplicacion/test_concurrencia.py`: duplicar mientras otra petición cambia la cuadrícula da siempre la anterior completa o la nueva completa, nunca una mezcla.
- `tests/api/test_eventos.py`: 201 con la forma de `Evento`, cuerpo ignorado, dos peticiones crean dos eventos, 404 y 405.
- `tests/api/test_aislamiento.py`: `admin-evento-duplicar` en `AISLADAS`, tipo `detalle`; `estado` incluye lugares, gastos, historial y el total de eventos, para detectar una copia creada antes del 404.
- `frontend/src/paginas/admin/eventos.test.tsx`:
  - Duplicar envía un solo `POST` al evento de esa tarjeta, bloquea los demás botones y abre el nuevo con el aviso enfocado.
  - Los tres mensajes de fallo dudoso y el de otro error, en la tarjeta tocada.
  - Volver con uno en curso (enlace, sin cambiar de pantalla) y con uno que falló sin verse.
  - Con un duplicado en curso, «Crear evento» muestra su formulario y no abre el duplicado.
  - El aviso del detalle no sale si el evento ya tiene inicio ni al abrirlo desde la lista.

## Casos borde
- La respuesta se pierde pero el duplicado se creó: aparece en la lista releída, en el grupo sin fecha, y el aviso pide buscarlo. Repetir sin revisar crea otro borrador.
- Doble toque: el botón se bloquea con el primero. Desde dos dispositivos se crean dos, y es válido.
- La cuenta no tiene datos de cobro: se duplica igual; solo hacen falta para publicar (RN-4).
- El original se edita después de duplicar: el duplicado no cambia.
- Cuadrícula de 50 × 50 llena: se copian los 2,500 lugares en una sola petición.
- La sesión caduca mientras duplica: manda al inicio de sesión y, al volver, el duplicado está en la lista si se creó.
- El 201 llega pero la lista tarda en releerse: el botón sigue en «Duplicando…» hasta que termina y después abre el nuevo.
- Un nombre de 120 caracteres sin espacios no provoca desplazamiento horizontal a 360 px en la tarjeta ni en sus avisos (RNF-4).

## Verificación de punta a punta
1. `bash scripts/check` en verde.
2. API, con `docker compose up`, la sesión de la spec 0002 (`$J`, `$T`) y un evento suyo `<id>` en borrador, con inicio y descripción, sin lugares ni gastos:
   ```bash
   api() { curl -s -c $J -b $J -X $1 -H "X-CSRFToken: $T" -H "Content-Type: application/json" \
     -w "\n%{http_code}\n" ${3:+--data-binary "$3"} localhost:8000/api/admin/eventos/$2; }
   C1=11111111-1111-4111-8111-111111111111; C2=22222222-2222-4222-8222-222222222222
   C3=33333333-3333-4333-8333-333333333333
   api PUT <id>/lugares/ '{"modalidad":"numerada","filas":1,"columnas":3,"lugares":[
     {"fila":0,"columna":0,"etiqueta":"A1"},{"fila":0,"columna":2,"etiqueta":"A2","precio":"200"}]}'
   api POST <id>/gastos/ "{\"clave\":\"$C1\",\"concepto\":\"Renta\",\"monto\":\"5000\"}"
   api POST <id>/gastos/ "{\"clave\":\"$C2\",\"concepto\":\"Sonido\",\"monto\":\"800\"}"
   api POST <id>/gastos/<id de Sonido>/anular/
   api POST <id>/ventas/ "{\"clave\":\"$C3\",\"tipo\":\"efectivo\",\"nombre\":\"Luz\",\"lugares\":[<id de A1>]}"
   api POST <id>/duplicar/          # 201: otro id y slug, "borrador", inicio y cierre nulos, misma descripción
   api GET <nuevo>/lugares/         # 200: A1 y A2 (200.00) con otros id, pasillo en medio, ocupados 0, modalidad_editable true
   api GET <nuevo>/gastos/          # 200: solo Renta, total "5000.00"
   api GET <nuevo>/ventas/          # 200: ninguna
   api PATCH <nuevo>/gastos/<id de su Renta>/ '{"monto":"6000"}'
   api GET <id>/gastos/             # 200: la Renta original sigue en "5000.00"
   api GET <id>/duplicar/           # 405
   ```
3. Historial del duplicado:
   ```bash
   docker compose exec -T web uv run python manage.py shell -c "from sala_llena.models import RegistroHistorial as R; [print(r.entidad, r.accion, r.actor, r.datos) for r in R.objects.filter(evento_id=<nuevo>).order_by('id')]"
   # gasto creado (Renta 5000.00) y gasto editado (5000.00 → 6000.00): nada de la venta ni de Sonido
   ```
4. Aislamiento con la segunda cuenta de la spec 0002 (`$K`, `$T2`): `POST <id>/duplicar/` da 404 con el mismo cuerpo que `999999`, y ninguna cuenta tiene un evento de más.
5. Pantalla con `run-sala-llena`, a 360, 768 y 1280 px, con `noscroll` y `errors`:
   - Con varios eventos, duplicar uno de abajo: abre el borrador y el aviso se ve sin desplazar la pantalla.
   - `retener` y `soltar … perdida` sobre `POST /api/admin/eventos/*/duplicar/`: el aviso sale en la tarjeta y el borrador nuevo ya está en la lista.
   - `retener`, ir a «Crear evento», volver y `soltar`: sale «Abrir el duplicado» y el enlace funciona.
6. Evidencia: salidas de los pasos 2 a 4 y capturas del 5 en `.evidencia/22/`, listadas en el PR.

## Progreso (solo si dura varias sesiones)
