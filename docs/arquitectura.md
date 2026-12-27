# Arquitectura

Fuente: `docs/brief.md` y `docs/requerimientos.md`. Cada decisión tiene su porqué en `docs/decisiones/`.

## Vista general

Un monolito Django con una SPA React servida desde el mismo origen y en un solo contenedor ([ADR 0001](decisiones/0001-monolito-django-con-spa-en-el-mismo-origen.md)). La base es PostgreSQL 17 en Neon y la aplicación corre en Render ([ADR 0010](decisiones/0010-hosting-render-y-neon.md)).

```mermaid
flowchart LR
  Nav["Navegador (teléfono o computadora)"] -->|HTTPS| Web
  subgraph Render["Render: un contenedor Docker"]
    Web["Django + WhiteNoise"]
    SPA["SPA React (archivos estáticos)"]
    API["api/ (DRF)"]
    App["aplicacion/ (casos de uso)"]
    Dom["dominio/ (Python puro)"]
    Dat["datos/ (modelos y consultas)"]
    Web --> SPA
    Web -->|/api/| API
    API --> App
    App --> Dom
    App --> Dat
    Dat --> Dom
  end
  Dat -->|SQL| DB[("Neon: PostgreSQL 17")]
```

En local, `docker compose` levanta PostgreSQL 17, Django y el servidor de desarrollo de Vite, que reenvía `/api` a Django.

## Capas y módulos

El backend es un solo app Django (`backend/sala_llena/`) dividido en capas ([ADR 0002](decisiones/0002-capas-con-dominio-puro.md)). Una capa solo importa las que su fila permite.

| Capa | Carpeta | Contiene | Puede importar |
| --- | --- | --- | --- |
| Dominio | `dominio/` | Reglas de negocio en Python puro: máquina de estados del apartado; cálculo de vencimientos (RN-20, RN-21, RN-23); validación de cuenta, tarjeta o CLABE (RN-3); normalización de teléfono (RN-16), de etiquetas (RN-9) y de texto para búsqueda (RN-29); generación de referencia y slug (RN-19); apertura de apartados (RN-4, RN-5); límites por teléfono (RN-17, RN-18); resumen y punto de equilibrio (RN-27); validación de cuadrícula y cupo (RN-9, RN-10, RN-11) | Solo la biblioteca estándar (`decimal`, `datetime`, `dataclasses`, `enum`, `unicodedata`, `secrets`) |
| Casos de uso | `aplicacion/` | Una función por acción (`apartar`, `avisar`, `cancelar`, `confirmar_pago`, `reactivar`, `registrar_venta`, `anular_venta`, `registrar_llegada`, `duplicar_evento`…) y las consultas que necesita la API. Abre la transacción, bloquea el evento, vence lo que corresponda, llama al dominio, persiste y escribe el historial. Siempre recibe la `cuenta` o un token público | `dominio`, `datos` |
| Datos | `datos/` | Modelos Django, migraciones, consultas con alcance de cuenta (`de_cuenta(cuenta)`) y consultas agregadas del resumen y del mapa | `dominio` (solo tipos y enums) |
| API | `api/` | Serializers, vistas y URLs de DRF, delgados: validan la forma de la petición, llaman al caso de uso y traducen los errores de dominio a HTTP | `aplicacion` |
| Configuración | `backend/config/` | Settings (`base`, `local`, `pruebas`, `produccion`), URLs raíz y WSGI | — |

- Una prueba recorre `dominio/` con `ast` y falla si importa `django`, `rest_framework` u otra capa del proyecto.
- El frontend no contiene reglas de negocio: el servidor decide todo, y la interfaz muestra y formatea.
- Aislamiento entre cuentas: toda consulta de administración pasa por `de_cuenta(cuenta)`, y una prueba paramétrica recorre todas las rutas de administración con la sesión de otra cuenta ([ADR 0008](decisiones/0008-aislamiento-por-cuenta-en-las-consultas.md)).
- Vencimientos sin procesos en segundo plano ([ADR 0003](decisiones/0003-vencimiento-perezoso.md)) y concurrencia resuelta con un bloqueo por evento ([ADR 0004](decisiones/0004-concurrencia-con-bloqueo-por-evento.md)).

