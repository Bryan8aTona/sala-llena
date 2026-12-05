# ADR 0003: Vencimiento perezoso

- **Estado:** aceptada
- **Fecha:** 2026-12-05

## Contexto
RN-20 y RN-21 exigen que un apartado vencido libere sus lugares en el instante en que vence, «aunque nadie haya consultado el apartado ni haya corrido ningún proceso». RN-31 pide registrar el vencimiento en el historial con actor «sistema». El hosting gratuito de Render duerme el servicio tras 15 minutos sin tráfico.

## Decisión
Cada apartado sin pagar guarda `vence_en`. El estado efectivo se calcula al leer: `pendiente` o `avisado` con `vence_en` ≤ ahora cuenta como vencido en el mapa, el resumen, la búsqueda y las validaciones.

Toda transacción de escritura sobre un evento empieza con `vencer_pendientes(evento, ahora)`, después de bloquear el evento. Esa función pasa esos apartados a `vencido`, desactiva sus asignaciones y escribe el historial con la hora de `vence_en`.

## Alternativas descartadas
- Celery con un planificador, o un cron que vence apartados cada minuto: necesita un worker siempre encendido (con costo, y no existe en el plan gratuito), deja una ventana en la que un lugar vencido sigue ocupado y no cumple «libre al instante».
- Calcular siempre al vuelo sin materializar nunca: el historial no tendría el evento «vencido», y las restricciones de la base (índice de asignaciones activas) verían como ocupados lugares ya libres.

## Consecuencias
- Funciona igual con el servicio dormido; no hay procesos que vigilar.
- Toda consulta que decide si un lugar está ocupado debe usar el mismo filtro del estado efectivo. Se centraliza en `datos/` y tiene pruebas con el reloj controlado.
- El historial puede registrar un vencimiento después de que ocurrió, pero con la hora real de `vence_en`.
- Un evento sin escrituras puede tener apartados vencidos sin materializar indefinidamente; para quien lo lee no hay diferencia.
