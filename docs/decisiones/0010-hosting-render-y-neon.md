# ADR 0010: Hosting en Render y Neon

- **Estado:** aceptada
- **Fecha:** 2026-12-05

## Contexto
El brief pide planes gratuitos o de menor costo para desarrollo, demo y validación, contenedores para migrar sin reescribir y un PaaS de pago cuando haya eventos reales. El proveedor concreto quedó para el diseño, con precios y límites verificados.

Lo que se verificó el 2026-12-05:

- **Render gratis:** corre contenedores Docker; el servicio se duerme tras 15 minutos sin tráfico y tarda alrededor de un minuto en despertar; 750 horas al mes por espacio de trabajo; puede reiniciarse en cualquier momento; disco efímero. Su PostgreSQL gratis caduca a los 30 días y no tiene respaldos.
- **Neon gratis:** 1 GB por proyecto y 100 CU-hora al mes; la base se suspende tras 5 minutos sin uso y no caduca.

## Decisión
- **Aplicación:** servicio web Docker en el plan gratuito de Render. Para eventos reales, se pasa ese servicio a una instancia de pago (desde 7 USD al mes en la fecha de la verificación) para que no se duerma.
- **Base:** proyecto de Neon en el plan gratuito.
  - Neon crea los proyectos nuevos en PostgreSQL 18 por defecto; hay que elegir **PostgreSQL 17** al crearlo, para que coincida con el brief y con el entorno local.
- **Respaldo manual antes de cualquier prueba real, migración o restauración:**
  - comando: `docker run --rm postgres:17 pg_dump -Fc "<cadena sin pooler>" > respaldo.dump`;
  - el cliente debe ser de la misma versión mayor que el servidor;
  - se usa la cadena de conexión directa, no la del pooler;
  - Neon no admite `pg_dumpall` ni la opción `-C`;
  - para restaurar: `pg_restore` 17.
- Las credenciales solo existen en las variables de entorno de Render (`DATABASE_URL`, `SECRET_KEY`).

## Alternativas descartadas
- Todo en Render, incluida su PostgreSQL gratis: caduca a los 30 días, sin respaldos; habría que pagarla o recrearla en cuanto haya datos que importen.
- Un PaaS que solo funciona pagando desde el inicio: contradice el brief para la etapa de validación.

## Consecuencias
- La primera visita tras un rato sin uso tarda alrededor de un minuto mientras despierta el servicio, y unos segundos más mientras despierta la base. Es aceptable en la demo; antes de un evento real se pasa a la instancia de pago.
- No hay procesos en segundo plano ni disco persistente. El diseño no los necesita ([ADR 0003](0003-vencimiento-perezoso.md)).
- Como todo va en una imagen Docker con `DATABASE_URL`, migrar a otro proveedor no requiere cambios de código.
- **Pendiente:** volver a verificar precios, límites y versión de PostgreSQL antes del primer despliegue, porque estos planes cambian con frecuencia.

## Fuentes
- https://render.com/hosting/docker
- https://neon.com/faqs/free-plan-limits-and-quotas
- https://neon.com/docs/postgresql/postgres-version-support
- https://neon.com/docs/import/migrate-from-postgres
- https://neon.com/docs/guides/export-neon-postgres-compatible
