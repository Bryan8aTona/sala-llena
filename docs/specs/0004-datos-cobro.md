# Spec 0004: Datos de cobro de la cuenta (API y pantalla)  ·  Issue #13

## Objetivo
La persona organizadora captura y edita sus datos de cobro: banco, titular, cuenta, tarjeta o CLABE, e instrucciones. Son lo que verá quien compra después de apartar (#25, #28), y sin ellos ningún evento se podrá publicar (#16) (RN-3). La API revisa el número para atrapar errores de dedo antes de que lleguen a una transferencia.

## Alcance
- Incluye:
  - Modelo `DatosCobro` uno a uno con la cuenta, su migración y sus restricciones.
  - Reglas en `dominio/cobro.py`: normalización del número y largos válidos (10 u 11 dígitos = cuenta; 16 = tarjeta con Luhn; 18 = CLABE con dígito verificador). Es regla nueva y se anota en RN-3.
  - `GET` y `PUT /api/admin/datos-cobro/`, con el caso en la prueba de aislamiento (RN-1, RNF-2).
  - Pantalla `/admin/datos-cobro` con su formulario y los errores por campo; enlace «Datos de cobro» en el encabezado del marco; aviso en el inicio mientras no existan.
  - Errores por campo de un 400 en el cliente del frontend (`api/errores.ts`), reutilizables por los formularios siguientes.
  - Mensajes en español, de tú (RNF-10). Contrato OpenAPI y tipos regenerados (ADR 0011).
  - Docs: `requerimientos.md` (RN-3), `modelo-datos.md` y `arquitectura.md`.
- Fuera de alcance:
  - Exigir datos de cobro para publicar: #16.
  - Copiarlos en el apartado al crearlo y mostrarlos a quien compra: #25 y #28. El criterio «cambiarlos no altera los apartados existentes» se prueba ahí (ver «Pendiente para otros issues»).
  - Vista previa de lo que verá quien compra: se diseña con #27 y #28.
  - Quitar los datos de cobro (no hay `DELETE`), historial de sus cambios (RN-31 no los cubre), lista de bancos o deducir el banco de la CLABE.

## Diseño

### Decisiones de la entrevista
| Tema | Decisión | Por qué |
| --- | --- | --- |
| Forma de la API | `GET` responde 404 si la cuenta aún no tiene datos; `PUT` crea o reemplaza los cuatro campos y responde 200. Sin `DELETE` | Un recurso único por cuenta; el frontend no necesita saber si ya existen para guardar. Sin borrar, un evento publicado nunca se queda sin datos de cobro |
| Cuenta, tarjeta o CLABE | Se quitan espacios y guiones y se guarda solo con dígitos. Largos válidos: 10 u 11 (cuenta), 16 (tarjeta, con Luhn) o 18 (CLABE, con dígito verificador); cualquier otro se rechaza | Un error de dedo hace fallar todas las transferencias; los dígitos verificadores atrapan todo dígito equivocado y la mayoría de los intercambios de dos vecinos |
| Banco | Texto libre, obligatorio, hasta 80 caracteres | Sin listas que mantener; acepta bancos digitales nuevos |
| Navegación | Enlace «Datos de cobro» en el encabezado del marco y aviso en el inicio mientras no existan | Se encuentran siempre, y quien empieza sabe que los necesita antes de publicar |
| Vista previa | No por ahora | La vista de quien compra se diseña en #27 y #28; una copia aquí se desfasaría |
| Al guardar | Se queda en la pantalla con los valores normalizados y el aviso «Guardamos tus datos de cobro.» | Ve de inmediato cómo quedó el número guardado |

### Contrato
| Método y ruta | Nombre | Cuerpo | Respuestas |
| --- | --- | --- | --- |
| `GET /api/admin/datos-cobro/` | `admin-datos-cobro` | — | 200 `DatosCobro` · 401 · 404 «Aún no tienes datos de cobro.» |
| `PUT /api/admin/datos-cobro/` | `admin-datos-cobro` | `GuardarDatosCobro` | 200 `DatosCobro` · 400 · 401 · 403 CSRF |

`POST`, `PATCH` y `DELETE` no existen (405). La ruta no recibe identificadores: siempre opera sobre la cuenta de la sesión (RN-1).

`GuardarDatosCobro` (cuerpo) y `DatosCobro` (respuesta) tienen los mismos campos:

| Campo | Cuerpo | Respuesta |
| --- | --- | --- |
| `banco` | Obligatorio; sin espacios alrededor; hasta 80 caracteres | Como se guardó |
| `titular` | Obligatorio; sin espacios alrededor; hasta 120 caracteres | Como se guardó |
| `cuenta_o_clabe` | Obligatorio; texto de hasta 50 caracteres antes de normalizar | Solo dígitos: `"032180000118359719"` |
| `instrucciones` | Opcional (falta = vacío); sin espacios alrededor; hasta 500 caracteres; conserva los saltos de línea | Como se guardó; `""` si no hay |

`PUT` reemplaza todo: si `instrucciones` falta, quedan vacías. Los campos desconocidos se ignoran.

### Reglas (dominio)
- **Normalización:** de `cuenta_o_clabe` se quitan los espacios en blanco y los guiones (`-`). Lo que queda debe ser solo dígitos ASCII (`0-9`).
- **Largo:** 10 u 11 dígitos (cuenta), 16 (tarjeta) o 18 (CLABE). 12 a 15, 17 y más de 18 se rechazan.
- **CLABE (18):** el dígito 18 debe ser `(10 − (Σ (dᵢ × pᵢ mod 10)) mod 10) mod 10` sobre los primeros 17, con pesos 3, 7, 1 repetidos.
- **Tarjeta (16):** algoritmo de Luhn.
- **Cuenta (10 u 11):** sin dígito verificador (cada banco usa el suyo).
- Banco, titular e instrucciones: solo forma (obligatorio y largo), en el serializer.

### Mensajes (RNF-10)
| Campo | Caso | Mensaje |
| --- | --- | --- |
| `banco` | Falta, vacío o solo espacios | «Escribe el nombre del banco.» |
| `banco` | Más de 80 | «El banco puede tener hasta 80 caracteres.» |
| `titular` | Falta, vacío o solo espacios | «Escribe el nombre del titular de la cuenta.» |
| `titular` | Más de 120 | «El nombre del titular puede tener hasta 120 caracteres.» |
| `cuenta_o_clabe` | Falta, vacío o solo espacios y guiones | «Escribe la cuenta, tarjeta o CLABE.» |
| `cuenta_o_clabe` | Más de 50 caracteres o algo que no sea dígito, espacio o guion | «Usa solo números; puedes separarlos con espacios o guiones.» |
| `cuenta_o_clabe` | Largo inválido | «Debe tener 10 u 11 dígitos (cuenta), 16 (tarjeta) o 18 (CLABE); tiene 12.» |
| `cuenta_o_clabe` | CLABE con dígito verificador inválido | «Revisa la CLABE: no es válida.» |
| `cuenta_o_clabe` | Tarjeta que no pasa Luhn | «Revisa el número de tarjeta: no es válido.» |
| `instrucciones` | Más de 500 | «Las instrucciones pueden tener hasta 500 caracteres.» |
| cualquiera | `null` | «Este campo no puede quedar vacío.» (`MENSAJE_NULO`) |
| `detail` | `GET` sin datos (404) | «Aún no tienes datos de cobro.» |

La forma del 400 es la de DRF: `{"cuenta_o_clabe": ["Revisa la CLABE: no es válida."], "banco": ["…"]}`. El dominio junta sus errores con los del serializer: si el serializer ya rechazó la forma, el dominio no corre.

### Archivos e interfaces
- `backend/sala_llena/dominio/cobro.py` (nuevo):
  - Constantes `BANCO_MAX = 80`, `TITULAR_MAX = 120`, `INSTRUCCIONES_MAX = 500`, `LARGOS_VALIDOS = frozenset({10, 11, 16, 18})`.
  - `normalizar_cuenta(texto: str) -> str`: quita espacios en blanco y guiones.
  - `clabe_valida(digitos: str) -> bool` y `luhn_valido(digitos: str) -> bool`.
  - `DatosCobroInvalidos(Exception)` con `errores: dict[str, str]`, como `EventoInvalido`.
  - `validar_cuenta(texto: str) -> str`: normaliza, aplica las reglas y devuelve los dígitos, o lanza `DatosCobroInvalidos({"cuenta_o_clabe": …})`.
- `backend/sala_llena/datos/cobro.py` (nuevo):
  - `DatosCobroQuerySet(DeCuentaQuerySet["DatosCobro"])` con `ruta_cuenta = "cuenta"`.
  - `DatosCobro`: `cuenta` `OneToOneField(Cuenta, on_delete=PROTECT, related_name="datos_cobro")`, `banco` (`CharField(80)`), `titular` (`CharField(120)`), `cuenta_o_clabe` (`CharField(18)`), `instrucciones` (`CharField(500)`, `blank=True`, defecto `""`).
  - `Meta.constraints`: CHECK `banco <> ''`; CHECK `titular <> ''`; CHECK `cuenta_o_clabe` con regex `^([0-9]{10,11}|[0-9]{16}|[0-9]{18})$`. Los dígitos verificadores solo los revisa el dominio.
- `backend/sala_llena/models.py`: exporta `DatosCobro`.
- `backend/sala_llena/migrations/0004_datos_cobro.py` (generada con `makemigrations`).
- `backend/sala_llena/aplicacion/cobro.py` (nuevo):
  - `SinDatosCobro(Exception)`.
  - `obtener_datos_cobro(cuenta) -> DatosCobro`: `DatosCobro.objects.de_cuenta(cuenta).get()`; lanza `SinDatosCobro`.
  - `guardar_datos_cobro(cuenta, *, banco, titular, cuenta_o_clabe, instrucciones) -> DatosCobro`: valida con `validar_cuenta` y guarda con `DatosCobro.objects.update_or_create(cuenta=cuenta, defaults=…)`. Dos `PUT` simultáneos de la primera vez no dan 500: el índice único de `cuenta` hace fallar el segundo `INSERT` y `update_or_create` vuelve a leer y actualiza; gana el último.
- `backend/sala_llena/api/cobro.py` (nuevo): `DatosCobroSerializer` (respuesta), `GuardarDatosCobroSerializer` (forma y mensajes; reutiliza `MENSAJE_NULO` de `api/eventos.py`), `ErrorDatosCobroSerializer` (400) y `VistaDatosCobro(APIView)` con `get`/`put`. Traduce `SinDatosCobro` a `NotFound("Aún no tienes datos de cobro.")` y `DatosCobroInvalidos` a `ValidationError`. `@extend_schema` con todas las respuestas (`--fail-on-warn`).
- `backend/sala_llena/api/urls.py`: `admin/datos-cobro/` (`admin-datos-cobro`).
- `backend/tests/api/test_aislamiento.py`: `admin-datos-cobro` en `AISLADAS`, `Caso` de tipo `singular` con `GET` y `PUT`: `crear` guarda datos de A con titular «Titular secreto de Ana» (la `marca`); `estado` lee la fila de A; `cuerpo` son datos válidos de B; `esperado = {"GET": 404, "PUT": 200}` (B aún no tiene datos; su `PUT` crea los suyos y no toca los de A).
- `frontend/src/api/errores.ts`: `ErrorApi` gana `campos: Record<string, string>` (primer mensaje de cada campo de un 400, vacío si no hay) y `erroresPorCampo(cuerpo)`. Con errores por campo, el mensaje general es «Revisa los campos marcados.»; el resto de `mensajeDeError` no cambia.
- `frontend/src/api/cobro.ts` (nuevo):
  - `type DatosCobro = components["schemas"]["DatosCobro"]` y `claveDatosCobro = ["datos-cobro"]`.
  - `useDatosCobro()`: `GET`; un 404 devuelve `null` (no es error).
  - `useGuardarDatosCobro()`: `PUT`; al terminar pone la respuesta en la caché (el aviso del inicio desaparece). Un 400 lanza `ErrorApi` con `campos`.
  - Reutiliza `conRed` de `api/sesion.ts` (se exporta).
- `frontend/src/paginas/admin/DatosCobro.tsx` y `DatosCobro.module.css` (nuevos): título «Datos de cobro» y una línea «Quien compra los verá después de apartar.». Campos con etiqueta visible:
  - «Banco» (`input`, `autoComplete="off"`).
  - «Titular de la cuenta» (`input`, `autoComplete="name"`).
  - «Cuenta, tarjeta o CLABE» (`input`, `inputMode="numeric"`, `autoComplete="off"`), con ayuda «Cuenta de 10 u 11 dígitos, tarjeta de 16 o CLABE de 18. Puedes usar espacios o guiones.».
  - «Instrucciones (opcional)» (`textarea`), con ayuda «Por ejemplo: escribe tu referencia en el concepto. Hasta 500 caracteres.».
  - Botón «Guardar» («Guardando…» y deshabilitado mientras se envía).
  - Error de un campo debajo de él, con `aria-invalid` y `aria-describedby`; el foco va al primer campo con error. Un error sin campo (red, 500, 403) va arriba del botón con `role="alert"`.
  - Al guardar: los campos toman los valores de la respuesta y aparece «Guardamos tus datos de cobro.» (`role="status"`), que se quita al volver a editar.
  - Mientras carga: «Cargando…». Si el `GET` falla: el mensaje con `role="alert"` y sin formulario. Sin datos (404): formulario vacío.
  - Sin validación en el cliente ni `maxLength`: el servidor decide (AGENTS.md).
  - Zonas táctiles de 44 px y sin desplazamiento horizontal en 360, 768 y 1280 px (RNF-4, RNF-5).
- `frontend/src/App.tsx`: ruta `datos-cobro` dentro de `/admin`.
- `frontend/src/paginas/admin/MarcoAdmin.tsx` y su CSS: enlace «Datos de cobro» en el encabezado, entre la marca y el nombre de la cuenta; envuelve a 360 px sin desbordar.
- `frontend/src/paginas/admin/MarcoAdmin.tsx` (`InicioAdmin`): si `useDatosCobro()` da `null`, aviso «Sin datos de cobro no puedes publicar eventos.» con el enlace «Agregar datos de cobro». Mientras carga o si falla, no muestra nada.
- `frontend/src/api/openapi.yaml` y `frontend/src/api/esquema.d.ts`: regenerados con `bash scripts/contrato`.
- Docs:
  - `docs/requerimientos.md`, RN-3: regla del número (normalización, largos, CLABE y Luhn), campos obligatorios y límites; caso borde nuevo: los datos de cobro se cambian pero no se quitan.
  - `docs/modelo-datos.md`: `DatosCobro` con `cuenta_o_clabe` de hasta 18 dígitos y sus CHECK.
  - `docs/arquitectura.md`: en «Rutas», `datos-cobro/` (`GET` y `PUT`); en la fila del dominio, «validación de cuenta, tarjeta o CLABE (RN-3)».

### Dependencias nuevas
Ninguna.

### Pruebas (se escriben antes que el código y citan su regla)
- `backend/tests/dominio/test_cobro.py` (RN-3):
  - `normalizar_cuenta`: «032 180-000118 359719» → «032180000118359719»; tabuladores y saltos de línea también se quitan.
  - Largos 10, 11, 16 (Luhn válido) y 18 (CLABE válida) aceptados; 9, 12, 15, 17 y 19 rechazados con el número de dígitos en el mensaje.
  - CLABE: «032180000118359719» y «002180012345678906» válidas; cambiar cualquiera de sus 18 dígitos por otro la invalida (prueba paramétrica); intercambiar «18» por «81» en la primera también.
  - Tarjeta: «4111111111111111» válida; «4111111111111112» inválida.
  - Letras, «+», «.» y dígitos no ASCII («١٢٣…») rechazados; vacío o solo espacios y guiones, «Escribe la cuenta, tarjeta o CLABE.».
- `backend/tests/datos/test_cobro.py`: la base rechaza (`IntegrityError`) banco o titular vacíos, cuenta con letras, con 12 o 19 dígitos y una segunda fila para la misma cuenta.
- `backend/tests/datos/test_alcance.py`: `DatosCobro` tiene `de_cuenta` (lo exige la prueba existente).
- `backend/tests/aplicacion/test_cobro.py`:
  - Sin datos, `obtener_datos_cobro` lanza `SinDatosCobro`. Guardar crea; guardar otra vez reemplaza la misma fila (sigue habiendo una) y unas instrucciones vacías borran las anteriores.
  - El número se guarda normalizado. Un número inválido lanza `DatosCobroInvalidos` y no cambia nada.
  - RN-1: los datos de A no se leen con la cuenta B; guardar con B crea los de B y no toca los de A.
- `backend/tests/api/test_cobro.py`: `GET` sin datos da 404 con su mensaje; `PUT` y luego `GET` dan 200 con los datos normalizados; `PUT` sin `instrucciones` las deja vacías; espacios alrededor se quitan y los saltos de línea internos de las instrucciones se conservan; cada mensaje de la tabla, y varios errores juntos en un 400; cuerpo que no es objeto da 400; `POST`, `PATCH` y `DELETE` dan 405; sin sesión 401; sin CSRF 403.
- `backend/tests/api/test_aislamiento.py`: el caso nuevo (lo exige la prueba existente).
- `frontend/src/api/errores.test.ts`: `erroresPorCampo` toma el primer mensaje de cada campo e ignora `detail` y lo que no es lista de textos; un 400 con campos da «Revisa los campos marcados.».
- `frontend/src/paginas/admin/DatosCobro.test.tsx` (con `servidorFalso`):
  - Sin datos (404), el formulario sale vacío; con datos, sale lleno.
  - Guardar envía `PUT` con los cuatro campos y el token CSRF; tras el 200 muestra «Guardamos tus datos de cobro.» y el número normalizado de la respuesta.
  - Un 400 muestra cada mensaje bajo su campo, marca `aria-invalid` y lleva el foco al primero; un 500 muestra el mensaje general con `role="alert"`.
  - Mientras envía, el botón dice «Guardando…» y está deshabilitado.
- `frontend/src/paginas/admin/admin.test.tsx`: el marco tiene el enlace «Datos de cobro» que lleva a la pantalla; el inicio muestra el aviso con 404 y no lo muestra con datos.

### Pruebas E2E del PR (`flujo.md`: los cambios de interfaz las llevan)
El repo no tiene herramienta de E2E y esta spec no agrega ninguna. Se cubre como en #12 (PR #43) y #44 (PR #50): pruebas de integración con servidor falso dentro de `scripts/check`, y la app real manejada con `driver.mjs`.
- **E2E en CI** (en «Cómo se probó» del PR, con cifras): `DatosCobro.test.tsx` y los casos nuevos de `admin.test.tsx`, que montan `App` completa con `servidorFalso`: llegar por el enlace del marco, formulario vacío o lleno, `PUT` con CSRF, errores por campo con foco, aviso de guardado y aviso del inicio. Del lado del servidor, `tests/api/test_cobro.py` y el caso de `test_aislamiento.py`. El humo del proxy de Vite (`test_humo_proxy.py`) sigue cubriendo la sesión a través del proxy.
- **E2E fuera de CI** (salida literal en el PR): el paso 4 de la verificación con `driver.mjs` contra la app real (`docker compose`): el recorrido (aviso del inicio, error de campos, guardado, aviso que desaparece, enlace del marco), la salida de `noscroll` y las medidas de controles (≥ 44 px) a 360, 768 y 1280 px, la salida de `errors` (sin errores de consola) y las capturas de la pantalla a esos tres anchos. Los `curl` de los pasos 2 y 3 van como «Verificación a mano».

## Casos borde
- Mandar los mismos datos que ya están guardados responde 200 y deja la misma fila.
- «0321 8000 0118 3597 19» se guarda como «032180000118359719» y así se muestra al volver a cargar.
- Un número de 16 dígitos se trata como tarjeta aunque la persona lo haya llamado cuenta: si no pasa Luhn, se rechaza.
- Una cuenta bancaria de 18 dígitos que no es CLABE se rechaza; es lo esperado (en México, 18 dígitos es CLABE).
- No hay forma de quitar los datos de cobro: solo se cambian. Las instrucciones sí se pueden dejar vacías.
- La pantalla no avisa de cambios sin guardar al salir; el formulario es corto.
- Al iniciar o cerrar sesión se borra la caché (ya lo hace `api/sesion.ts`): una cuenta nunca ve los datos de cobro de la anterior en el mismo navegador.
- Cambiar los datos de cobro no toca eventos ni apartados: los apartados aún no existen; su copia llega con #25.

## Pendiente para otros issues
- #16: publicar exige `DatosCobro.objects.de_cuenta(evento.cuenta).exists()` (RN-3, RN-4), con su mensaje y enlace a esta pantalla.
- #25: al crear un apartado se copia `{banco, titular, cuenta_o_clabe, instrucciones}` en `Apartado.datos_cobro` bajo el bloqueo del evento. Ahí se prueba el criterio 3 de este issue: cambiar los datos de cobro después no altera el apartado.
- #28: «Mi apartado» muestra la copia, no los datos vigentes de la cuenta.

## Verificación de punta a punta
1. `bash scripts/check` en verde (incluye `scripts/contrato --verificar`, migraciones, pytest, mypy, Vitest, tsc y build).
2. A mano, con `docker compose up` y la sesión de la spec 0002 (`$J`, `$T`). Los cuerpos llevan acentos («López»), así que se mandan desde un archivo UTF-8 con `--data-binary @` (trampa de la skill `run-sala-llena`):
   ```bash
   B=$(mktemp)
   poner() { printf '%s' "$1" > "$B"; curl -s -c $J -b $J -X PUT -H "X-CSRFToken: $T" -H "Content-Type: application/json" --data-binary @"$B" localhost:8000/api/admin/datos-cobro/; echo; }
   curl -s -c $J -b $J -w "\n%{http_code}\n" localhost:8000/api/admin/datos-cobro/
   # 404 {"detail":"Aún no tienes datos de cobro."}
   poner '{"banco":" ","titular":"Ana López","cuenta_o_clabe":"032180000118359718"}'
   # 400: banco «Escribe el nombre del banco.»; cuenta_o_clabe «Revisa la CLABE: no es válida.»
   poner '{"banco":"BBVA","titular":"Ana López","cuenta_o_clabe":"1234 5678 9012"}'
   # 400: «Debe tener 10 u 11 dígitos (cuenta), 16 (tarjeta) o 18 (CLABE); tiene 12.»
   poner '{"banco":" BBVA ","titular":"Ana López","cuenta_o_clabe":"032-180-000118359719","instrucciones":"Pon tu referencia en el concepto."}'
   # 200: banco "BBVA", cuenta_o_clabe "032180000118359719"
   poner '{"banco":"BBVA","titular":"Ana López","cuenta_o_clabe":"4111 1111 1111 1111"}'
   # 200: cuenta_o_clabe "4111111111111111", instrucciones ""
   ```
3. Aislamiento a mano con la segunda cuenta de la spec 0002 (`$K`, `$T2`):
   ```bash
   curl -s -c $K -b $K -w "\n%{http_code}\n" localhost:8000/api/admin/datos-cobro/   # 404: no ve los de la primera cuenta
   ```
4. En el navegador (http://localhost:5173/admin) con la skill `run-sala-llena`, a 360, 768 y 1280 px:
   - Con una cuenta sin datos de cobro, el inicio muestra «Sin datos de cobro no puedes publicar eventos.»; el enlace lleva al formulario vacío.
   - Guardar con banco vacío y la CLABE «032180000118359718» marca ambos campos con su mensaje y lleva el foco al banco.
   - Corregir y guardar muestra «Guardamos tus datos de cobro.» con el número solo en dígitos; al volver al inicio, el aviso ya no está.
   - El enlace «Datos de cobro» del encabezado abre el formulario lleno; nada se desborda a 360 px.

## Progreso (solo si dura varias sesiones)
