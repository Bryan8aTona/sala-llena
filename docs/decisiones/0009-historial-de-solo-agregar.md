# ADR 0009: Historial de solo agregar

- **Estado:** aceptada
- **Fecha:** 2026-12-05

## Contexto
RN-31 pide que cada cambio de estado de un apartado, venta, gasto o llegada quede con fecha, hora y actor (persona organizadora, quien compra o el sistema), que nada se borre definitivamente y que el historial no se pueda editar.

## Decisión
- Una tabla `RegistroHistorial` con entidad, id, acción, actor, datos JSON y hora.
- Solo la escriben los casos de uso, dentro de la misma transacción que el cambio, así que no hay cambio sin registro ni registro sin cambio.
- No existe ruta ni caso de uso que lo edite o borre.
- Cancelar, anular y deshacer son cambios de estado, no borrados.

## Alternativas descartadas
- `django-simple-history`: es una dependencia más que guarda una copia de todos los campos en cada guardado, pero no registra la acción ni el actor «sistema» de forma natural, y duplica cada tabla.
- Una tabla de historial por entidad: multiplica el esquema sin beneficio para las consultas que se necesitan (historial de un evento en orden).

## Consecuencias
- Las acciones son explícitas y legibles, y sirven también para depurar.
- Un caso de uso que olvide escribir el historial no lo registra; las pruebas de cada caso de uso verifican su registro.
- El campo `datos` es libre; su contenido por acción se documenta en las pruebas.
- La conservación y el borrado de datos personales siguen como pregunta abierta (RN-31 frente a solicitudes de borrado).