### Frontend (`frontend/src/`)

| Carpeta | Contiene |
| --- | --- |
| `paginas/publico/` | Página del evento, apartar y «mi apartado» (enlace privado) |
| `paginas/admin/` | Inicio de sesión, eventos, lugares, apartados, ventas, gastos, datos de cobro y resumen |
| `paginas/entrada/` | Búsqueda y registro de llegadas |
| `componentes/` | Cuadrícula de lugares, confirmación de acciones destructivas (RNF-11), campos de monto y fecha |
| `api/` | Tipos generados del esquema OpenAPI y cliente tipado ([ADR 0011](decisiones/0011-contrato-openapi-y-tipos-generados.md)) |
| `api/cliente.ts`, `api/sesion.ts` | Cliente con `X-CSRFToken` en toda petición que modifica (lee la cookie en cada llamada y, si falta, la pide con `GET /api/admin/sesion/`), hooks de sesión y mensajes de error en español (`api/errores.ts`). Un 401 en otra ruta de administración marca la sesión como caducada |
| `api/guardado.ts` | Cómo escriben la caché los guardados (datos de cobro, evento, lugares, ventas y gastos): la respuesta no entra si cambió la cuenta ni la pisa una lectura vieja, y sin respuesta clara (red o 5xx) se lee de nuevo. Al volver a una pantalla con un guardado en curso se espera a que termine, y si falló sin que nadie lo viera, se avisa; al duplicar, con el error del servidor salvo que la sesión haya caducado. Si la sesión cambia o caduca, lo enviado en cada guardado se borra; de uno que falló sin verse queda solo la marca para avisar. Sin conexión, el guardado queda en pausa y sale solo al volver |
| `paginas/admin/Eventos*.tsx`, `EventoNuevo.tsx`, `EventoDetalle.tsx`, `api/eventos.ts` | Rutas `/admin` (lista), `/admin/eventos/nuevo` y `/admin/eventos/:id` (edición y botones publicar, pausar, reanudar y cerrar apartados según `estado` y `apartados_abiertos`, que calcula el servidor). Las fechas se muestran en hora de Ciudad de México (`lib/formato.ts`); el campo `datetime-local` se envía sin zona y el servidor lo lee como hora de Ciudad de México. Al editar, `cierre_apartados` solo se envía si la persona lo cambió, para no reabrir apartados cerrados con un valor viejo (RN-5). El 400 de publicar se muestra como lista de lo que falta, con enlace a datos de cobro y al campo de inicio; los lugares faltantes enlazan a su editor. Cada tarjeta de la lista tiene «Duplicar» (RN-6), que abre el borrador nuevo con un aviso de lo que falta; un fallo se avisa junto al botón y, sin respuesta clara, pide revisar la lista antes de repetir |
| `paginas/admin/EditorLugares.tsx`, `api/lugares.ts`, `lib/cuadricula.ts` | Ruta `/admin/eventos/:id/lugares`: modalidad, cuadrícula (etiqueta, precio y pasillo por celda) o cupo; guarda el estado completo con un `PUT`. Antes de guardar dice cuántos lugares guardados se quitarán (al cambiar de modalidad, reducir la cuadrícula o marcar pasillos; bajar el cupo no avisa). El 400 marca cada celda con error |
| `paginas/admin/Ventas.tsx`, `api/ventas.ts` | Ruta `/admin/eventos/:id/ventas`: vender en la cuadrícula o por cantidad, lista de ventas vigentes y anular con confirmación (RNF-11). La clave por intento se conserva tras cualquier error y solo cambia con un 200 o 201, o si la persona elige registrar otra venta tras el 409 «con otros datos», que trae la `venta` ya guardada y la pantalla la resalta. No suma totales: muestra el que responde el servidor |
| `paginas/admin/Gastos.tsx`, `api/gastos.ts` | Ruta `/admin/eventos/:id/gastos`: agregar, editar en la fila (una a la vez, y solo se envían los campos cambiados) y anular con confirmación (RNF-11), con el total que responde el servidor. La clave por intento (`lib/intento.ts`) sigue la misma regla que en ventas. Tras el 409 «con otros datos» se elige entre conservar el registrado o agregar otro aparte. Si el gasto ya no está vigente al guardar (409 o 404), la lista se lee de nuevo y el mensaje queda arriba de ella |
| `componentes/Confirmacion.tsx` | Confirmación en el mismo lugar antes de anular (RNF-11); el foco empieza en «no» |
| `componentes/SinConexion.tsx` | Aviso de un guardado en pausa por falta de red, junto al botón que lo envió y al volver a su pantalla. Toma el foco para quedar a la vista y pide no cerrar la página, porque lo pendiente vive en memoria |
| `componentes/Cuadricula.tsx` | Cuadrícula de lugares reutilizable (editor, ventas y apartar): se desplaza dentro de su caja (RNF-4), celdas de al menos 44 px y estados libre, ocupado y elegido con marca y nombre accesible, no solo color (RNF-5) |
| `componentes/RutaProtegida.tsx` | Todo `/admin/*` exige sesión; sin ella redirige a `/admin/entrar` y recuerda la ruta pedida. Al iniciar o cerrar sesión se borra la caché de datos para no mostrar los de otra cuenta |
| `lib/formato.ts` | Montos como `$1,234.00` (RNF-8) y fechas en `America/Mexico_City` (RNF-9) |

