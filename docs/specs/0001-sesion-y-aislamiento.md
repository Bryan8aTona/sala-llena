# Spec 0001: Sesión de administración y prueba de aislamiento entre cuentas  ·  Issue #11

## Objetivo
La persona organizadora inicia, consulta y cierra sesión por la API con la sesión de Django (ADR 0007), y todo `/api/admin/` queda protegido: sin sesión se rechaza y, con la sesión de otra cuenta, todo recurso ajeno responde «no encontrado» (RN-1, RNF-2, ADR 0008). Todavía no existen modelos con datos por cuenta (DatosCobro llega en #13 y Evento en #14), así que este issue deja lista la infraestructura que esos issues usan: `de_cuenta(cuenta)` y la prueba paramétrica que detecta rutas sin cubrir.

## Alcance
- Incluye:
  - `POST`, `GET` y `DELETE /api/admin/sesion/`, con cookie de sesión `HttpOnly` y CSRF en toda petición que modifica, también en el inicio de sesión.
  - Mensaje genérico ante credenciales incorrectas y límite de intentos por IP con el throttling de DRF.
  - 401 en toda ruta de `/api/admin/` sin sesión; 403 si falla el CSRF.
  - Mensajes de error de la API en español de México, de tú (RNF-10) para 401, 403 de CSRF, 429 y credenciales incorrectas.
  - `de_cuenta(cuenta)` como método de QuerySet en `datos/`, con una prueba que falla si un modelo nuevo no lo tiene.
  - Prueba de aislamiento con su lista de rutas: falla si aparece una ruta de administración que no está clasificada.
  - Contrato OpenAPI y tipos regenerados (ADR 0011).
- Fuera de alcance:
  - Pantalla de inicio de sesión, rutas protegidas del frontend y cliente con CSRF: #12.
  - Recuperación o cambio de contraseña (#9).
  - `NUM_PROXIES` de DRF en producción: depende de cuántos proxies pone Render delante y se fija en #23 (ver «Riesgos aceptados»).
  - Límite por usuario y caché compartida entre procesos.

## Diseño

### Decisiones de la entrevista
| Tema | Decisión | Por qué |
| --- | --- | --- |
| `de_cuenta` | Método de QuerySet: `Modelo.objects.de_cuenta(cuenta)`; cada modelo declara su ruta a la cuenta | Un solo lugar; #13 y #14 solo lo heredan |
| Sin sesión | 401 sin sesión, 403 si falla el CSRF | El frontend (#12) manda al inicio de sesión solo con 401 |
| Usuario | Sin distinguir mayúsculas y sin espacios al inicio o al final | El teclado del teléfono pone mayúscula; `crear_cuenta` ya impide usuarios que solo difieren en mayúsculas |
| Duración | 30 días, se renueva con cada petición | No vence a media entrada del evento |
| Límite | Por IP: 5 por minuto y 20 por hora; cuenta todos los intentos | Nadie bloquea a la organizadora solo con saber su usuario |
| Caché | En memoria del proceso | Sin pasos nuevos de despliegue |

### Contrato de `/api/admin/sesion/`
| Método | Sesión | CSRF | Cuerpo | Respuestas |
| --- | --- | --- | --- | --- |
| `GET` | Requerida | — | — | 200 `{usuario, nombre}` · 401. Siempre deja la cookie `csrftoken` (`ensure_csrf_cookie`), también con 401: así la SPA obtiene el token antes de iniciar sesión |
| `POST` | No | Requerido aunque no haya sesión | `{usuario, contrasena}` | 200 `{usuario, nombre}` y cookie `sessionid` · 400 por campos faltantes (errores por campo de DRF) · 400 `{"detail": "Usuario o contraseña incorrectos."}` · 403 CSRF · 429 |
| `DELETE` | Requerida | Requerido | — | 204 · 401 · 403 CSRF |

- `usuario` en la respuesta es el `username` guardado, no el escrito.
- Iniciar sesión usa `django.contrib.auth.login`: cambia la llave de sesión y rota el token CSRF. Si ya había una sesión de otra cuenta, la reemplaza.
- Cerrar sesión usa `django.contrib.auth.logout`: la sesión deja de existir en el servidor.

### Mensajes (RNF-10)
| Caso | Código | `detail` |
| --- | --- | --- |
| Sin sesión | 401 | «Inicia sesión para continuar.» |
| CSRF faltante o inválido | 403 | «No pudimos verificar tu petición. Recarga la página e inténtalo de nuevo.» |
| Credenciales incorrectas, usuario inexistente o cuenta inactiva | 400 | «Usuario o contraseña incorrectos.» |
| Límite de intentos | 429 | «Demasiados intentos. Inténtalo de nuevo en 1 minuto.» o «… en N minutos.», con N = minutos redondeados hacia arriba, más el encabezado `Retry-After` de DRF |

### Archivos e interfaces
- `backend/sala_llena/datos/alcance.py` (nuevo): `DeCuentaQuerySet`, un `models.QuerySet` genérico con el atributo de clase `ruta_cuenta: ClassVar[str]` (por ejemplo `"cuenta"` para Evento, `"evento__cuenta"` para Lugar) y el método `de_cuenta(self, cuenta: Cuenta) -> Self` que filtra por esa ruta. Si una subclase no define `ruta_cuenta`, falla al llamarlo. Los modelos lo usan como `objects = EventoQuerySet.as_manager()`.
- `backend/sala_llena/aplicacion/sesion.py` (nuevo): `autenticar(usuario: str, contrasena: str) -> Cuenta | None`. Quita espacios, busca el `username` guardado con `username__iexact` y llama a `django.contrib.auth.authenticate` con ese nombre (o con el escrito si no existe, para conservar la mitigación de tiempos de `ModelBackend`). Devuelve `None` si las credenciales fallan o la cuenta está inactiva.
- `backend/sala_llena/api/autenticacion.py` (nuevo): `AutenticacionSesion(SessionAuthentication)`. `authenticate_header` devuelve `'Session'` para que DRF responda 401 en vez de 403, y `enforce_csrf` lanza `PermissionDenied` con el mensaje en español. Reemplaza a `SessionAuthentication` en `DEFAULT_AUTHENTICATION_CLASSES`.
- `backend/sala_llena/api/limites.py` (nuevo): `LimitePorIP(SimpleRateThrottle)` cuya clave es siempre la IP (`get_ident`), con o sin sesión, y sus subclases `LimiteSesionPorMinuto` (`scope = "sesion_minuto"`) y `LimiteSesionPorHora` (`scope = "sesion_hora"`). No se usa `ScopedRateThrottle`: toma el `pk` del usuario cuando hay sesión (así quien inicia sesión sobre otra sesión activa esquivaría el límite por IP) y solo admite un alcance por vista, y aquí hacen falta dos tasas.
- `backend/sala_llena/api/errores.py` (nuevo): `manejar_error`, registrado como `EXCEPTION_HANDLER`. Envuelve el de DRF y pone en español los `detail` de `NotAuthenticated` y `Throttled`.
- `backend/sala_llena/api/sesion.py` (nuevo): serializers `InicioSesionSerializer` (`usuario`, `contrasena`) y `CuentaSesionSerializer` (`usuario`, `nombre`); `VistaSesion(APIView)` con `get`, `post` y `delete`. En `POST`: `permission_classes` abierto, verificación explícita de CSRF con `AutenticacionSesion().enforce_csrf(request)` (DRF no la aplica a peticiones anónimas) y `throttle_classes` con `LimiteSesionPorMinuto` y `LimiteSesionPorHora`, solo para `POST`. `@extend_schema` con todas las respuestas para que `spectacular --fail-on-warn` pase. `ensure_csrf_cookie` se aplica a `dispatch` y no a `get`: el 401 de una petición sin sesión sale antes de llegar a `get`. `AutenticacionSesion` lleva su propia extensión de drf-spectacular (`SessionScheme` solo reconoce `SessionAuthentication` exacta).
- `backend/sala_llena/api/urls.py`: `path("admin/sesion/", VistaSesion.as_view(), name="admin-sesion")`. Convención: toda ruta de administración vive bajo `admin/` y tiene un nombre que empieza con `admin-`.
- `backend/config/settings/base.py`:
  - `DEFAULT_AUTHENTICATION_CLASSES = ["sala_llena.api.autenticacion.AutenticacionSesion"]`, `EXCEPTION_HANDLER = "sala_llena.api.errores.manejar_error"`, `DEFAULT_THROTTLE_RATES = {"sesion_minuto": "5/min", "sesion_hora": "20/hour"}` y `DEFAULT_PARSER_CLASSES = [JSONParser]`: la API solo acepta JSON (415 ante formularios) y el contrato lo refleja.
  - `SESSION_COOKIE_AGE = 30 * 24 * 60 * 60`, `SESSION_SAVE_EVERY_REQUEST = True`, `SESSION_COOKIE_HTTPONLY = True` y `SESSION_COOKIE_SAMESITE = "Lax"` explícitos. `CSRF_COOKIE_HTTPONLY` queda en `False` (la SPA lee el token).
  - `CACHES` con `LocMemCache` explícito y un comentario sobre el riesgo aceptado.
  - `produccion.py` ya tiene las cookies `Secure`; no cambia.
- `frontend/src/api/openapi.yaml` y `frontend/src/api/esquema.d.ts`: regenerados con `bash scripts/contrato`.

### Pruebas (se escriben antes que el código y citan su regla)
- `backend/tests/conftest.py` (nuevo; no toca la guardia de `backend/conftest.py`): fixture `autouse` que limpia la caché entre pruebas, para que el throttling de una no afecte a otra; fixtures `cuenta_a`, `cuenta_b` y `cliente_de(cuenta)` (cliente con `enforce_csrf_checks=True` y sesión iniciada).
- `backend/tests/datos/test_alcance.py` (RN-1):
  - `de_cuenta` devuelve solo lo de la cuenta pedida: con una subclase de prueba `ruta_cuenta = "pk"` sobre `Cuenta`, no hace falta un modelo nuevo.
  - Una subclase sin `ruta_cuenta` falla al llamar `de_cuenta`.
  - Todo modelo de la app `sala_llena`, salvo los de la lista `SIN_ALCANCE = {Cuenta}`, tiene un manager por defecto con `de_cuenta`. Hoy pasa sin casos; muerde en #13 y #14.
- `backend/tests/aplicacion/test_sesion.py`: `autenticar` con credenciales correctas, contraseña incorrecta, usuario inexistente, cuenta inactiva, y «  Ana » contra la cuenta `ana`.
- `backend/tests/api/test_sesion.py`:
  - `POST` correcto: 200 con `{usuario, nombre}`; `sessionid` con `HttpOnly`, `SameSite=Lax` y `Max-Age` de 30 días; después `GET` responde 200.
  - `POST` sin token CSRF: 403 con el mensaje en español y sin sesión creada.
  - Contraseña incorrecta y usuario inexistente dan exactamente la misma respuesta (código y cuerpo).
  - `POST` sin campos: 400 con errores por campo.
  - `GET` sin sesión: 401 con «Inicia sesión para continuar.» y cookie `csrftoken`.
  - `DELETE` con sesión y CSRF: 204, y el `GET` siguiente da 401. `DELETE` sin CSRF: 403 y la sesión sigue.
  - Iniciar sesión con la cuenta B sobre la sesión de A deja la sesión de B.
  - Con una sesión activa, el límite sigue contando por IP: seis `POST` en un minuto con la sesión de A y credenciales de B dan 429 en el sexto, y el contador es el mismo que el de un cliente sin sesión desde esa IP.
  - Límite: el sexto `POST` en un minuto da 429 con el mensaje y `Retry-After`; con el reloj del throttle adelantado (se sustituye `timer` del throttle), el intento 21 en una hora da 429 aunque cada minuto tenga menos de 5. Un `GET` o `DELETE` no consume intentos.
  - Con `SESSION_SAVE_EVERY_REQUEST`, una petición autenticada renueva la cookie.
- `backend/tests/api/test_aislamiento.py` (RN-1, RNF-2):
  - Funciones auxiliares: `rutas_admin(urlconf)` recorre el resolver y devuelve, por cada ruta cuyo patrón empieza con `api/admin/`, su nombre, su vista y sus métodos (`allowed_methods` de la vista DRF, sin `OPTIONS`); `rutas_sin_clasificar(urlconf)` devuelve las que no están en `AISLADAS` ni en `EXENTAS`.
  - `EXENTAS = {"admin-sesion": "Opera sobre la sesión de quien pide y no recibe identificadores."}`.
  - `AISLADAS: dict[str, Caso]`, vacío por ahora. `Caso` declara los métodos a probar, cómo crear con la cuenta A el recurso que la ruta pide, los argumentos de la URL, cómo comprobar que el recurso no cambió y su `tipo`, que fija lo esperado con la sesión de B (RN-1):
    - `detalle` (ruta con identificador, como `eventos/{id}/`): 404, igual que uno inexistente.
    - `coleccion` (listado o ruta sin identificador, como `eventos/` o `eventos/{id}/…` de un listado): 200 sin ningún dato de A. El caso nombra una marca única que crea para A (por ejemplo su nombre de evento) y la prueba comprueba que no aparece en el cuerpo. La creación (`POST`) en una colección siempre queda a nombre de la cuenta de la sesión: se comprueba que el recurso creado pertenece a B y no a A.
    - `singular` (un recurso propio por cuenta, como `datos-cobro/`): con B, la respuesta nunca contiene los datos de A; cuál es el resultado exacto (404 mientras B no tenga datos, o 200 con los suyos) lo decide #13 en su spec y lo declara en el caso con `esperado`.
    Así ninguna ruta de #13 o #14 necesita irse a `EXENTAS`: `EXENTAS` queda solo para rutas que no reciben ni devuelven datos de una cuenta (hoy, `admin-sesion`). Las rutas anidadas bajo un evento ajeno (`eventos/{id}/lugares/`) son `detalle` respecto del evento: 404.
  - `test_toda_ruta_admin_esta_clasificada`: `rutas_sin_clasificar` está vacía, ninguna ruta de administración carece de nombre y no hay entradas en `AISLADAS` o `EXENTAS` que ya no existan.
  - `test_detecta_una_ruta_sin_clasificar`: con `@pytest.mark.urls` hacia `tests/api/urls_ruta_nueva.py` (urlconf de prueba que agrega `api/admin/eventos/<int:pk>/` con una vista ficticia), `rutas_sin_clasificar` la reporta. Demuestra que la prueba falla cuando aparece una ruta no listada.
  - `test_sin_sesion_se_rechaza`: por cada ruta de administración y cada método, salvo (`admin-sesion`, `POST`), sin sesión responde 401. Los argumentos de la URL son ficticios (`1`, `"x"` según el convertidor): el rechazo llega antes de buscar nada.
  - `test_otra_cuenta_no_ve_ni_toca_lo_ajeno`: paramétrica sobre `AISLADAS` × métodos; con la sesión de B pide lo de A, aplica la expectativa de su `tipo` (404, o 200 sin datos de A) y comprueba que el recurso de A no cambió. Mientras `AISLADAS` esté vacía, pytest la marca como omitida; la clasificación sí corre siempre.

### Datos
Sin cambios de modelo ni migraciones. La tabla de sesiones de Django ya existe (`django.contrib.sessions` está instalado). El manager de `Cuenta` no cambia: la comparación sin mayúsculas vive en el caso de uso.

### Dependencias nuevas
Ninguna.

## Casos borde
- Usuario con mayúsculas o espacios alrededor: entra a la cuenta correcta.
- Usuario inexistente, contraseña incorrecta y cuenta inactiva: misma respuesta, sin revelar si el usuario existe.
- `POST` sin CSRF, aunque no haya sesión: 403, para que otro sitio no pueda iniciar sesión en el navegador de la persona con una cuenta ajena.
- Un inicio de sesión correcto también consume intentos; el sexto en un minuto da 429 aunque las credenciales sean buenas.
- `GET` sin sesión: 401, pero entrega la cookie `csrftoken`.
- `DELETE` sin sesión: 401 (no es una excepción de la regla general).
- Iniciar sesión estando dentro con otra cuenta: queda solo la nueva.
- Después de cerrar sesión, la cookie anterior ya no sirve aunque alguien la haya copiado.
- Ruta de administración nueva sin clasificar, sin nombre, o entrada de la lista que ya no existe: la prueba de aislamiento falla.
- Modelo nuevo de `sala_llena` sin `de_cuenta` y fuera de `SIN_ALCANCE`: la prueba de alcance falla.

## Riesgos aceptados
- La caché en memoria es por proceso: con varios workers de gunicorn, el límite real se multiplica por su número, y se reinicia al redesplegar.
- Sin `NUM_PROXIES`, DRF identifica la IP con el encabezado `X-Forwarded-For` completo, que quien ataca puede variar para eludir el límite. Un valor equivocado es peor (todas las personas compartirían el contador del proxy y se bloquearían entre sí), por eso se fija en #23 contra la topología real de Render.

## Verificación de punta a punta
1. `bash scripts/check` en verde (incluye `scripts/contrato --verificar`, pytest, mypy y el resto de compuertas).
2. A mano, con `docker compose up` y una cuenta de prueba:
   ```bash
   docker compose exec web uv run python manage.py crear_cuenta prueba --nombre "Prueba"
   J=$(mktemp)
   curl -s -c $J -b $J -o /dev/null -w "%{http_code}\n" localhost:8000/api/admin/sesion/        # 401
   T=$(awk '/csrftoken/ {print $7}' $J)
   curl -s -c $J -b $J -H "X-CSRFToken: $T" -H "Content-Type: application/json" \
     -d '{"usuario":"Prueba","contrasena":"<la contraseña>"}' localhost:8000/api/admin/sesion/   # 200 {usuario, nombre}
   curl -s -c $J -b $J localhost:8000/api/admin/sesion/                                          # 200
   T=$(awk '/csrftoken/ {print $7}' $J)
   curl -s -c $J -b $J -X DELETE -H "X-CSRFToken: $T" -o /dev/null -w "%{http_code}\n" localhost:8000/api/admin/sesion/   # 204
   curl -s -c $J -b $J -o /dev/null -w "%{http_code}\n" localhost:8000/api/admin/sesion/        # 401
   ```
   Seis `POST` con una contraseña incorrecta en menos de un minuto: el sexto responde 429 con «Demasiados intentos…».

## Progreso (solo si dura varias sesiones)
