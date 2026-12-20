# Spec 0003: Lugares: modalidad, cuadrícula, cupo y precios (API)  ·  Issue #15

## Objetivo
La persona organizadora configura qué vende cada evento: lugares numerados en una cuadrícula (etiqueta, celda y precio propio opcional) o entrada general con un cupo de N lugares internos. La API valida las reglas de modalidad, etiquetas, cupo, precios y edición con ocupación (RN-8 a RN-12). Es la base del editor (#18), de la publicación (#16), de las ventas (#19) y de los apartados (#25).

## Alcance
- Incluye:
  - Campos `modalidad`, `filas` y `columnas` en `Evento`, modelo `Lugar`, su migración y sus restricciones (CHECK e índices únicos parciales).
  - Reglas en `dominio/lugares.py` (RN-8 a RN-12) con topes nuevos: cuadrícula de hasta 50 × 50, cupo de hasta 1,000, etiqueta de hasta 20 caracteres.
  - Un puerto de ocupación (`datos/ocupacion.py`) que por ahora dice «nada ocupado y sin apartados»; #19 lo conecta con `Asignacion`.
  - `GET` y `PUT /api/admin/eventos/{id}/lugares/`, con el caso en la prueba de aislamiento (RN-1, RNF-2).
  - `modalidad` de solo lectura en la respuesta `Evento`.
  - Mensajes en español, de tú (RNF-10). Contrato OpenAPI y tipos regenerados (ADR 0011).
  - Docs: `requerimientos.md` (topes en RN-9 y RN-10; celda de un lugar ocupado en RN-11), `modelo-datos.md` y `arquitectura.md`.
- Fuera de alcance:
  - `Apartado`, `Asignacion` y la consulta real de ocupación: #19. Ahí se conectan RN-8 y RN-11 con ventas reales y sus pruebas de integración.
  - Editor de cuadrícula y cupo (pantalla): #18.
  - Publicar (exige modalidad y al menos un lugar): #16. Duplicar lugares: #22. Página pública y mapa para quien compra: #24.
  - Historial de cambios de lugares: RN-31 no los cubre.

## Diseño

### Decisiones de la entrevista
| Tema | Decisión | Por qué |
| --- | --- | --- |
| Ocupación antes de #19 | El dominio recibe la ocupación como dato (`Ocupacion`); `datos/ocupacion.py` devuelve «nada ocupado y sin apartados» hasta que #19 lo conecte | Cada modelo llega con el issue que lo usa (#19 ya pide verificar RN-8 y RN-11); las reglas se prueban hoy en el dominio, y en aplicación y API sustituyendo el puerto |
| Forma de la API | `PUT` del estado completo: modalidad, cuadrícula y lista de lugares, o modalidad y cupo. El servidor compara con lo guardado, valida todo junto y aplica en una transacción | El editor (#18) guarda de una vez; no hay estados intermedios inválidos ni más rutas |
| Identidad | Por `id`: los existentes lo llevan, los nuevos no, los que faltan se quitan | Un lugar libre se mueve de celda sin perder su identidad; RN-11 se revisa por lugar |
| Topes | Filas y columnas de 1 a 50; cupo de 1 a 1,000; etiqueta de hasta 20 caracteres | Evita errores de dedo y respuestas enormes; RNF-7 se prueba con 500. Regla nueva: se anota en RN-9 y RN-10 |
| Errores | 400 con `lugares` como lista paralela a la enviada (`{}` si está bien); los generales en su campo | El editor marca la celda exacta |
| Entrada general en administración | `GET` devuelve cupo y ocupados; los lugares internos «1…N» no salen | El editor no los necesita; la llegada por lugar (#33) tendrá su ruta |

### Contrato
| Método y ruta | Nombre | Cuerpo | Respuestas |
| --- | --- | --- | --- |
| `GET /api/admin/eventos/{id}/lugares/` | `admin-evento-lugares` | — | 200 `Lugares` · 401 · 404 |
| `PUT /api/admin/eventos/{id}/lugares/` | `admin-evento-lugares` | `ConfigurarLugares` | 200 `Lugares` · 400 · 401 · 403 CSRF · 404 |

`PATCH`, `POST` y `DELETE` no existen (405). Otra cuenta o un evento inexistente: el mismo 404 (RN-1).

`ConfigurarLugares` (cuerpo):

```json
{"modalidad": "numerada", "filas": 3, "columnas": 4,
 "lugares": [{"id": 12, "fila": 0, "columna": 0, "etiqueta": "A1", "precio": null},
             {"fila": 0, "columna": 1, "etiqueta": "A2", "precio": "200.00"}]}
{"modalidad": "general", "cupo": 80}
```

| Campo | Regla |
| --- | --- |
| `modalidad` | Obligatorio: `numerada` o `general`. No se puede volver a nulo |
| `filas`, `columnas` | Numerada: obligatorios, enteros de 1 a 50 |
| `lugares` | Numerada: obligatorio, lista de hasta 2,500 (puede ser vacía: guardar se permite, publicar no, #16) |
| `lugares[].id` | Opcional: el lugar ya existente que se conserva |
| `lugares[].fila`, `lugares[].columna` | Obligatorios, enteros desde 0, dentro de la cuadrícula. Las celdas sin lugar son pasillo |
| `lugares[].etiqueta` | Obligatoria; se guardan sin espacios alrededor; hasta 20 caracteres |
| `lugares[].precio` | Opcional, nulo = precio base del evento (RN-12). Mismas reglas de forma que `precio_base` |
| `cupo` | General: obligatorio, entero de 1 a 1,000 |

Con `general`, `filas`, `columnas` y `lugares` se ignoran; con `numerada`, `cupo` se ignora (como los campos de solo lectura en la spec 0002).

`Lugares` (respuesta, también la del `PUT`, con los `id` nuevos):

| Campo | Tipo |
| --- | --- |
| `modalidad` | `numerada` · `general` · nulo (sin configurar) |
| `modalidad_editable` | booleano: falso desde el primer apartado o venta (RN-8) |
| `filas`, `columnas` | entero o nulo (solo numerada) |
| `cupo` | entero o nulo (solo general: número de lugares activos) |
| `ocupados` | entero, en ambas modalidades |
| `lugares` | numerada: `[{id, fila, columna, etiqueta, precio, ocupado}]` ordenados por fila y columna; general y sin configurar: `[]` |

### Reglas (dominio)
- **RN-8:** cambiar la modalidad (de una a otra) con `tiene_apartados` se rechaza, en cualquier estado del evento y del apartado. Configurarla por primera vez (desde nulo) o mandar la misma no es un cambio. Al cambiar, todos los lugares activos se quitan y los pedidos no pueden traer `id`.
- **RN-9:** etiqueta vacía tras quitar espacios se rechaza; etiquetas repetidas según `normalizar_etiqueta` (`strip` + `casefold`; los espacios internos cuentan) se rechazan, marcando todas las repetidas; dos lugares en la misma celda o uno fuera de la cuadrícula se rechazan.
- **RN-10:** en general, `cupo` lugares activos con etiquetas internas numéricas, sin celda ni precio propio. Subir el cupo crea lugares con los números libres más bajos; bajarlo quita los libres de número más alto.
- **RN-11:** de un lugar ocupado se puede cambiar el precio, pero no la etiqueta (cualquier cambio tras quitar espacios) ni la celda, y no se puede quitar. El cupo no baja de los ocupados; bajarlo exactamente a ellos se permite.
- **RN-12:** el precio de un lugar puede ser cero o nulo, nunca negativo.
- Un `id` que no es un lugar activo de este evento (de otro evento, de otra cuenta o ya quitado) se rechaza sin decir por qué; un `id` repetido también.

### Mensajes (RNF-10)
| Campo | Caso | Mensaje |
| --- | --- | --- |
| `modalidad` | Falta, nulo o inválida | «Elige una modalidad: numerada o general.» |
| `modalidad` | Cambio con apartados o ventas (RN-8) | «Ya no puedes cambiar la modalidad: el evento tiene apartados o ventas.» |
| `filas` | Falta o fuera de 1 a 50 | «Escribe un número entero de filas, de 1 a 50.» |
| `columnas` | Falta o fuera de 1 a 50 | «Escribe un número entero de columnas, de 1 a 50.» |
| `lugares` | Falta en numerada | «Falta la lista de lugares.» |
| `lugares` | Más de 2,500 | «La cuadrícula puede tener hasta 2,500 lugares.» |
| `lugares[].etiqueta` | Falta o vacía (RN-9) | «Escribe la etiqueta del lugar.» |
| `lugares[].etiqueta` | Más de 20 | «La etiqueta puede tener hasta 20 caracteres.» |
| `lugares[].etiqueta` | Repetida (RN-9) | «Esta etiqueta se repite.» |
| `lugares[].etiqueta` | Cambio en un lugar ocupado (RN-11) | «No puedes cambiar la etiqueta de un lugar ocupado.» |
| `lugares[].fila`, `lugares[].columna` | Falta o no es entero ≥ 0 (forma, serializer) | «Escribe una fila y una columna válidas.» |
| `lugares[].celda` | Fuera de la cuadrícula | «Este lugar queda fuera de la cuadrícula.» |
| `lugares[].celda` | Celda repetida | «Hay otro lugar en esta celda.» |
| `lugares[].celda` | Mover un lugar ocupado (RN-11) | «No puedes mover un lugar ocupado.» |
| `lugares[].precio` | Negativo (RN-12) y los de forma de `PrecioField` | «El precio no puede ser negativo.» |
| `lugares[].id` | Desconocido o repetido | «Este lugar ya no existe. Recarga la página.» |
| `lugares_quitados` | Falta un lugar ocupado (RN-11) | «No puedes quitar lugares ocupados: A3 y B4.» |
| `cupo` | Falta o fuera de 1 a 1,000 (RN-10) | «Escribe un número entero de lugares, de 1 a 1,000.» |
| `cupo` | Menor que los ocupados (RN-11) | «El cupo no puede ser menor que los 12 lugares ocupados.» (con uno solo: «…menor que el lugar ocupado.») |

La forma del 400 es la de DRF: `{"lugares": [{}, {"etiqueta": ["Esta etiqueta se repite."]}], "filas": ["…"]}`. El serializer y el dominio producen la misma forma; el dominio junta todos los errores antes de lanzar.

### Archivos e interfaces
- `backend/sala_llena/dominio/lugares.py` (nuevo):
  - Constantes `DIMENSION_MAX = 50`, `CUPO_MAX = 1000`, `ETIQUETA_MAX = 20`, `LUGARES_MAX = DIMENSION_MAX ** 2`.
  - `Modalidad(StrEnum)`: `numerada`, `general`.
  - `normalizar_etiqueta(etiqueta: str) -> str`.
  - Dataclasses congeladas: `Ocupacion(ocupados: frozenset[int], tiene_apartados: bool)`, `LugarGuardado(id, fila, columna, etiqueta, precio)`, `LugarPedido(id | None, fila, columna, etiqueta, precio)`, `LugarNuevo(fila, columna, etiqueta, precio)` y `Plan(crear: list[LugarNuevo], actualizar: list[LugarPedido], desactivar: list[int])`.
  - `LugaresInvalidos(Exception)` con `errores: dict[str, Any]` (forma del 400).
  - `planear_numerada(modalidad_actual, guardados, filas, columnas, pedidos, ocupacion) -> Plan` y `planear_general(modalidad_actual, guardados, cupo, ocupacion) -> Plan`.
- `backend/sala_llena/datos/eventos.py`: `modalidad` (`CharField`, nulo, opciones de `Modalidad`), `filas` y `columnas` (`PositiveSmallIntegerField`, nulos). CHECK: `modalidad` nula o en sus valores; `modalidad = numerada` ⇔ `filas` y `columnas` no nulos, y ambos entre 1 y 50.
- `backend/sala_llena/datos/lugares.py` (nuevo):
  - `LugarQuerySet(DeCuentaQuerySet["Lugar"])` con `ruta_cuenta = "evento__cuenta"` y `activos()`.
  - `Lugar`: `evento` FK `PROTECT` (`related_name="lugares"`), `etiqueta` (`CharField(20)`) y `etiqueta_normalizada` (`CharField(60)`: `casefold` puede alargar el texto, como «ß» → «ss»), `fila` y `columna` (`PositiveSmallIntegerField`, nulos), `precio` (`DecimalField(10, 2)`, nulo), `activo` (defecto `True`).
  - `Meta.constraints`: CHECK `precio` nulo o ≥ 0; CHECK `fila` nula ⇔ `columna` nula; CHECK `etiqueta_normalizada <> ''`; único parcial (`evento`, `etiqueta_normalizada`) si `activo`; único parcial (`evento`, `fila`, `columna`) si `activo` y `fila` no nula. Índice (`evento`, `activo`).
- `backend/sala_llena/datos/ocupacion.py` (nuevo): `ocupacion_de(evento: Evento, ahora: datetime) -> Ocupacion`. Por ahora devuelve `Ocupacion(frozenset(), False)`; su docstring dice que #19 lo conecta. Número fijo de consultas (RNF-7).
- `backend/sala_llena/models.py`: exporta `Lugar`.
- `backend/sala_llena/migrations/0003_lugares.py` (generada con `makemigrations`).
- `backend/sala_llena/aplicacion/lugares.py` (nuevo):
  - `EstadoLugares` (dataclass): lo que devuelve la respuesta `Lugares`.
  - `PedidoNumerada(filas, columnas, lugares: list[LugarPedido])` y `PedidoGeneral(cupo)`.
  - `obtener_lugares(cuenta, evento_id, ahora) -> EstadoLugares`: consultas fijas (evento, lugares activos, ocupación).
  - `configurar_lugares(cuenta, evento_id, pedido, ahora) -> EstadoLugares`: en `transaction.atomic`, `Evento.objects.de_cuenta(cuenta).select_for_update().get(...)` (ADR 0004), carga los activos, pide la ocupación, planea con el dominio y aplica con operaciones en bloque:
    1. desactiva los quitados;
    2. los que cambian de etiqueta o celda se desactivan, y luego se actualizan con sus valores nuevos y `activo = true` (los índices únicos parciales no admiten verificación diferida; así un intercambio de etiquetas o celdas entre dos lugares no choca);
    3. los que solo cambian de precio se actualizan directo;
    4. crea los nuevos y guarda `modalidad`, `filas` y `columnas` en el evento.
  - Lanza `EventoNoEncontrado` (de `aplicacion/eventos.py`) o `LugaresInvalidos`.
- `backend/sala_llena/api/lugares.py` (nuevo): `LugaresSerializer` (respuesta), `ConfigurarLugaresSerializer` y `LugarPedidoSerializer` (forma y mensajes; reutiliza `PrecioField` y `MENSAJE_NULO` de `api/eventos.py`), `VistaLugaresEvento(APIView)` con `get`/`put`. Traduce `LugaresInvalidos` a `ValidationError` y `EventoNoEncontrado` a `NotFound`. `@extend_schema` con todas las respuestas (`--fail-on-warn`).
- `backend/sala_llena/api/eventos.py`: `modalidad` de solo lectura en `EventoSerializer`.
- `backend/sala_llena/api/urls.py`: `admin/eventos/<int:pk>/lugares/` (`admin-evento-lugares`).
- `backend/tests/api/test_aislamiento.py`: `admin-evento-lugares` en `AISLADAS`, `Caso` de tipo `detalle` con `GET` y `PUT` (cuerpo `{"modalidad": "general", "cupo": 5}`), cuyo `estado` incluye el evento y sus lugares.
- `frontend/src/api/openapi.yaml` y `frontend/src/api/esquema.d.ts`: regenerados con `bash scripts/contrato`.
- Docs:
  - `docs/requerimientos.md`: RN-9 (hasta 50 × 50; etiqueta de hasta 20 caracteres), RN-10 (N de 1 a 1,000) y RN-11 (caso borde nuevo: un lugar ocupado no se mueve de celda; su precio sí se puede cambiar).
  - `docs/modelo-datos.md`: `Evento` con `modalidad`, `filas` y `columnas` ya presentes y sus CHECK; `Lugar` con sus restricciones, la regla de numeración del cupo, la actualización en dos pasos y el puerto de ocupación.
  - `docs/arquitectura.md`: en «Rutas», `eventos/{id}/lugares/` (`GET` y `PUT`).

### Pruebas (se escriben antes que el código y citan su regla)
- `backend/tests/dominio/test_lugares.py`:
  - RN-8: configurar desde nulo y mandar la misma modalidad con apartados se permite; cambiarla con `tiene_apartados` se rechaza en ambos sentidos; sin apartados, cambiarla quita todos los guardados; un pedido con `id` al cambiar se rechaza.
  - RN-9: «A1», « a1 » y «A1 » se repiten (todas marcadas); «A 1» y «A1» no; etiqueta vacía o de espacios y de 21 caracteres rechazadas; celda repetida, fila 50 en una cuadrícula de 50 y columna fuera rechazadas; filas o columnas 0 y 51 rechazadas, 1 y 50 válidas.
  - RN-10: cupo 0 y 1,001 rechazados; 1 y 1,000 válidos; subir de 5 a 8 crea «6», «7», «8»; bajar de 10 a 8 con «9» y «10» ocupados quita los libres más altos («8» y «7»); subir de nuevo reutiliza los números libres más bajos.
  - RN-11: precio de un ocupado cambia; su etiqueta, su celda y quitarlo se rechazan (el de quitar va en `lugares_quitados` con sus etiquetas); un libre se mueve, se renombra y se quita; cupo menor que los ocupados se rechaza; igual a los ocupados se permite.
  - RN-12: precio 0 y nulo válidos; -0.01 rechazado.
  - Intercambiar etiquetas o celdas entre dos lugares libres es válido. `id` desconocido y repetido rechazados. Varios errores llegan juntos, cada uno en su posición.
- `backend/tests/datos/test_lugares.py`: la base rechaza (`IntegrityError`) precio negativo, fila sin columna, etiqueta normalizada vacía, dos activos con la misma etiqueta normalizada o la misma celda; permite repetir etiqueta o celda si uno está inactivo; el CHECK de `Evento` rechaza numerada sin filas, general con columnas y 51 filas.
- `backend/tests/datos/test_alcance.py`: `Lugar` tiene `de_cuenta` (lo exige la prueba existente).
- `backend/tests/aplicacion/test_lugares.py`:
  - Configura numerada, luego la edita (mover, renombrar, cambiar precio, quitar, agregar) y lo guardado coincide; intercambiar etiquetas y celdas entre dos lugares no choca con los índices.
  - Configura general con cupo 5, sube a 8 y baja a 3: activos «1», «2», «3».
  - Cambiar de numerada a general sin apartados desactiva los numerados (no los borra).
  - RN-8 y RN-11 sustituyendo `ocupacion_de` por una ocupación falsa: rechazos con el mismo mensaje que el dominio y nada cambia en la base.
  - RN-1: `obtener_lugares` y `configurar_lugares` con otra cuenta lanzan `EventoNoEncontrado`; un `id` de lugar de otra cuenta se rechaza como desconocido.
  - RNF-7: `obtener_lugares` hace el mismo número de consultas con 5 y con 500 lugares (`django_assert_num_queries`).
- `backend/tests/api/test_lugares.py`: `GET` de un evento sin configurar (`modalidad` nula, `lugares` vacía); `PUT` numerado y general con sus respuestas; 400 con la forma por posición; mensajes de forma (falta `lugares`, más de 2,500, fila negativa, precio con tres decimales); `PATCH` da 405; sin sesión 401; sin CSRF 403; `Evento` incluye `modalidad`.
- `backend/tests/api/test_aislamiento.py`: el caso nuevo (lo exige la prueba existente).

## Casos borde
- Mandar el mismo estado que ya está guardado responde 200 y no cambia nada.
- Reducir la cuadrícula deja lugares fuera: cada uno recibe «Este lugar queda fuera de la cuadrícula.»; nada se quita solo.
- Una cuadrícula numerada sin lugares se guarda; #16 impide publicarla (RN-9).
- Etiqueta « A1 » se guarda como «A1»; los espacios internos se conservan.
- Quitar un lugar o cambiar de modalidad desactiva (`activo = false`); nunca borra filas.
- Un `id` de otro evento u otra cuenta responde igual que uno que no existe (RN-1).
- Dos `PUT` simultáneos al mismo evento se ordenan por el bloqueo; el segundo valida contra lo que dejó el primero (un `id` que el primero quitó da «Este lugar ya no existe»).
- En general, `precio` por lugar no existe: todos cuestan el precio base (RN-12).
- Cambiar `precio_base` (spec 0002) cambia el precio efectivo de los lugares con `precio` nulo; no afecta apartados (RN-12, se verifica en #19 y #25).

## Pendiente para otros issues
- #19 y #25: registrar o anular una venta y crear un apartado toman el mismo bloqueo del evento (`select_for_update`) que el `PUT` de lugares, como ya obliga la [ADR 0004](../decisiones/0004-concurrencia-con-bloqueo-por-evento.md) a toda escritura que cambia la ocupación. Los lugares, sus precios y la modalidad se leen después de tomar el bloqueo, para no vender un lugar que el `PUT` acaba de quitar; cada issue lo prueba con peticiones simultáneas.
- #19: `ocupacion_de` consulta las asignaciones activas con su estado efectivo (un apartado vencido no ocupa, RN-20) y cuenta cualquier apartado o venta en `tiene_apartados`; pruebas de integración de RN-8 y RN-11 con ventas reales.
- #16: publicar exige `modalidad` y al menos un lugar activo.
- #22: duplicar copia `modalidad`, `filas`, `columnas` y los lugares activos.
- #24: la página pública de entrada general muestra solo cuántos quedan (ADR 0005).

## Verificación de punta a punta
1. `bash scripts/check` en verde (incluye `scripts/contrato --verificar`, migraciones, pytest, mypy y el resto de compuertas).
2. A mano, con `docker compose up`, la sesión de la spec 0002 (`$J`, `$T`) y un evento suyo `<id>`:
   ```bash
   curl -s -c $J -b $J localhost:8000/api/admin/eventos/<id>/lugares/
   # 200: modalidad null, lugares []
   curl -s -c $J -b $J -X PUT -H "X-CSRFToken: $T" -H "Content-Type: application/json" \
     -d '{"modalidad":"numerada","filas":2,"columnas":3,"lugares":[
          {"fila":0,"columna":0,"etiqueta":"A1"},{"fila":0,"columna":1,"etiqueta":" a1 "},
          {"fila":0,"columna":5,"etiqueta":"A3","precio":"-1"}]}' \
     localhost:8000/api/admin/eventos/<id>/lugares/
   # 400: lugares[0] y lugares[1] «Esta etiqueta se repite.»; lugares[2] fuera de la cuadrícula y precio negativo
   curl -s -c $J -b $J -X PUT -H "X-CSRFToken: $T" -H "Content-Type: application/json" \
     -d '{"modalidad":"numerada","filas":2,"columnas":3,"lugares":[
          {"fila":0,"columna":0,"etiqueta":"A1"},{"fila":0,"columna":2,"etiqueta":"A2","precio":"0"}]}' \
     localhost:8000/api/admin/eventos/<id>/lugares/
   # 200: dos lugares con id, A2 con precio "0.00", A1 con precio null; columna 1 es pasillo
   curl -s -c $J -b $J -X PUT -H "X-CSRFToken: $T" -H "Content-Type: application/json" \
     -d '{"modalidad":"numerada","filas":2,"columnas":3,"lugares":[
          {"id":<id de A1>,"fila":0,"columna":0,"etiqueta":"A2"},{"id":<id de A2>,"fila":0,"columna":2,"etiqueta":"A1"}]}' \
     localhost:8000/api/admin/eventos/<id>/lugares/
   # 200: etiquetas intercambiadas, mismos id
   curl -s -c $J -b $J -X PUT -H "X-CSRFToken: $T" -H "Content-Type: application/json" \
     -d '{"modalidad":"general","cupo":0}' localhost:8000/api/admin/eventos/<id>/lugares/
   # 400: «Escribe un número entero de lugares, de 1 a 1,000.»
   curl -s -c $J -b $J -X PUT -H "X-CSRFToken: $T" -H "Content-Type: application/json" \
     -d '{"modalidad":"general","cupo":80}' localhost:8000/api/admin/eventos/<id>/lugares/
   # 200: modalidad general, cupo 80, ocupados 0, lugares []
   curl -s -c $J -b $J localhost:8000/api/admin/eventos/<id>/
   # 200: modalidad "general"
   ```
3. Aislamiento a mano con la segunda cuenta de la spec 0002 (`$K`, `$T2`):
   ```bash
   curl -s -c $K -b $K -w "\n%{http_code}\n" localhost:8000/api/admin/eventos/<id>/lugares/   # 404
   curl -s -c $K -b $K -X PUT -H "X-CSRFToken: $T2" -H "Content-Type: application/json" \
     -d '{"modalidad":"general","cupo":5}' -w "\n%{http_code}\n" \
     localhost:8000/api/admin/eventos/<id>/lugares/                                            # 404, nada cambia
   ```
4. RN-8 y RN-11 con ocupación real no se pueden probar a mano hasta #19; aquí los cubren las pruebas de dominio, aplicación y API con la ocupación sustituida.

## Progreso (solo si dura varias sesiones)