Bibliotecas: [ADR 0012](decisiones/0012-bibliotecas-del-frontend.md).

## Flujo de datos

### Apartar (el caso crítico)

1. La SPA envía `POST /api/publico/eventos/{slug}/apartados/` con lugares o cantidad, nombre, teléfono y nota.
2. La vista valida la forma y llama a `aplicacion.apartar()`.
3. `apartar()` abre `transaction.atomic` y bloquea la fila del evento con `select_for_update`.
4. `vencer_pendientes(evento, ahora)` marca como `vencido` todo apartado sin pagar con `vence_en` ≤ ahora, desactiva sus asignaciones y escribe el historial con actor «sistema» y la hora del vencimiento.
5. El dominio valida apertura (RN-4, RN-5), máximo (RN-15), teléfono (RN-16), un apartado sin pagar por teléfono (RN-17), intentos (RN-18) y lugares libres (RN-14), y calcula `vence_en` (RN-20).
6. Se insertan el apartado y sus asignaciones con el precio vigente. El índice único parcial de asignaciones activas es la última defensa contra un lugar asignado dos veces.
7. Se escribe el historial y se confirma la transacción.
8. Responde 201 con la referencia, el enlace privado, el total y los datos de cobro copiados.

### Lecturas

El mapa de lugares, el resumen y la búsqueda calculan el estado efectivo al instante: un apartado `pendiente` o `avisado` con `vence_en` ≤ ahora cuenta como vencido aunque nadie lo haya materializado (RN-20, RN-27). Cada lectura usa un número fijo de consultas, sin importar cuántos lugares o apartados haya (RNF-7).

### Rutas

| Grupo | Rutas |
| --- | --- |
| Público | `GET /api/publico/eventos/{slug}/` · `POST /api/publico/eventos/{slug}/apartados/` · `GET /api/publico/apartados/{token}/` · `POST /api/publico/apartados/{token}/aviso/` · `POST /api/publico/apartados/{token}/cancelar/` |
| Sesión | `POST/DELETE /api/admin/sesion/` · `GET /api/admin/sesion/` (cuenta actual) |
| Administración | `datos-cobro/` (`GET` ver, 404 si aún no hay; `PUT` crear o reemplazar; sin borrar) · `eventos/` (listar, crear, ver y editar; sin borrar; y acciones `publicar`, `pausar`, `reanudar`, `cerrar`, `duplicar`) · `eventos/{id}/lugares/` (`GET` ver y `PUT` configurar el estado completo: modalidad, cuadrícula y lugares, o cupo) · `eventos/{id}/apartados/` (búsqueda y acciones `confirmar`, `cancelar`, `reactivar`) · `eventos/{id}/ventas/` (`GET` las vigentes, `POST` registrar) y `eventos/{id}/ventas/{venta_id}/anular/` · `eventos/{id}/gastos/` (`GET` los vigentes y su total, `POST` agregar), `eventos/{id}/gastos/{gasto_id}/` (`PATCH`; sin borrar) y `eventos/{id}/gastos/{gasto_id}/anular/` · `eventos/{id}/resumen/` · `eventos/{id}/entrada/?q=` · `asignaciones/{id}/llegada/` (POST registra, DELETE deshace) · `eventos/{id}/lista-entrada.csv` · `eventos/{id}/historial/` |
| Comando | `python manage.py crear_cuenta` (RN-2) |

