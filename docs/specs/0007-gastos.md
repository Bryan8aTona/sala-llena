# Spec 0007: Gastos del evento (API y pantalla)  ·  Issue #21

## Objetivo
La persona organizadora lleva la lista de gastos de cada evento (concepto y monto): los agrega, los corrige y los anula, y ve cuánto suman los vigentes (RN-7). Ese total alimenta el punto de equilibrio (RN-27, #31).

## Alcance
- Incluye:
  - Modelo `Gasto` con sus restricciones y su migración.
  - API para listar con total, agregar, editar y anular, con sus casos en la prueba de aislamiento (RN-1, RNF-2).
  - Clave por intento: repetir el alta de un gasto no lo suma dos veces.
  - Historial de cada alta, edición y anulación (RN-31).
  - Pantalla `/admin/eventos/:id/gastos`, enlazada desde el evento, con confirmación al anular (RNF-11).
  - Contrato y tipos regenerados (ADR 0011). Docs: `requerimientos.md`, `modelo-datos.md` y `arquitectura.md`.
- Fuera de alcance:
  - Cobrado, diferencia y punto de equilibrio: #31. Ver el historial y los gastos anulados: #32. Copiar gastos al duplicar: #22.
  - Deshacer una anulación (se agrega el gasto otra vez), y categorías, fechas o comprobantes de gastos.

## Diseño

### Decisiones de la entrevista
| Tema | Decisión | Por qué |
| --- | --- | --- |
| Reintentos | Cada alta lleva una `clave` (UUID) por intento, como en ventas | Con mala señal, repetir el alta sumaría el gasto dos veces y descuadraría el punto de equilibrio |
| Anulados | La lista solo trae los vigentes | Cuadra con el total. Hasta #32 los anulados no se ven en la aplicación |
| Historial | Guarda concepto y monto; al editar, el valor anterior y el nuevo de lo que cambió | El historial se entiende solo y no se pierde el concepto original. Un nombre escrito en el concepto queda ahí de forma permanente (se anota en #5) |
| Edición | En la misma fila, con «Guardar» y «Cancelar» | El alta queda siempre arriba y no se confunde con editar |

Decisiones tomadas al escribir la spec:

| Tema | Decisión | Por qué |
| --- | --- | --- |
| Estado del evento | Se agregan, editan y anulan gastos en cualquier estado y fecha | Hay gastos antes de publicar y después de la función |
| Editar un gasto anulado | 409, sin cambios | Pudo anularse en otra pestaña; responder 200 haría creer que vuelve a sumar |
| Editar sin cambiar nada, o anular dos veces | 200, sin registro en el historial | No hubo cambio; un doble toque no es un error |
| Dos ediciones simultáneas | Se ordenan con el bloqueo del evento; queda la última, y el historial tiene ambas | Una cuenta la usa una persona o pocas; no justifica control de versiones |
| `vencer_pendientes` | No se llama | Un gasto no toca la ocupación (ADR 0004), igual que `editar_evento` |

### Contrato
| Método y ruta | Nombre | Respuestas |
| --- | --- | --- |
| `GET /api/admin/eventos/{id}/gastos/` | `admin-evento-gastos` | 200 `Gastos` · 401 · 404 |
| `POST /api/admin/eventos/{id}/gastos/` | `admin-evento-gastos` | 201 `Gasto` · 200 `Gasto` (clave repetida) · 400 · 401 · 403 CSRF · 404 · 409 |
| `PATCH /api/admin/eventos/{id}/gastos/{gasto_id}/` | `admin-gasto` | 200 `Gasto` · 400 · 401 · 403 · 404 · 409 |
| `POST /api/admin/eventos/{id}/gastos/{gasto_id}/anular/` | `admin-gasto-anular` | 200 `Gasto` · 401 · 403 · 404 |

Otros métodos: 405 (no hay `DELETE`: nada se borra). Un evento o gasto de otra cuenta, y un gasto de otro evento, responden el mismo 404 que un id inexistente (RN-1). `anular` no recibe cuerpo.

```json
Gasto   {"id": 7, "concepto": "Renta", "monto": "5000.00", "anulado": false}
Gastos  {"gastos": [Gasto, …], "total": "5000.00"}
POST    {"clave": "0b6f…", "concepto": "Renta", "monto": "5000"}
PATCH   {"concepto": "Renta de la sala", "monto": "5500"}
```

- `Gastos.gastos`: solo vigentes, el más reciente primero (`id` descendente). `total` es la suma de los vigentes, con dos cifras; sin gastos, `"0.00"`. Lo calcula el servidor: la pantalla no suma.
- `total` admite más cifras que un `monto` (`max_digits=20` frente a 10, `decimal_places=2`): no hay límite de gastos por evento, y una suma que no quepa daría un 500 al listar, con los gastos ya guardados.
- `clave`: UUID obligatorio, único por evento. `concepto`: obligatorio, sin espacios alrededor, hasta 120. `monto`: mayor que cero, hasta 99,999,999.99, con dos decimales como máximo; más decimales se rechazan, no se redondean (RNF-8).
- `PATCH` acepta cualquier subconjunto de `concepto` y `monto`; un cuerpo vacío no cambia nada.

### Mensajes (RNF-10)
| Código y campo | Caso | Mensaje |
| --- | --- | --- |
| 400 `clave` | Falta o no es UUID | «No pudimos identificar este gasto. Recarga la página.» |
| 400 `concepto` | Falta, nulo o vacío | «Escribe el concepto del gasto.» |
| 400 `concepto` | Más de 120 | «El concepto puede tener hasta 120 caracteres.» |
| 400 `monto` | Falta, nulo o no es un número | «Escribe un monto válido, por ejemplo 1500.00.» |
| 400 `monto` | Cero o negativo | «El monto debe ser mayor que cero.» |
| 400 `monto` | Más de dos decimales | «Usa como máximo dos decimales.» |
| 400 `monto` | Más de 8 cifras enteras | «El monto es demasiado alto.» |
| 409 | Editar un gasto anulado | «Este gasto está anulado y ya no se puede editar.» |
| 409 | Misma `clave`, otros datos | «Este gasto ya se registró con otros datos.» |

Los 400 llevan una lista de mensajes por campo. Ambos 409 tienen la forma `{"detail": "…", "gasto": Gasto}`, con el gasto como está guardado.

### Datos
Migración `backend/sala_llena/migrations/0006_gasto.py`, generada con `makemigrations`; solo crea la tabla.

| Campo | Tipo | Reglas |
| --- | --- | --- |
| `evento` | FK → Evento, `PROTECT` | — |
| `concepto` | texto ≤ 120 | CHECK no vacío |
| `monto` | `DecimalField(10, 2)` | CHECK > 0 |
| `anulado` | booleano, `false` por defecto | — |
| `clave_intento` (nuevo frente a `modelo-datos.md`) | UUID nulo | Único (`evento`, `clave_intento`). Nulo en los gastos copiados al duplicar (#22) |

No lleva fecha: la hora de cada cambio está en el historial. `Entidad.GASTO` y las acciones `creado`, `editado` y `anulado` ya existen.

### Casos de uso (`aplicacion/gastos.py`)
Las tres escrituras abren una transacción, bloquean el evento con `evento_bloqueado` y anotan el historial con actor `organizadora`.

- **`agregar_gasto(cuenta, evento_id, clave, concepto, monto, ahora=None) -> tuple[Gasto, bool]`**: valida. Si la `clave` ya existe en el evento y coinciden concepto y monto actuales, devuelve ese gasto (aunque esté anulado; no lo revive); si no coinciden, `GastoYaRegistrado`. Si es nueva, lo crea. Historial: `{concepto, monto}`.
- **`editar_gasto(cuenta, evento_id, gasto_id, cambios, ahora=None) -> Gasto`**: anulado → `GastoAnulado`. Si algo cambió, guarda y anota `{"anterior": {…}, "nuevo": {…}}` solo con los campos que cambiaron.
- **`anular_gasto(cuenta, evento_id, gasto_id, ahora=None) -> Gasto`**: marca `anulado`. Historial: `{concepto, monto}`.
- **`listar_gastos(cuenta, evento_id) -> ListaDeGastos`** (`gastos`, `total`): dos consultas, sin importar cuántos gastos haya.

Los montos van al historial como texto con dos cifras (`"5000.00"`), nunca como número de JSON (RNF-8).

### Pantalla
`/admin/eventos/:id/gastos`, con enlace «Gastos» en el detalle del evento y «Volver al evento».

- **Agregar:** concepto y monto (`inputMode="decimal"`), siempre arriba. Tras un 200 o 201 se limpia, avisa «Agregamos Renta: $5,000.00.» y el foco vuelve al concepto, para capturar varios seguidos. Si la respuesta es un gasto ya anulado, avisa «Este gasto ya se había anulado y no se agregó de nuevo. Si hace falta, agrégalo otra vez.» y conserva lo escrito.
- **Clave:** igual que en ventas. Se conserva tras cualquier error y cambia solo con un 200 o 201, o si la persona elige agregar otro.
- **409 «con otros datos»:** muestra el gasto guardado y dos botones: «Conservar el registrado» (limpia el formulario) y «Agregar otro aparte» (conserva lo escrito con clave nueva). «Agregar gasto» queda bloqueado hasta elegir. Si el guardado está vigente, añade «Si solo querías corregirlo, edítalo en la lista de abajo.»; si está anulado, «Ese gasto está anulado.» y el primer botón dice «Empezar otro gasto».
- **Lista:** total arriba («Total de gastos: $5,000.00») y cada gasto con concepto, monto, «Editar» y «Anular», cuyo nombre accesible incluye el concepto y el monto. Vacía: «Todavía no hay gastos.». Si la lista no se puede releer, se avisa «No pudimos actualizar la lista. Recarga la página antes de agregar otro.», para que nadie capture dos veces lo que sí se guardó.
- **Editar en la fila:** una a la vez. Abre con los valores guardados y el foco en el concepto; «Guardar» manda solo los campos que la persona cambió, para no revertir un cambio hecho desde otro dispositivo; «Cancelar» devuelve el foco a «Editar». Si falla, la fila sigue abierta con lo escrito y el error. Una recarga de la lista no pisa lo que se está escribiendo.
- **Anular:** `Confirmacion` en la fila, con «¿Anular el gasto Renta de $5,000.00? Dejará de sumar en el total.», «Sí, anular» y «No, conservar» (RNF-11).
- **El gasto ya no está vigente** (409 al editar, 404 al editar o anular): se lee de nuevo la lista y el mensaje sale arriba de ella, porque la fila desaparece.
- Mientras se guarda algo, lo demás queda bloqueado. Los guardados usan `useGuardar` y releen la lista al terminar. Al volver con uno en curso se espera; si falló sin verse, avisa «No pudimos confirmar tus últimos cambios. Revisa la lista de gastos antes de agregar otro.».

### Archivos e interfaces
- `backend/sala_llena/dominio/gastos.py` (nuevo): `CONCEPTO_MAX`, mensajes, `validar_gasto(concepto, monto) -> str` (devuelve el concepto sin espacios alrededor), `total_de_gastos(montos) -> Decimal` y `GastoInvalido(errores)`.
- `backend/sala_llena/datos/gastos.py` (nuevo): `Gasto` y su queryset (`ruta_cuenta = "evento__cuenta"`, `vigentes()`). Se exporta en `models.py`.
- `backend/sala_llena/aplicacion/gastos.py` (nuevo): lo anterior, más `GastoNoEncontrado`, `GastoAnulado` y `GastoYaRegistrado` (las dos últimas llevan el gasto).
- `backend/sala_llena/api/gastos.py` (nuevo): serializers, `VistaGastos`, `VistaGasto` y `VistaAnularGasto`. Reutiliza `PrecioField` con mensajes de monto y `ClaveField` de ventas. `api/urls.py`: las tres rutas.
- `frontend/src/api/gastos.ts` (nuevo): `useGastos`, `useAgregarGasto`, `useEditarGasto`, `useAnularGasto` y `ErrorGasto`.
- `frontend/src/lib/intento.ts` (nuevo): `nuevaClave` se mueve aquí desde `api/ventas.ts`, porque ya la usan dos pantallas.
- `frontend/src/paginas/admin/Gastos.tsx` y `Gastos.module.css` (nuevos); `App.tsx` (ruta) y `EventoDetalle.tsx` (enlace).
- `frontend/src/api/openapi.yaml` y `esquema.d.ts`: regenerados con `bash scripts/contrato`.
- Docs:
  - `requerimientos.md`, RN-7: el concepto es obligatorio (hasta 120) y el monto lleva como máximo dos decimales; se registran en cualquier estado del evento; repetir el envío del mismo registro no crea otro gasto; un gasto anulado no se edita, y anularlo de nuevo no cambia nada.
  - `modelo-datos.md`: `clave_intento`, los CHECK y qué guarda `datos` en un gasto.
  - `arquitectura.md`: rutas, 409 y pantalla.
- Dependencias nuevas: ninguna.

### Pruebas (se escriben antes que el código y citan su regla)
- `tests/dominio/test_gastos.py` (RN-7, RNF-8): 0.01 se acepta; cero, negativo, concepto vacío o de solo espacios se rechazan, y dos errores salen juntos. El total de 0.10 + 0.20 es exactamente 0.30 y el de una lista vacía, 0.00.
- `tests/datos/test_gastos.py`: la base rechaza monto 0, concepto vacío y la misma clave dos veces en un evento; acepta varias claves nulas y la misma clave en otro evento.
- `tests/aplicacion/test_gastos.py`:
  - RN-7: agregar, editar y anular cambian el total; un anulado deja de sumar y sale de la lista; funciona en borrador, publicado, en pausa y después del inicio.
  - Clave: repetida, con otros datos, y repetida tras editar o anular el gasto.
  - RN-31: `datos` y actor de cada acción; editar solo el monto no anota el concepto; editar sin cambios, anular dos veces y todo lo que falla no dejan registro. La fila anulada sigue en la base.
  - RN-1: gasto de otra cuenta y de otro evento → `GastoNoEncontrado`.
  - Listar hace las mismas consultas con 1 y con 50 gastos.
- `tests/aplicacion/test_concurrencia.py`: 10 altas simultáneas con la misma clave dejan un solo gasto y un solo registro en el historial.
- `tests/api/test_gastos.py`: códigos, formas y cada mensaje de la tabla; montos como texto con dos cifras; 405 en `DELETE`.
  - Con dos gastos de 99,999,999.99, `GET` responde 200 con `total` `"199999999.98"` (RNF-8).
- `tests/api/test_aislamiento.py`: las tres rutas en `AISLADAS`, tipo `detalle`; `estado` incluye gastos e historial.
- `frontend/src/paginas/admin/gastos.test.tsx`:
  - Agregar, editar y cancelar; errores por campo; el total es el del servidor.
  - Anular solo tras confirmar; «No, conservar» no envía nada (RNF-11).
  - La clave se repite tras un fallo de red y cambia tras un 201; las dos salidas del 409.
  - 409 y 404 al editar: el mensaje sigue visible sin la fila.
  - Volver con un guardado en curso y con uno que falló sin verse.

## Casos borde
- El alta se guardó pero la respuesta se perdió: la lista releída ya lo muestra; reintentar igual devuelve el mismo gasto; reintentar con otro monto abre la elección del 409.
- Dos gastos con el mismo concepto y monto, en intentos distintos: ambos valen y ambos suman.
- «1,500», «$1500» y «1500.555» se rechazan con su mensaje; no se adivina ni se redondea.
- Anular el gasto que muestra el aviso del 409: el aviso pasa a decir que está anulado.
- Se anula en otra pestaña mientras se edita aquí: 409, la fila desaparece y queda el mensaje.
- La suma de los vigentes pasa de 99,999,999.99: la lista responde con el total exacto y la pantalla lo muestra completo, sin desplazamiento horizontal a 360 px.
- Un concepto de 120 caracteres sin espacios no provoca desplazamiento horizontal a 360 px (RNF-4).

## Pendiente para otros issues
- #5: los conceptos de gasto quedan en el historial de forma permanente.
- #22: copia solo los vigentes, con `clave_intento` nula y su propio registro `creado`.
- #31: el total de gastos usa `vigentes()`.
- #32: los `datos` de un gasto son `{concepto, monto}`, o `{anterior, nuevo}` al editar.

## Verificación de punta a punta
1. `bash scripts/check` en verde.
2. API, con `docker compose up`, la sesión de la spec 0002 (`$J`, `$T`) y un evento suyo `<id>` sin gastos:
   ```bash
   api() { curl -s -c $J -b $J -X $1 -H "X-CSRFToken: $T" -H "Content-Type: application/json" \
     -w "\n%{http_code}\n" ${3:+--data-binary "$3"} localhost:8000/api/admin/eventos/<id>/gastos/$2; }
   C1=11111111-1111-4111-8111-111111111111; C2=22222222-2222-4222-8222-222222222222
   api POST "" "{\"clave\":\"$C1\",\"concepto\":\"Renta\",\"monto\":\"5000\"}"     # 201: monto "5000.00"
   api POST "" "{\"clave\":\"$C1\",\"concepto\":\"Renta\",\"monto\":\"5000\"}"     # 200: el mismo id
   api POST "" "{\"clave\":\"$C1\",\"concepto\":\"Renta\",\"monto\":\"5500\"}"     # 409 con `gasto`
   api POST "" "{\"clave\":\"$C2\",\"concepto\":\"Sonido\",\"monto\":\"0.10\"}"    # 201
   api POST "" "{\"clave\":\"$C2\",\"concepto\":\" \",\"monto\":\"0\"}"            # 400 en concepto y monto
   api GET ""                                          # 200: Sonido y Renta, total "5000.10"
   api PATCH "<id de Renta>/" '{"monto":"5500.55"}'     # 200
   api POST "<id de Sonido>/anular/"                    # 200: anulado true; repetirlo, igual
   api PATCH "<id de Sonido>/" '{"monto":"1"}'          # 409: «Este gasto está anulado…»
   api GET ""                                          # 200: solo Renta, total "5500.55"
   ```
3. Historial:
   ```bash
   docker compose exec -T web uv run python manage.py shell -c "from sala_llena.models import RegistroHistorial as R; [print(r.accion, r.actor, r.datos) for r in R.objects.filter(evento_id=<id>, entidad='gasto').order_by('id')]"
   # creado (Renta), creado (Sonido), editado (monto 5000.00 → 5500.55), anulado (Sonido): cuatro registros
   ```
4. Aislamiento con la segunda cuenta de la spec 0002 (`$K`, `$T2`): `GET` de los gastos de `<id>`, `PATCH` y `anular` de Renta dan 404, y Renta no cambia.
5. Pantalla con `run-sala-llena`, a 360, 768 y 1280 px, con `noscroll` y `errors`: agregar un gasto, editarlo en su fila, pedir anular y elegir «No, conservar», y anularlo; el total cambia en cada paso. Con `retener` y `soltar … perdida` sobre el alta: la lista muestra el gasto y reintentar no lo duplica.
6. Evidencia: salidas de los pasos 2 a 4 y capturas del 5 en `.evidencia/21/`, listadas en el PR.

## Progreso (solo si dura varias sesiones)
