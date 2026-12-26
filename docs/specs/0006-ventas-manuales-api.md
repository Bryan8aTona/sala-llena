# Spec 0006: Ventas manuales: efectivo y cortesía (API)  ·  Issue #19

## Objetivo
La persona organizadora registra y anula ventas de efectivo o cortesía, que ocupan lugares en cualquier estado del evento (RN-26). Es el primer uso real de los lugares: estrena `Apartado`, `Asignacion` y `RegistroHistorial`, y conecta la ocupación real con las reglas de modalidad y de edición de lugares (RN-8, RN-11). La base queda lista para apartar en línea (#25).

## Alcance
- Incluye:
  - Modelos `Apartado`, `Asignacion` y `RegistroHistorial` completos según `docs/modelo-datos.md`, con sus restricciones, el índice único de asignaciones activas y su migración.
  - `GET` y `POST /api/admin/eventos/{id}/ventas/` y `POST /api/admin/eventos/{id}/ventas/{venta_id}/anular/`, con sus casos en la prueba de aislamiento (RN-1, RNF-2).
  - Clave por intento: repetir el registro de una venta no crea otra.
  - `ocupacion_de` con asignaciones reales y estado efectivo (RN-20), y `vencer_pendientes` al inicio de registrar, anular y configurar lugares (ADR 0003, ADR 0004).
  - Teléfono (RN-16, con el prefijo «+52 1»), texto normalizado para búsqueda (RN-29) y referencia (RN-19).
  - Pruebas con peticiones simultáneas (RN-14).
  - Contrato OpenAPI y tipos regenerados (ADR 0011). Docs: `requerimientos.md`, `modelo-datos.md` y `arquitectura.md`.
- Fuera de alcance:
  - Pantalla de ventas: #20. Apartar en línea, token privado y copia de datos de cobro: #25.
  - Cifra de «cobrado»: #31. Aquí se prueba que una venta anulada ya no entra en la suma de lo pagado.
  - Consultar el historial: #32. Registrar llegadas y qué pasa al anular una venta con llegadas: #33.
  - Editar una venta: se anula y se registra de nuevo.

## Diseño

### Decisiones de la entrevista
| Tema | Decisión | Por qué |
| --- | --- | --- |
| Listado | `GET` solo con las ventas vigentes, la más reciente primero | #20 lo necesita para anular. Un lugar libre se puede renombrar (RN-11), así que una venta anulada mostraría una etiqueta equivocada; el historial guarda las etiquetas que tenía |
| Reintentos | La petición lleva una `clave` (UUID) por intento; repetirla devuelve la misma venta | Con mala señal en la puerta, repetir una venta de entrada general la contaría doble |
| Vencimientos | `vencer_pendientes` se construye aquí | Sin él, un lugar vencido se vería libre pero venderlo chocaría con el índice único |
| Teléfono | Se acepta «+52 1» además de «+52» y «52» | Así vienen algunos números copiados de WhatsApp. Cambia RN-16 |

Decisiones tomadas al escribir la spec:

| Tema | Decisión | Por qué |
| --- | --- | --- |
| Lugar ocupado o cupo insuficiente | 409 con `detail` y `lugares` (los `id` ocupados) | La petición está bien formada, pero choca con el estado actual. #20 marca los lugares por `id` |
| Misma `clave` con otros datos | 409, sin crear nada | Devolver la venta vieja ocultaría que el cambio no se guardó |
| Anular dos veces | 200 sin cambios ni segundo registro en el historial | Un doble toque no es un error, igual que en la spec 0005 |
| Historial sin nombre ni teléfono | `datos` guarda tipo, total y lugares o cantidad | El historial no se edita; no debe complicar la decisión sobre datos personales (#5) |

### Contrato
| Método y ruta | Nombre | Respuestas |
| --- | --- | --- |
| `GET /api/admin/eventos/{id}/ventas/` | `admin-evento-ventas` | 200 `Venta[]` · 401 · 404 |
| `POST /api/admin/eventos/{id}/ventas/` | `admin-evento-ventas` | 201 `Venta` · 200 `Venta` (clave repetida) · 400 · 401 · 403 CSRF · 404 · 409 |
| `POST /api/admin/eventos/{id}/ventas/{venta_id}/anular/` | `admin-venta-anular` | 200 `Venta` · 401 · 403 · 404 |

Otros métodos: 405. Un evento o una venta de otra cuenta, una venta de otro evento y un apartado de tipo `transferencia` responden el mismo 404 que un id inexistente (RN-1). `anular` no recibe cuerpo. El listado no se pagina: como máximo hay 2,500 ventas vigentes (una por lugar).

`RegistrarVenta` (cuerpo):

```json
{"clave": "0b6f…", "tipo": "efectivo", "nombre": "Luz Peña", "telefono": "55 1234 5678", "lugares": [12, 13]}
{"clave": "7c1a…", "tipo": "cortesia", "nombre": "Prensa", "cantidad": 2}
```

| Campo | Regla |
| --- | --- |
| `clave` | Obligatorio, UUID. Única por evento |
| `tipo` | Obligatorio: `efectivo` o `cortesia` |
| `nombre` | Obligatorio, sin espacios alrededor, hasta 120 |
| `telefono` | Opcional; nulo, vacío o solo espacios = sin teléfono (RN-16) |
| `lugares` | Numerada: obligatorio, de 1 a 2,500 `id` sin repetir. En general se ignora |
| `cantidad` | General: obligatorio, entero de 1 a 1,000. En numerada se ignora |

La modalidad la decide el evento, no el cuerpo; por eso el caso de uso revisa que venga `lugares` o `cantidad`.

`Venta` (respuesta):

| Campo | Tipo |
| --- | --- |
| `id`, `tipo`, `nombre` | — |
| `estado` | `pagado` (vigente) o `cancelado` (anulada) |
| `referencia` | 6 caracteres, sin guion; la pantalla la muestra como `K7Q-4RT` |
| `telefono` | 10 dígitos o nulo |
| `cantidad` | entero, en ambas modalidades |
| `lugares` | numerada: `[{id, etiqueta, precio}]` por fila y columna; general: `[]` (los números internos no salen, ADR 0005) |
| `total` | texto decimal con dos cifras (RNF-8) |
| `creado_en` | fecha y hora |

### Mensajes (RNF-10)
| Código y campo | Caso | Mensaje |
| --- | --- | --- |
| 400 `clave` | Falta o no es UUID | «No pudimos identificar esta venta. Recarga la página.» |
| 400 `tipo` | Falta o inválido (incluido `transferencia`) | «Elige el tipo de venta: efectivo o cortesía.» |
| 400 `nombre` | Falta o vacío | «Escribe el nombre de la persona.» |
| 400 `nombre` | Más de 120 | «El nombre puede tener hasta 120 caracteres.» |
| 400 `telefono` | No quedan 10 dígitos | «Escribe un teléfono de 10 dígitos.» |
| 400 `lugares` | Falta o vacía en numerada | «Elige al menos un lugar.» |
| 400 `lugares` | Un `id` repetido | «Elegiste el mismo lugar dos veces.» |
| 400 `lugares` | Lista mal formada, o un `id` que no es un lugar activo del evento | «Un lugar que elegiste ya no existe. Recarga la página.» |
| 400 `cantidad` | Falta o fuera de 1 a 1,000 en general | «Escribe una cantidad de lugares, de 1 a 1,000.» |
| 409 | Evento sin lugares configurados | «Configura los lugares del evento.» |
| 409 | Numerada, lugares ocupados | «Ya están ocupados: A3 y B4.» · «Ya está ocupado: A3.» |
| 409 | General, faltan lugares | «Solo quedan 3 lugares libres.» · «Solo queda 1 lugar libre.» · «Ya no quedan lugares libres.» |
| 409 | Misma `clave`, otros datos (con `venta`) | «Esta venta ya se registró con otros datos. Revisa la lista de ventas.» |
| 409 | El índice único rechaza la asignación (última defensa) | «Un lugar que elegiste ya no está libre. Recarga la página.» |

Forma del 409: `{"detail": "…", "lugares": [12, 13], "venta": null}`; `lugares` va vacía cuando no aplica. `venta` es la `Venta` ya registrada con esa clave (vigente o anulada) en el caso de «otros datos», y nula en los demás, para que la pantalla la muestre en vez de registrar otra (#20). Los 400 llevan una lista plana de mensajes por campo.

### Datos
Migración `backend/sala_llena/migrations/0005_apartados.py`, generada con `makemigrations`. Los tres modelos llevan todos los campos de `modelo-datos.md`, también los que se usan después (`token_privado`, `vence_en`, `avisado_en`, `datos_cobro`, `nota`, `llegada_en`): las restricciones y el estado efectivo dependen de varios de ellos. Cambios frente a ese documento:

| Cambio | Detalle |
| --- | --- |
| `Apartado.clave_intento` (nuevo) | `UUIDField` nulo; único (`evento`, `clave_intento`). Nulo en los apartados en línea |
| `Apartado.nombre_normalizado` | De 120 a 360: `casefold` puede alargar («ß» → «ss», «ﬃ» → «ffi»), como en `etiqueta_normalizada` |
| CHECK adicionales | `tipo`, `estado`, `cancelado_por`, `entidad` y `actor` en sus valores; `nombre` no vacío; `telefono` nulo o `^[0-9]{10}$`; `Asignacion.precio` ≥ 0 |

Los CHECK con columnas nulas usan `isnull` explícito, porque un CHECK que da NULL se da por cumplido.

### Reglas y casos de uso
**Registrar** (`aplicacion/ventas.py`), en una transacción:
1. Bloquea el evento de la cuenta (ADR 0004, ADR 0008).
2. Busca la `clave` en el evento. Si existe y coinciden tipo, nombre, teléfono y lugares (o cantidad), devuelve esa venta tal como está, aunque ya esté anulada; si no coinciden, 409. Va antes de revisar la ocupación, porque los lugares los ocupa la propia venta.
3. `vencer_pendientes(evento, ahora)`.
4. Lee modalidad, lugares activos y ocupación, ya con el bloqueo.
5. El dominio elige los lugares: en numerada, los pedidos; en general, los libres de menor número. Todo o nada (RN-14).
6. Precio de cada lugar: el propio o, si es nulo, el base; $0 en cortesía (RN-12, RN-26).
7. Crea el `Apartado` en `pagado` con `pagado_en = ahora` y su referencia (si choca genera otra, hasta 5 veces, como el slug) y las asignaciones con `bulk_create`, dentro de un punto de guardado. Si las rechaza el índice único de asignaciones activas, responde 409; cualquier otro `IntegrityError` se propaga.
8. Historial: `creado`, actor `organizadora`, `datos = {tipo, total, lugares: [etiquetas]}` o `{tipo, total, cantidad}`, con `total` como texto.

No revisa el estado del evento, sus fechas, el máximo por apartado ni los límites por teléfono (RN-15, RN-17, RN-18 no aplican).

**Anular**, en una transacción: bloquea el evento, corre `vencer_pendientes`, busca la venta (solo `efectivo` o `cortesia`, de ese evento y esa cuenta) y, si está vigente, la pasa a `cancelado` con `cancelado_por = organizadora`, desactiva sus asignaciones conservando el precio y escribe `anulado` en el historial con los mismos `datos`.

**`vencer_pendientes(evento, ahora)`**: pasa a `vencido` los apartados `pendiente` o `avisado` con `vence_en ≤ ahora`, desactiva sus asignaciones y escribe `vencido` con actor `sistema`, `ocurrido_en = vence_en` y `datos = {estado_anterior}`. Número fijo de consultas. Si la operación que la llamó falla, también se deshace; no importa, porque las lecturas usan el estado efectivo.

**Lo cobrado** es la suma de `precio` de las asignaciones de apartados `pagado`: una venta anulada sale de la suma porque cambia de estado (ADR 0006).

**`normalizar_telefono`**: quita espacios, guiones y paréntesis. Luego quita «+52»; o «52» si hay 12 dígitos; o «521» si hay 13; y tras «+52», también un «1» inicial si quedan 11. El resultado debe ser de 10 dígitos ASCII. Un número de 10 dígitos que empieza con 52 no se toca.

### Archivos e interfaces
- `backend/sala_llena/dominio/`:
  - `apartados.py` (nuevo): `Tipo`, `EstadoApartado`, `CanceladoPor` (`StrEnum`) y `TIPOS_DE_VENTA`.
  - `historial.py` (nuevo): `Entidad`, `AccionHistorial` y `Actor`.
  - `telefono.py` (nuevo): `normalizar_telefono(texto) -> str`; lanza `TelefonoInvalido`.
  - `texto.py` (nuevo): `normalizar_texto(texto) -> str`.
  - `ventas.py` (nuevo): `elegir_numerados(pedidos, activos, ocupados)`, `elegir_generales(cantidad, activos, ocupados)` (ambas devuelven `list[LugarGuardado]`) y `precio_de_venta(tipo, propio, base)`. Excepciones `VentaInvalida(errores)` → 400 y `VentaEnConflicto(mensaje, lugares)` → 409.
  - `lugares.py`: `_enumerar` pasa a `enumerar`, para reutilizarla. `codigos.py`: su docstring ya no remite a #25.
- `backend/sala_llena/datos/`:
  - `apartados.py` (nuevo): `Apartado` (`ruta_cuenta = "evento__cuenta"`; `ventas()`, `vigentes()`, `por_vencer(ahora)`) y `Asignacion` (`ruta_cuenta = "apartado__evento__cuenta"`; `ocupando(ahora)`, el único filtro del estado efectivo).
  - `historial.py` (nuevo): `RegistroHistorial` (`ruta_cuenta = "cuenta"`).
  - `ocupacion.py`: `ocupacion_de(evento, ahora)` conserva su firma. Dos consultas: lugares de `ocupando(ahora)` y si el evento tiene algún apartado, en cualquier estado.
- `backend/sala_llena/models.py`: exporta los tres modelos.
- `backend/sala_llena/aplicacion/`:
  - `ventas.py` (nuevo): `registrar_venta(cuenta, evento_id, pedido: PedidoVenta, ahora) -> tuple[Venta, bool]` (el booleano dice si se creó), `anular_venta(cuenta, evento_id, venta_id, ahora) -> Venta`, `listar_ventas(cuenta, evento_id) -> list[Venta]` y `VentaNoEncontrada`. `Venta` es la dataclass de la respuesta. `ahora` es opcional: sin él se toma ya con el evento bloqueado, para que lo vencido mientras se esperaba no ocupe (igual en `configurar_lugares`).
  - `vencimientos.py` (nuevo): `vencer_pendientes`. `historial.py` (nuevo): `registrar_en_historial`, solo inserta.
  - `eventos.py`: `_bloqueado` pasa a `evento_bloqueado`, compartida con `lugares.py` y `ventas.py`.
  - `lugares.py`: `configurar_lugares` llama a `vencer_pendientes` antes de leer la ocupación.
- `backend/sala_llena/api/ventas.py` (nuevo): serializers, `VistaVentas` y `VistaAnularVenta`, con `@extend_schema` completo (`--fail-on-warn`). `api/urls.py`: las dos rutas.
- `frontend/src/api/openapi.yaml` y `esquema.d.ts`: regenerados con `bash scripts/contrato`. Sin cambios de pantalla.
- Docs:
  - `requerimientos.md`: RN-16 (prefijo «+52 1» y su ejemplo) y RN-26 (repetir un envío no crea otra venta; anular dos veces no cambia nada; exige lugares configurados).
  - `modelo-datos.md`: los cambios de «Datos», la ocupación ya conectada y la carpeta real de migraciones (`backend/sala_llena/migrations/`).
  - `arquitectura.md`: rutas de ventas con su 409 y la clave por intento.
- Dependencias nuevas: ninguna.

### Pruebas (se escriben antes que el código y citan su regla)
- `tests/dominio/test_telefono.py` (RN-16): los tres ejemplos de la regla dan el mismo número; «+52 1 55 1234 5678», «5215512345678» y «525512345678» también; «5212345678» no se toca; 9 y 11 dígitos, letras, «+1 555 123 4567» y dígitos de otro alfabeto se rechazan.
- `tests/dominio/test_texto.py` (RN-29): acentos, mayúsculas, «ñ» y espacios repetidos.
- `tests/dominio/test_ventas.py`: RN-14 (un ocupado entre tres rechaza todo y nombra solo ese; varios salen por fila y columna); `id` desconocido y repetido; en general, los números libres más bajos, pedir justo los libres y uno más, con los mensajes en singular, plural y cero; RN-26 (precio propio, base, cero y cortesía).
- `tests/datos/test_apartados.py`: la base rechaza cada CHECK roto y dos asignaciones activas del mismo lugar; permite una activa y otra inactiva. `ocupando` en el instante exacto de `vence_en` ya no ocupa (RN-20).
- `tests/aplicacion/test_ventas.py`:
  - RN-26: efectivo y cortesía en ambas modalidades; permitidas en borrador, en pausa, después del cierre y después del inicio; más lugares que `max_por_apartado` se permite.
  - RN-12: cambiar el precio después no altera la venta.
  - RN-14: si falla, no queda apartado, asignación ni historial. Con `ocupacion_de` sustituida por «nada ocupado», el índice único responde 409.
  - Clave: repetirla devuelve la misma venta; con otros datos, 409; la misma clave en otro evento crea otra venta.
  - Anular: libera los lugares, que se pueden vender de nuevo; sale de lo cobrado; repetirlo no duplica el historial; una venta de otro evento, de otra cuenta o de tipo `transferencia` lanza `VentaNoEncontrada`.
  - RN-19: referencia con el alfabeto correcto; si choca, se genera otra.
  - RN-31: `datos` y actor de cada registro, sin nombre ni teléfono.
  - RNF-7: listar y registrar hacen las mismas consultas con 5 y con 500 lugares.
- `tests/aplicacion/test_vencimientos.py` (RN-20, RN-31), con apartados creados directo en la base: vence los que tocan, con la hora de `vence_en`, y no toca pagados ni los de otro evento; vender un lugar vencido sin materializar funciona; quitarlo con `configurar_lugares` también.
- `tests/aplicacion/test_lugares.py`: con ventas reales, RN-8 (la modalidad queda fija, también tras anular) y RN-11 (no se quita, renombra ni mueve un lugar vendido, y su precio sí cambia; el cupo no baja de los ocupados; tras anular, sí se puede quitar).
- `tests/aplicacion/test_concurrencia.py` (nuevo, `django_db(transaction=True)`, 10 hilos con su propia conexión):
  - Mismo lugar: exactamente una venta y nueve conflictos que nombran el lugar (RN-14).
  - Cupo de 5 y 10 ventas de 1: exactamente cinco.
  - Misma clave: una sola venta y las diez respuestas con el mismo `id`.
  - Vender un lugar mientras se quita: nunca queda una asignación activa en un lugar inactivo (RN-11).
- `tests/api/test_ventas.py`: 201, 200 y cada mensaje de la tabla con su forma; 401, 403, 404 y 405.
- `tests/api/test_aislamiento.py`: las dos rutas en `AISLADAS`, tipo `detalle`; `estado` incluye evento, apartados, asignaciones e historial.

## Casos borde
- Vender y anular sin que quede ninguna venta vigente: la modalidad sigue fija (RN-8 cuenta cualquier estado).
- El precio cambia entre que la pantalla lo muestra y se registra la venta: se cobra el vigente al registrar (RN-26); la respuesta trae el total real.
- Un pedido con un lugar inexistente y otro ocupado: responde el 400 del inexistente.
- Dos lugares pedidos, uno ocupado: no se vende ninguno y `lugares` trae solo el ocupado.
- Repetir la clave de una venta ya anulada devuelve la anulada; no la revive.
- Un lugar con precio $0 vendido en efectivo suma $0 y sigue siendo `efectivo`.
- Subir el cupo con ventas vigentes: los lugares nuevos se pueden vender; las ventas no cambian.
- Evento numerado con la cuadrícula vacía: cualquier `id` responde «ya no existe».

## Pendiente para otros issues
- #20: genera la `clave` al empezar cada venta, la conserva tras cualquier error y la renueva solo tras un 201 o 200, o si la persona elige registrar otra venta aparte. Con un 409 marca los `id` de `lugares` y refresca la cuadrícula; si trae `venta`, la muestra y no deja reenviar sin esa elección.
- #25: `vencer_pendientes`, `normalizar_telefono`, la referencia y `ocupando` ya existen; `apartar` los reutiliza. También debe resolver que adelantar el inicio de un evento no deje apartados que vencen después (RN-20).
- #29: `cancelar` es solo para `transferencia`; las ventas se anulan con su propia ruta.
- #31: lo cobrado suma asignaciones de apartados `pagado`.
- #32: las etiquetas de una venta salen de `datos`, no del lugar, que pudo cambiar de nombre.
- #33: define qué pasa al anular una venta con llegadas registradas.

## Verificación de punta a punta
1. `bash scripts/check` en verde (incluye contrato, migraciones, pytest con concurrencia y mypy).
2. A mano, con `docker compose up`, la sesión de la spec 0002 (`$J`, `$T`) y un evento suyo `<id>` en borrador, sin lugares:
   ```bash
   api() { curl -s -c $J -b $J -X $1 -H "X-CSRFToken: $T" -H "Content-Type: application/json" \
     -w "\n%{http_code}\n" ${3:+--data-binary "$3"} localhost:8000/api/admin/eventos/<id>/$2; }
   C1=11111111-1111-4111-8111-111111111111; C2=22222222-2222-4222-8222-222222222222
   C3=33333333-3333-4333-8333-333333333333
   api POST ventas/ "{\"clave\":\"$C1\",\"tipo\":\"efectivo\",\"nombre\":\"Luz\",\"cantidad\":1}"
   # 409: «Configura los lugares del evento.»
   api PUT lugares/ '{"modalidad":"numerada","filas":1,"columnas":3,"lugares":[
     {"fila":0,"columna":0,"etiqueta":"A1"},{"fila":0,"columna":1,"etiqueta":"A2","precio":"200"},
     {"fila":0,"columna":2,"etiqueta":"A3"}]}'
   # 200: anota los id de A1, A2 y A3
   # Con acentos o «ñ», el cuerpo va desde un archivo UTF-8: en la línea de comandos de Git Bash
   # llega en otra codificación y la API responde 400 (run-sala-llena, «Trampas»).
   mkdir -p .evidencia/19
   cat > .evidencia/19/venta-luz.json <<EOF
   {"clave":"$C1","tipo":"efectivo","nombre":"Luz Peña","telefono":"+52 1 55 1234 5678","lugares":[<A1>,<A2>]}
   EOF
   api POST ventas/ @.evidencia/19/venta-luz.json
   # 201: nombre "Luz Peña", total "350.00" (base 150 + 200), telefono "5512345678", estado "pagado"
   api POST ventas/ @.evidencia/19/venta-luz.json
   # 200: el mismo id, no se creó otra
   api POST ventas/ "{\"clave\":\"$C2\",\"tipo\":\"cortesia\",\"nombre\":\"Prensa\",\"lugares\":[<A2>,<A3>]}"
   # 409: «Ya está ocupado: A2.», lugares [<A2>]
   api POST ventas/ "{\"clave\":\"$C3\",\"tipo\":\"cortesia\",\"nombre\":\"Prensa\",\"lugares\":[<A3>]}"
   # 201: total "0.00" (A3 seguía libre: la anterior no apartó nada)
   api GET lugares/          # 200: los tres ocupados, modalidad_editable false
   api PUT lugares/ '{"modalidad":"general","cupo":5}'
   # 400: «Ya no puedes cambiar la modalidad: el evento tiene apartados o ventas.»
   api POST ventas/<id de la venta de Luz>/anular/      # 200: estado "cancelado"
   api POST ventas/<id de la venta de Luz>/anular/      # 200: igual
   api GET ventas/           # 200: solo la cortesía
   api GET lugares/          # 200: A1 y A2 libres, modalidad_editable false
   ```
3. Historial en la base local:
   ```bash
   docker compose exec web uv run python manage.py shell -c "from sala_llena.models import RegistroHistorial as R; [print(r.accion, r.actor, r.datos) for r in R.objects.filter(evento_id=<id>).order_by('id')]"
   # creado (Luz), creado (Prensa), anulado (Luz): tres registros, sin nombres ni teléfonos
   ```
4. Aislamiento con la segunda cuenta de la spec 0002 (`$K`, `$T2`):
   ```bash
   curl -s -c $K -b $K -w "\n%{http_code}\n" localhost:8000/api/admin/eventos/<id>/ventas/      # 404
   curl -s -c $K -b $K -X POST -H "X-CSRFToken: $T2" -w "\n%{http_code}\n" \
     localhost:8000/api/admin/eventos/<id>/ventas/<id de la cortesía>/anular/                   # 404; sigue vigente
   ```
5. Evidencia: guardar en `.evidencia/19/` la salida literal de los pasos 2 a 4 y listar esa ruta en el PR, como en la spec 0005.

## Progreso (solo si dura varias sesiones)