Registrar una venta lleva una `clave` (UUID) por intento: repetirla responde 200 con la misma venta en lugar de 201. Si los lugares pedidos ya no están libres, faltan lugares configurados o la clave ya se usó con otros datos, responde 409 con `detail`, `lugares` (los `id` ocupados) y `venta` sin vender nada (RN-14, RN-26); `venta` es la ya registrada cuando la clave se usó con otros datos, y nula en los demás casos. `anular` no lleva cuerpo y repetirlo no cambia nada.

Agregar un gasto también lleva una `clave` (UUID) por intento: repetirla responde 200 con el mismo gasto, aunque esté anulado, en lugar de 201. La clave con otros datos, y editar un gasto anulado, responden 409 con `detail` y `gasto`, el guardado. El `total` de la lista lo suma el servidor, solo de los vigentes, y admite más cifras que un monto (RN-7, RNF-8). `anular` no lleva cuerpo y repetirlo no cambia nada.

Las acciones `publicar`, `pausar`, `reanudar` y `cerrar` son `POST` sin cuerpo y responden el evento completo. `publicar` responde 400 con una clave por requisito que falta (`inicio`, `lugares`, `datos_cobro`); las cuatro responden 409 con `detail` cuando la acción no aplica al estado (RN-4, RN-5). Repetir una acción responde 200 sin cambios. El evento trae `apartados_abiertos`, calculado en el servidor con la hora del servidor: las pantallas y apartar usan esa misma regla.

`duplicar` es un `POST` sin cuerpo que responde 201 con el borrador nuevo, con la misma forma que al crear; cada petición crea otro y no hay 400 ni 409 (RN-6).

Todas las rutas de administración van bajo `/api/admin/`. El CSV se entrega en UTF-8 con BOM para que Excel muestre bien acentos y «ñ» (RN-30). La página pública de un evento en borrador responde «no disponible» (RN-4) y nunca incluye nombres, teléfonos, notas, referencias ni datos de cobro (RNF-6).

### Sesión de administración

Sesión de Django ([ADR 0007](decisiones/0007-sesion-de-django-y-cuenta-propia.md)); la spec completa está en `docs/specs/0001-sesion-y-aislamiento.md`.

| Método | Sesión | CSRF | Respuestas |
| --- | --- | --- | --- |
| `GET /api/admin/sesion/` | Requerida | — | 200 `{usuario, nombre}` · 401. Siempre deja la cookie `csrftoken`, también con 401: la SPA obtiene el token antes de iniciar sesión |
| `POST /api/admin/sesion/` | No | Requerido | 200 `{usuario, nombre}` · 400 (campos faltantes o «Usuario o contraseña incorrectos.») · 403 · 429 |
| `DELETE /api/admin/sesion/` | Requerida | Requerido | 204 · 401 · 403 |

- Sin sesión, toda ruta de `/api/admin/` responde 401 y la SPA manda al inicio de sesión solo con ese código; un CSRF faltante o inválido es 403. La API solo acepta JSON.
- La cookie `sessionid` es `HttpOnly` y `SameSite=Lax`, dura 30 días y se renueva con cada petición. El usuario se compara sin espacios alrededor y sin distinguir mayúsculas.
- Límite de intentos del `POST`: 5 por minuto y 20 por hora **por IP** (`api/limites.py`), con o sin sesión; un inicio correcto también cuenta. La caché es en memoria del proceso: con varios workers el límite real se multiplica y se reinicia al redesplegar. `NUM_PROXIES` de DRF se fija en #23 contra la topología real de Render; sin él, quien ataca puede variar `X-Forwarded-For` para eludir el límite.
- Errores en español (RNF-10): `api/errores.py` traduce 401 y 429; `api/autenticacion.py`, el 403 de CSRF.

