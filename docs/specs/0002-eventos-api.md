# Spec 0002: Crear, editar y listar eventos (API)  ·  Issue #14

## Objetivo
La persona organizadora crea, edita, consulta y lista sus eventos por la API, con su configuración: fechas, precio base, vigencia, prórroga, máximo por apartado y pregunta de la nota. Todo evento nuevo empieza en `borrador` y tiene un slug público fijo. Es la base de la que cuelgan lugares (#15), publicación (#16), pantallas (#17) y apartados (#25).

## Alcance
- Incluye:
  - Modelo `Evento` (sin `modalidad`, `filas` ni `columnas`), su migración y sus restricciones CHECK.
  - Generación del slug público (nombre + código) en `dominio/`, único y fijo.
  - Validación de la configuración en `dominio/` (RN-5, RN-12, RN-15, RN-20, RN-21), con topes superiores nuevos.
  - `GET` y `POST /api/admin/eventos/`; `GET` y `PATCH /api/admin/eventos/{id}/`.
  - Casos en la prueba de aislamiento (RN-1, RNF-2).
  - Mensajes de error en español, de tú (RNF-10).
  - Contrato OpenAPI y tipos regenerados (ADR 0011).
  - Actualizar `docs/requerimientos.md` y `docs/modelo-datos.md` con las decisiones de la entrevista.
- Fuera de alcance:
  - `modalidad`, `filas`, `columnas`, lugares y precios por lugar: #15 los agrega con su migración.
  - Publicar, pausar, reanudar y «cerrar apartados» (cierre = ahora): #16. Ahí también va la regla de que un evento publicado o pausado no puede quedarse sin inicio.
  - Pantallas: #17. Duplicar: #22. Página pública: #24.
  - Borrar eventos: no hay `DELETE` (cancelar un evento es la discusión #6).
  - Historial de cambios del evento: RN-31 solo cubre apartados, ventas, gastos y llegadas.

## Diseño

### Decisiones de la entrevista
| Tema | Decisión | Por qué |
| --- | --- | --- |
| Columnas de lugares | `modalidad`, `filas` y `columnas` llegan en #15 | Cada migración viaja con el código que la usa y la prueba |
| Cierre | Se edita en #14 con `PATCH`; nulo = al inicio | El criterio del issue lo valida aquí; #16 solo agrega «cerrar» y sus efectos |
| Fechas incoherentes | Cierre sin inicio, o inicio que queda antes del cierre guardado: 400 en `cierre_apartados` | Nada cambia en silencio; la persona ajusta ambos en la misma petición |
| Topes | Vigencia y prórroga de 1 a 720 h; máximo por apartado de 1 a 100 | Evita desbordes (500) y errores de dedo. Regla nueva: se anota en RN-15, RN-20 y RN-21 |
| Precio base | Obligatorio al crear (puede ser $0.00) | Publicar no revisa el precio; un cero por descuido regalaría el evento |
| Inicio en el pasado | Se acepta | Ninguna regla lo prohíbe y sirve para eventos ya hechos; los apartados quedan cerrados solos porque cierre ≤ inicio < ahora |
| Orden del listado | Tres grupos: próximos (inicio ≥ ahora, el más cercano primero); sin inicio (creación más reciente primero); pasados (inicio más reciente primero). Empate: creación más reciente, luego `id` descendente. Sin paginar | Lo próximo arriba, lo pendiente de fecha en medio, lo viejo al final |
| Fechas sin zona | Se interpretan como `America/Mexico_City` (comportamiento de DRF con `TIME_ZONE`) y se guardan en UTC; las respuestas siempre llevan desplazamiento | El `datetime-local` del frontend se envía tal cual (RNF-9) |

### Contrato
| Método y ruta | Nombre | Cuerpo | Respuestas |
| --- | --- | --- | --- |
| `GET /api/admin/eventos/` | `admin-eventos` | — | 200 `[Evento]` en el orden de arriba · 401 |
| `POST /api/admin/eventos/` | `admin-eventos` | `nombre` y `precio_base` obligatorios; el resto opcional | 201 `Evento` · 400 por campo · 401 · 403 CSRF |
| `GET /api/admin/eventos/{id}/` | `admin-evento` | — | 200 `Evento` · 401 · 404 |
| `PATCH /api/admin/eventos/{id}/` | `admin-evento` | Cualquier subconjunto de los campos editables | 200 `Evento` · 400 por campo · 401 · 403 · 404 |

`PUT` y `DELETE` no existen (405). La ruta de otra cuenta y una inexistente dan el mismo 404 con el mismo cuerpo (RN-1).

`Evento` (respuesta):

| Campo | Tipo | Escritura |
| --- | --- | --- |
| `id` | entero | Solo lectura |
| `nombre` | texto ≤ 120, se quitan espacios alrededor, no vacío | Obligatorio al crear |
| `descripcion` | texto ≤ 1000, puede ser `""` | Opcional, defecto `""` |
| `slug_publico` | texto ≤ 47 | Solo lectura; fijo desde la creación |
| `estado` | `borrador` · `publicado` · `pausado` | Solo lectura; nace `borrador` (RN-4) |
| `inicio` | fecha y hora ISO 8601 con zona, nulo | Opcional |
| `cierre_apartados` | fecha y hora ISO 8601 con zona, nulo (nulo = al inicio) | Opcional |
| `precio_base` | decimal como texto (`"150.00"`); acepta número o texto | Obligatorio al crear |
| `max_por_apartado` | entero, defecto 6 | Opcional |
| `vigencia_horas` | entero, defecto 24 | Opcional |
| `prorroga_horas` | entero, defecto 48 | Opcional |
| `pregunta_nota` | texto ≤ 200, puede ser `""` | Opcional, defecto `""` |
| `creado_en` | fecha y hora con zona | Solo lectura |

Los campos de solo lectura que lleguen en el cuerpo se ignoran (no cambian nada). Mandar `null` en un campo que no es nulo da 400.

### Mensajes (RNF-10)
Los mensajes se declaran en `error_messages` de cada campo del serializer o en el dominio; ninguno depende de la traducción de DRF (que trata de usted).

| Campo | Caso | Mensaje |
| --- | --- | --- |
| `nombre` | Falta, vacío o solo espacios | «Escribe el nombre del evento.» |
| `nombre` | Más de 120 | «El nombre puede tener hasta 120 caracteres.» |
| `descripcion` | Más de 1000 | «La descripción puede tener hasta 1000 caracteres.» |
| `pregunta_nota` | Más de 200 | «La pregunta puede tener hasta 200 caracteres.» |
| `precio_base` | Falta | «Escribe el precio base.» |
| `precio_base` | No es número | «Escribe un precio válido, por ejemplo 150.00.» |
| `precio_base` | Más de 2 decimales | «Usa como máximo dos decimales.» |
| `precio_base` | Más de 99,999,999.99 | «El precio es demasiado alto.» |
| `precio_base` | Negativo (RN-12) | «El precio no puede ser negativo.» |
| `vigencia_horas`, `prorroga_horas` | No entero, < 1 o > 720 (RN-20, RN-21) | «Escribe un número entero de horas, de 1 a 720.» |
| `max_por_apartado` | No entero, < 1 o > 100 (RN-15) | «Escribe un número entero, de 1 a 100.» |
| `inicio`, `cierre_apartados` | Fecha inválida | «Escribe una fecha y hora válidas.» |
| `cierre_apartados` | Posterior al inicio (RN-5) | «El cierre de apartados no puede ser después del inicio.» |
| `cierre_apartados` | Sin inicio | «Primero pon la fecha de inicio.» |
| cualquiera no nulo | `null` | «Este campo no puede quedar vacío.» |
| — | 404 | `{"detail": "No encontrado."}` |
| — | Cuerpo que no es JSON válido | `{"detail": "No pudimos leer los datos enviados."}` |

El serializer valida la forma (tipo, longitud, obligatorio). Las reglas (precio ≥ 0, rangos, cierre ≤ inicio) las valida el dominio; así el serializer acepta un entero enorme y el dominio lo rechaza antes de llegar a la base.

### Archivos e interfaces
- `backend/sala_llena/dominio/codigos.py` (nuevo): `ALFABETO = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"` (el de la referencia, modelo de datos) y `generar_codigo(largo: int = 6) -> str` con `secrets.choice`. La referencia de apartados (#25) lo reutiliza.
- `backend/sala_llena/dominio/slug.py` (nuevo), en Python puro (la prueba de capas prohíbe `django.utils.text.slugify`):
  - `slugificar(texto: str) -> str`: NFKD, se quitan las marcas diacríticas y lo que no es ASCII, minúsculas, todo lo que no sea letra o número se vuelve separador, guiones colapsados y sin guiones al inicio o al final. Solo letras, números y guiones (también el `_` se vuelve guion).
  - `recortar(base: str, largo: int = 40) -> str`: si pasa de 40, corta en el último guion completo dentro de los 40; si no hay guion (una sola palabra larga), corta en 40.
  - `generar_slug(nombre: str, codigo: str) -> str`: `recortar(slugificar(nombre)) + "-" + codigo.lower()`, o solo el código si la base queda vacía. Máximo 47.
- `backend/sala_llena/dominio/eventos.py` (nuevo):
  - Constantes: `MAX_POR_APARTADO_DEFECTO = 6`, `VIGENCIA_DEFECTO = 24`, `PRORROGA_DEFECTO = 48`, `HORAS_MAX = 720`, `MAX_POR_APARTADO_TOPE = 100`.
  - `Estado(StrEnum)`: `borrador`, `publicado`, `pausado`.
  - `ConfiguracionEvento` (dataclass congelada): `inicio`, `cierre_apartados`, `precio_base: Decimal`, `max_por_apartado`, `vigencia_horas`, `prorroga_horas`.
  - `EventoInvalido(Exception)` con `errores: dict[str, str]` (campo → mensaje).
  - `validar(config: ConfiguracionEvento) -> None`: junta todos los errores y lanza `EventoInvalido` si hay alguno.
- `backend/sala_llena/datos/eventos.py` (nuevo):
  - `EventoQuerySet(DeCuentaQuerySet["Evento"])` con `ruta_cuenta = "cuenta"` y `ordenado_para_listado(ahora: datetime) -> Self` (anota el grupo con `Case`/`When` y ordena en la base; una sola consulta).
  - `Evento(models.Model)` con los campos de la tabla de arriba, `cuenta` FK → Cuenta `PROTECT`, `slug_publico` `CharField(max_length=47, unique=True)`, `precio_base` `DecimalField(10, 2)`, enteros `PositiveIntegerField` con sus defectos, `creado_en` `default=timezone.now`, `objects = EventoQuerySet.as_manager()`.
  - `Meta.constraints` (CHECK): `precio_base >= 0`; `max_por_apartado` entre 1 y 100; `vigencia_horas` y `prorroga_horas` entre 1 y 720; `cierre_apartados IS NULL OR (inicio IS NOT NULL AND cierre_apartados <= inicio)`; `estado` en sus tres valores.
- `backend/sala_llena/models.py`: exporta `Evento`.
- `backend/sala_llena/migrations/0002_evento.py` (generada con `makemigrations`).
- `backend/sala_llena/aplicacion/eventos.py` (nuevo):
  - `EventoNoEncontrado(Exception)`.
  - `crear_evento(cuenta, *, nombre, precio_base, **opcionales) -> Evento`: arma la configuración con los defectos, llama a `dominio.eventos.validar`, genera el slug y crea. Si el slug choca (`IntegrityError` dentro de un `atomic` anidado), genera otro código; tras 5 intentos lanza el error.
  - `editar_evento(cuenta, evento_id, cambios: Mapping[str, Any]) -> Evento`: en `transaction.atomic`, `Evento.objects.de_cuenta(cuenta).select_for_update().get(pk=...)` (bloqueo por evento, ADR 0004), mezcla los cambios con lo guardado, valida la configuración resultante completa y guarda. Nunca toca `slug_publico`, `estado`, `cuenta` ni `creado_en`.
  - `obtener_evento(cuenta, evento_id) -> Evento` y `listar_eventos(cuenta, ahora) -> list[Evento]`, siempre con `de_cuenta`.
- `backend/sala_llena/api/eventos.py` (nuevo): `EventoSerializer` (respuesta), `CrearEventoSerializer` y `EditarEventoSerializer` (forma y mensajes de la tabla), `VistaEventos(APIView)` con `get`/`post` y `VistaEvento(APIView)` con `get`/`patch`. Traducen `EventoInvalido` a `ValidationError(errores)` (400 por campo) y `EventoNoEncontrado` a `NotFound`. `@extend_schema` con todas las respuestas para que `spectacular --fail-on-warn` pase.
- `backend/sala_llena/api/urls.py`: `admin/eventos/` (`admin-eventos`) y `admin/eventos/<int:pk>/` (`admin-evento`).
- `backend/sala_llena/api/errores.py`: `NotFound` → «No encontrado.» y `ParseError` → «No pudimos leer los datos enviados.», explícitos.
- `frontend/src/api/openapi.yaml` y `frontend/src/api/esquema.d.ts`: regenerados con `bash scripts/contrato`.
- Docs:
  - `docs/requerimientos.md`: RN-5 (sin inicio no hay cierre), RN-15 (tope 100), RN-20 y RN-21 (tope 720 h), RN-12 (precio base obligatorio al crear).
  - `docs/modelo-datos.md`: los CHECK nuevos, la nota de que `modalidad`, `filas` y `columnas` llegan en #15 y la sección «Slug público», que deja de decir `slugify` de Django y pasa a describir `dominio/slug.py` (Python puro: NFKD, solo ASCII, `_` como guion, recorte a 40).
  - `docs/arquitectura.md`: en «Rutas», `eventos/` es listar, crear, ver y editar (sin borrar).

### Pruebas (se escriben antes que el código y citan su regla)
- `backend/tests/dominio/test_slug.py`:
  - «Función de marzo» → `funcion-de-marzo`; «¡Ñandú & Café!» → `nandu-cafe`; `mi_evento` → `mi-evento`; espacios y guiones repetidos se colapsan.
  - Un nombre sin caracteres útiles («🎬», «---») deja el slug igual al código.
  - Más de 40 caracteres: corta en el último guion completo; una sola palabra de 50 se corta en 40. El slug nunca pasa de 47.
  - `generar_codigo` usa solo el alfabeto (sin 0, O, 1, I, L) y tiene 6 caracteres.
- `backend/tests/dominio/test_eventos.py`:
  - RN-12: precio 0 válido; -0.01 rechazado.
  - RN-15, RN-20, RN-21: 1 y el tope válidos; 0 y tope + 1 rechazados, con su mensaje.
  - RN-5: cierre = inicio válido; cierre > inicio rechazado; cierre sin inicio rechazado; inicio nulo sin cierre válido.
  - Varios errores a la vez llegan juntos.
- `backend/tests/datos/test_eventos.py`: las restricciones CHECK rechazan en la base (`IntegrityError`) precio negativo, vigencia 0 y 721, máximo 101, cierre posterior al inicio y cierre sin inicio, aunque se salte el dominio.
- `backend/tests/aplicacion/test_eventos.py`:
  - RN-4: nace en `borrador`. RN-15, RN-20, RN-21: defectos 6, 24 y 48.
  - Slug: cambiar el nombre no lo cambia; si el primer código choca, se usa otro (se sustituye `generar_codigo`).
  - Editar inicio a una fecha anterior al cierre guardado: `EventoInvalido` en `cierre_apartados` y nada cambia.
  - RN-1: `obtener_evento` y `editar_evento` con otra cuenta lanzan `EventoNoEncontrado`; `listar_eventos` no incluye eventos ajenos.
  - Orden: con un `ahora` fijo y eventos próximos, sin inicio y pasados (incluido uno con inicio exactamente igual a `ahora`, que cuenta como próximo), el orden es el de las decisiones, con el desempate por creación.
- `backend/tests/api/test_eventos.py`:
  - `POST` con solo `nombre` y `precio_base`: 201 con defectos, `estado = borrador`, slug con el formato.
  - `POST` sin campos: 400 con «Escribe el nombre del evento.» y «Escribe el precio base.».
  - `estado`, `slug_publico` o `creado_en` en el cuerpo se ignoran.
  - `PATCH` parcial cambia solo lo enviado; `PATCH` de `nombre` conserva el slug.
  - Fecha sin zona `2027-03-14T20:00` se guarda como `2027-03-15T02:00Z` y se responde `2027-03-14T20:00:00-06:00`.
  - `precio_base` como número `150.5` y como texto `"150.50"` responden `"150.50"`; con tres decimales, 400.
  - `vigencia_horas` = 10**30: 400 con el mensaje, no 500.
  - `PATCH` con `inicio: null` cuando hay cierre: 400 en `cierre_apartados`.
  - `PUT` y `DELETE`: 405. Cuerpo no JSON: 400 con el mensaje en español.
  - RN-1: el listado solo trae eventos de la cuenta; el detalle de otra cuenta da el mismo 404 que uno inexistente.
- `backend/tests/api/test_aislamiento.py`: `AISLADAS` agrega `admin-eventos` (`coleccion`, `GET` y `POST`, marca = nombre único del evento de A, `dueno_de_lo_creado` desde el `id` de la respuesta) y `admin-evento` (`detalle`, `GET` y `PATCH`, `estado` = los campos guardados del evento de A).

### Datos
Tabla nueva `sala_llena_evento` (migración `0002_evento`). Sin cambios en `Cuenta`. `test_alcance.py` ya exige que `Evento` tenga `de_cuenta`.

### Dependencias nuevas
Ninguna.

## Casos borde
- Nombre con solo espacios: 400. Nombre con acentos, «ñ» o emojis: se guarda tal cual; el slug los quita o los convierte.
- Dos eventos con el mismo nombre: slugs distintos (cambia el código).
- Choque de slug: se genera otro código; la restricción única es la última defensa.
- Cierre igual al inicio: válido. Cierre sin inicio, o inicio movido antes del cierre guardado: 400 en `cierre_apartados`, sin cambios.
- Quitar el inicio (`null`) sin cierre guardado: válido en #14 (todos los eventos están en borrador hasta #16).
- Inicio en el pasado: válido.
- Precio $0.00: válido; negativo o con más de dos decimales: 400.
- Enteros fuera de rango, decimales («24.5») o texto: 400 con el mensaje del campo, nunca 500.
- Campos de solo lectura en el cuerpo: ignorados.
- Evento de otra cuenta o inexistente: mismo 404 y mismo cuerpo en `GET` y `PATCH`.
- Dos `PATCH` simultáneos al mismo evento: el bloqueo los ordena y cada uno valida contra lo guardado.

## Pendiente para otros issues
- #25 (apartar): si la organizadora mueve el inicio antes del vencimiento de apartados existentes, ningún apartado sin pagar puede vencer después del inicio (RN-20). Decidir ahí si `editar_evento` recorta los `vence_en` o si el estado efectivo usa `min(vence_en, inicio)`.
- #25 (apartar): cambiar `vigencia_horas` o `prorroga_horas` de un evento con apartados existentes. Decidir ahí si afecta a los apartados sin pagar (que guardan su `vence_en`) o solo a los que se creen o avisen después.
- #16: un evento publicado o pausado no puede quedarse sin inicio.

## Verificación de punta a punta
1. `bash scripts/check` en verde (incluye `scripts/contrato --verificar`, migraciones, pytest, mypy y el resto de compuertas).
2. A mano, con `docker compose up` y la cuenta de prueba de la spec 0001:
   ```bash
   J=$(mktemp)
   curl -s -c $J -b $J -o /dev/null localhost:8000/api/admin/sesion/
   T=$(awk '/csrftoken/ {print $7}' $J)
   curl -s -c $J -b $J -H "X-CSRFToken: $T" -H "Content-Type: application/json" \
     -d '{"usuario":"prueba","contrasena":"<la contraseña>"}' localhost:8000/api/admin/sesion/
   T=$(awk '/csrftoken/ {print $7}' $J)
   curl -s -c $J -b $J -H "X-CSRFToken: $T" -H "Content-Type: application/json" \
     -d '{"nombre":"Función de marzo","precio_base":"150","inicio":"2027-03-14T20:00"}' \
     localhost:8000/api/admin/eventos/
   # 201: estado "borrador", slug "funcion-de-marzo-xxxxxx", defectos 6/24/48, inicio con -06:00
   curl -s -c $J -b $J -X PATCH -H "X-CSRFToken: $T" -H "Content-Type: application/json" \
     -d '{"nombre":"Otra función","cierre_apartados":"2027-03-15T20:00"}' \
     localhost:8000/api/admin/eventos/<id>/
   # 400: «El cierre de apartados no puede ser después del inicio.»
   curl -s -c $J -b $J localhost:8000/api/admin/eventos/<id>/
   # 200: nombre "Función de marzo" (no "Otra función") y cierre_apartados nulo: el 400 no cambió nada
   curl -s -c $J -b $J -X PATCH -H "X-CSRFToken: $T" -H "Content-Type: application/json" \
     -d '{"nombre":"Otra función"}' localhost:8000/api/admin/eventos/<id>/
   # 200: nombre nuevo, mismo slug
   ```
   Al final, el listado de la primera cuenta:
   ```bash
   curl -s -c $J -b $J localhost:8000/api/admin/eventos/   # 200, solo los eventos de la cuenta
   ```
3. Aislamiento a mano, con una segunda cuenta:
   ```bash
   docker compose exec web uv run python manage.py crear_cuenta otra --nombre "Otra"
   K=$(mktemp)
   curl -s -c $K -b $K -o /dev/null localhost:8000/api/admin/sesion/
   T2=$(awk '/csrftoken/ {print $7}' $K)
   curl -s -c $K -b $K -H "X-CSRFToken: $T2" -H "Content-Type: application/json" \
     -d '{"usuario":"otra","contrasena":"<la contraseña>"}' localhost:8000/api/admin/sesion/
   curl -s -c $K -b $K localhost:8000/api/admin/eventos/             # 200 [] : no trae el evento de la primera cuenta
   curl -s -c $K -b $K -w "\n%{http_code}\n" localhost:8000/api/admin/eventos/<id>/     # 404
   curl -s -c $K -b $K -w "\n%{http_code}\n" localhost:8000/api/admin/eventos/999999/   # 404, mismo cuerpo
   ```

## Progreso (solo si dura varias sesiones)
