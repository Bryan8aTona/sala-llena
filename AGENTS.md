# Sala llena
Aplicación web para vender lugares de funciones privadas y otros eventos con cupo limitado. Quien compra aparta desde un enlace y transfiere por su cuenta; la persona organizadora confirma pagos, sigue el punto de equilibrio y controla la entrada desde el teléfono.

## Comandos
- Verificar todo: `bash scripts/check` (con Docker Desktop abierto: levanta la base de pruebas si hace falta).
- Desarrollo: `docker compose up` → http://localhost:5173 (Vite reenvía `/api` a Django en el puerto 8000).
- Pruebas de un archivo: `cd backend && uv run pytest tests/<ruta>.py` · `cd frontend && npx vitest run src/<ruta>.test.tsx`.
- Después de cambiar serializers o vistas: `bash scripts/contrato` y versiona `frontend/src/api/` (ADR 0011).
- Migraciones: `cd backend && uv run python manage.py makemigrations`.

## Pruebas
- Backend: pytest con pytest-django en `backend/tests/`, espejo de las capas (`dominio/`, `aplicacion/`, `api/`). Frontend: Vitest con Testing Library, junto al componente (`*.test.tsx`).
- Cada regla de negocio tiene prueba; se escribe antes que el código y cita su ID (`RN-n`).
- El dominio se prueba sin base; casos de uso y API, con `@pytest.mark.django_db` contra PostgreSQL.
- Las pruebas nunca tocan el entorno real: `config.settings.pruebas` solo lee `DATABASE_URL_PRUEBAS`, y `backend/conftest.py` aborta pytest si los settings no son los de pruebas, si el host no es local o si la base no empieza con `test_` (RNF-1). No la desactives ni la rodees.
- Toda ruta de administración nueva entra en la prueba de aislamiento entre cuentas (RNF-2).
- `tests/test_humo_proxy.py` inicia sesión a través del proxy de Vite: pytest necesita Node y `frontend/node_modules`.

## Estructura
- `backend/sala_llena/`: `api/` (DRF delgado) → `aplicacion/` (casos de uso: transacción, bloqueo del evento, vencimientos, historial) → `dominio/` (reglas en Python puro) y `datos/` (modelos y consultas).
- La lógica de negocio vive en `dominio/`; nunca en modelos, serializers, vistas ni en el frontend.
- Toda consulta de administración pasa por `de_cuenta(cuenta)` (ADR 0008).
- Fuente de verdad: `docs/requerimientos.md` (reglas con ID). Arquitectura: `docs/arquitectura.md`. Decisiones: `docs/decisiones/`. Specs: `docs/specs/`.

## Estilo
- Nombres en español y sin acentos ni ñ en identificadores: `apartar`, `vence_en`, `aplicacion`.
- Montos con `Decimal` (RNF-8); fechas con zona horaria, guardadas en UTC (RNF-9).
- Textos para el usuario final en español de México, de tú, claros y breves (RNF-10).

## Flujo de Git
- issue → rama `<tipo>/<número>-<slug>` → PR con "Closes #N" → CI verde → merge del dueño.
- Conventional Commits en español; cuerpo con qué y por qué.

## Límites
- Siempre: correr `bash scripts/check` antes de dar algo por terminado; en issues, PRs y commits hablar del producto, nunca de la persona.
- Preguntar antes: agregar una dependencia; cambiar el modelo de datos o una regla de negocio; tocar la CI o `.claude/`.
- Nunca: push a `main`, merge de un PR, publicar un tag, desplegar o migrar producción, leer o editar `.env`, borrar datos (incluidos los volúmenes de Docker). Para lo irreversible, da el comando exacto y deja que lo ejecute el dueño.

## Trampas técnicas
- `AUTH_USER_MODEL = "sala_llena.Cuenta"` debe definirse junto con la primera migración (ADR 0007): cambiar el modelo de usuario después obliga a rehacer la base.
- TypeScript está fijo en 5.9: `openapi-typescript` usa la API de JavaScript del compilador, que TypeScript 7 (nativo) no tiene.
- `django-stubs` va en la serie 5.2 para coincidir con Django 5.2 LTS; por eso `djangorestframework-stubs` queda por debajo de 3.18.2.
- En Windows, las carpetas montadas en Docker no avisan de cambios: Vite usa sondeo (`VITE_POLLING`) y el entorno virtual del contenedor vive en un volumen aparte del `.venv` local.