### Cómo se agrega una ruta de administración

1. Va bajo `admin/` en `api/urls.py` y su nombre empieza con `admin-`.
2. Sus consultas pasan por `Modelo.objects.de_cuenta(cuenta)` (`datos/alcance.py`): el modelo hereda `DeCuentaQuerySet`, declara `ruta_cuenta` (`"cuenta"`, `"evento__cuenta"`…) y se usa con `as_manager()`. `tests/datos/test_alcance.py` falla si un modelo nuevo no lo tiene.
3. Se clasifica en `tests/api/test_aislamiento.py` (RN-1, RNF-2), o la prueba falla: en `AISLADAS` con un `Caso` (`detalle`, `coleccion` o `singular`, que cubra todos sus métodos) o, solo si no recibe ni devuelve datos de una cuenta, en `EXENTAS` con la razón.

## Entornos y guardia de pruebas

| Entorno | Base | Settings | Credenciales |
| --- | --- | --- | --- |
| Local | PostgreSQL 17 en `docker compose` (host `db` o `localhost`) | `config.settings.local` | `.env` local, nunca en el repositorio |
| Pruebas (local y CI) | Base `test_…` en el mismo PostgreSQL local o en el servicio de la CI | `config.settings.pruebas` | Fijas y sin valor fuera de la prueba |
| Producción | Neon | `config.settings.produccion` | Solo en las variables de entorno de Render |

Guardia (RNF-1): un `conftest.py` en la raíz del backend aborta la sesión de pytest, antes de crear la base, si:

- `DJANGO_SETTINGS_MODULE` no es `config.settings.pruebas`;
- el host de la base no está en {`localhost`, `127.0.0.1`, `db`};
- o el nombre de la base no empieza con `test_`.

La guardia tiene su propia prueba. Se implementa en la fase 3.

Prueba de humo del proxy (`backend/tests/test_humo_proxy.py`): levanta el servidor de Vite delante de un Django de pruebas y hace el inicio de sesión como la SPA en desarrollo, con `Origin: http://localhost:5173` y los orígenes de confianza de `config.settings.local`; un segundo caso, sin ellos, espera el 403. Corre con el resto de pytest en `bash scripts/check`, así que necesita Node y `frontend/node_modules`.

## Despliegue

Una imagen Docker de varias etapas: Node 24 construye la SPA y la imagen final de Python 3.13 la copia en los estáticos de Django, que sirve WhiteNoise detrás de gunicorn. Desplegar y migrar producción lo hace solo el dueño del repositorio, a mano y tras un respaldo (`docs/brief.md`, «Acciones irreversibles»). El procedimiento de respaldo está en la [ADR 0010](decisiones/0010-hosting-render-y-neon.md).

## Dependencias

Se instalan en la fase 3. El formateador, el lint y el gestor de paquetes también se eligen ahí.

### Backend

| Dependencia | Para qué | Decisión |
| --- | --- | --- |
| `django` 5.2 LTS | Framework web, ORM, migraciones, sesiones y CSRF | Brief |
| `djangorestframework` | API JSON: serializers, vistas, permisos y throttling | Brief, [ADR 0007](decisiones/0007-sesion-de-django-y-cuenta-propia.md) |
| `drf-spectacular` | Genera el esquema OpenAPI del que salen los tipos del frontend | [ADR 0011](decisiones/0011-contrato-openapi-y-tipos-generados.md) |
| `psycopg` 3 | Controlador de PostgreSQL recomendado por Django 5.2 | — |
| `gunicorn` | Servidor WSGI de producción (el servidor de desarrollo de Django no es para producción) | [ADR 0001](decisiones/0001-monolito-django-con-spa-en-el-mismo-origen.md) |
| `whitenoise` | Sirve la SPA y los estáticos desde Django sin otro servidor | [ADR 0001](decisiones/0001-monolito-django-con-spa-en-el-mismo-origen.md) |
| `dj-database-url` | Lee la `DATABASE_URL` que da el hosting en lugar de varias variables sueltas | [ADR 0010](decisiones/0010-hosting-render-y-neon.md) |
| `pytest`, `pytest-django` (desarrollo) | Pruebas con fixtures y base de pruebas de Django | Brief |
| `mypy` (desarrollo) | Revisión de tipos | Brief |
| `django-stubs`, `djangorestframework-stubs` (desarrollo) | Que mypy entienda los modelos, querysets y vistas de Django y DRF | Brief |

