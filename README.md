# Sala llena

Aplicación web para vender lugares de funciones privadas y otros eventos con cupo limitado. Quien compra aparta desde un enlace, sin crear cuenta, y transfiere por su cuenta; la persona organizadora confirma los pagos, sigue el punto de equilibrio y controla la entrada desde el teléfono.

## Requisitos

- Docker Desktop
- Python 3.13 y [uv](https://docs.astral.sh/uv/)
- Node 24 o posterior, con npm
- Git y GitHub CLI (`gh`)

## Cómo correrlo

Todo en contenedores (PostgreSQL 17, Django y Vite):

```bash
docker compose up
```

Abre http://localhost:5173. Vite reenvía `/api` a Django en el puerto 8000.

O solo la base en Docker y lo demás en tu máquina:

```bash
docker compose up -d --wait db
cd backend && uv run python manage.py migrate && uv run python manage.py runserver
cd frontend && npm ci && npm run dev
```

## Cómo verificarlo

```bash
bash scripts/check
```

Corre todas las compuertas: formato y lint (Ruff y Biome), tipos (mypy y tsc), el contrato OpenAPI, pruebas (pytest y Vitest) y build. Si hace falta, levanta la base de pruebas en Docker. La CI corre el mismo comando en cada PR.

Las pruebas solo corren contra una base local cuyo nombre empieza con `test_`; con cualquier otra configuración, pytest se detiene antes de conectarse.

En un clon nuevo, córrelo una vez antes de subir nada: copia el hook `pre-push` de git (`.githooks/`) a `.git/hooks/`; ese hook bloquea el push a `main`, el push forzado y mover o borrar un tag publicado. A un agente de Claude Code le rechaza además cualquier push de tags: los publica el dueño desde su terminal.

## Cómo se trabaja

Cada cambio nace de un issue y entra por un PR con la CI en verde. Las reglas de trabajo están en `AGENTS.md`; el diseño, en `docs/arquitectura.md`.

## Licencia

[MIT](LICENSE).