### Frontend

| Dependencia | Para qué | Decisión |
| --- | --- | --- |
| `react`, `react-dom` | Interfaz | Brief |
| `react-router` | Rutas de la SPA (público, administración, entrada) | [ADR 0012](decisiones/0012-bibliotecas-del-frontend.md) |
| `@tanstack/react-query` | Caché, recarga y estados de carga y error de los datos del servidor | [ADR 0012](decisiones/0012-bibliotecas-del-frontend.md) |
| `openapi-fetch` | Cliente HTTP tipado con los tipos generados | [ADR 0011](decisiones/0011-contrato-openapi-y-tipos-generados.md) |
| `openapi-typescript` (desarrollo) | Genera los tipos TypeScript desde el esquema OpenAPI | [ADR 0011](decisiones/0011-contrato-openapi-y-tipos-generados.md) |
| `vitest` (desarrollo) | Pruebas del frontend con la misma configuración de Vite | Brief |
| `@testing-library/react` (desarrollo) | Probar componentes como los usa la persona: por texto y rol, no por detalles internos | — |

## Carpetas

```
backend/
├── config/               # settings por entorno, urls raíz, wsgi
├── sala_llena/
│   ├── dominio/          # reglas de negocio en Python puro
│   ├── aplicacion/       # casos de uso: transacción, bloqueo, historial
│   ├── datos/            # modelos, migraciones, consultas
│   ├── api/              # serializers, vistas y urls de DRF
│   └── management/commands/crear_cuenta.py
├── tests/                # espejo de las capas: dominio/, aplicacion/, api/
└── conftest.py           # guardia de entorno (RNF-1)
frontend/
├── src/
│   ├── paginas/{publico,admin,entrada}/
│   ├── componentes/
│   ├── api/              # tipos generados y cliente
│   └── lib/
└── vite.config.ts
Dockerfile                # imagen de producción de varias etapas
docker-compose.yml        # desarrollo local
```

## Decisiones

| ADR | Decisión |
| --- | --- |
| [0001](decisiones/0001-monolito-django-con-spa-en-el-mismo-origen.md) | Monolito Django con SPA React en el mismo origen y un contenedor |
| [0002](decisiones/0002-capas-con-dominio-puro.md) | Capas con dominio puro verificadas por una prueba de imports |
| [0003](decisiones/0003-vencimiento-perezoso.md) | Vencimiento perezoso, sin procesos en segundo plano |
| [0004](decisiones/0004-concurrencia-con-bloqueo-por-evento.md) | Bloqueo por evento e índice único de asignaciones activas |
| [0005](decisiones/0005-lugares-como-filas-en-ambas-modalidades.md) | Lugares como filas también en entrada general |
| [0006](decisiones/0006-apartados-y-ventas-en-una-entidad.md) | Apartados y ventas manuales en una sola entidad |
| [0007](decisiones/0007-sesion-de-django-y-cuenta-propia.md) | Sesión de Django con CSRF y modelo de cuenta propio |
| [0008](decisiones/0008-aislamiento-por-cuenta-en-las-consultas.md) | Aislamiento por cuenta en las consultas y prueba por ruta |
| [0009](decisiones/0009-historial-de-solo-agregar.md) | Historial en una tabla de solo agregar |
| [0010](decisiones/0010-hosting-render-y-neon.md) | Hosting en Render y Neon |
| [0011](decisiones/0011-contrato-openapi-y-tipos-generados.md) | Contrato OpenAPI y tipos TypeScript generados |
| [0012](decisiones/0012-bibliotecas-del-frontend.md) | React Router, TanStack Query y CSS Modules |
