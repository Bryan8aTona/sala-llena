# ADR 0004: Concurrencia con bloqueo por evento

- **Estado:** aceptada
- **Fecha:** 2026-12-05

## Contexto
RN-14 prohíbe que un lugar quede ocupado dos veces, incluso con peticiones simultáneas, y RNF-3 lo prueba con al menos 10 peticiones a la vez. RN-17 (un apartado sin pagar por teléfono) también depende de que dos peticiones no se validen al mismo tiempo. Con el vencimiento perezoso ([ADR 0003](0003-vencimiento-perezoso.md)), «ocupado» depende de la hora, y una condición con la hora no puede ir en un índice.

## Decisión
- Toda escritura que cambia la ocupación (apartar, registrar o anular una venta, cancelar, reactivar, confirmar un vencido, editar lugares) abre una transacción y bloquea la fila del evento con `select_for_update`. Luego materializa los vencidos y valida.
- Como última defensa, la tabla `Asignacion` tiene un índice único parcial sobre `lugar` donde `activa = true`. Si una petición lo viola, responde como «lugar ya no disponible».
- RN-17 se valida dentro de ese bloqueo y no lleva índice: un índice rompería la reactivación de RN-23, que la organizadora puede hacer aunque el teléfono ya tenga otro apartado sin pagar.

## Alternativas descartadas
- Aislamiento `SERIALIZABLE` con reintentos: es correcto, pero obliga a reintentar en cada caso de uso y los errores de serialización son más difíciles de probar y explicar.
- Verificar disponibilidad y después insertar, sin bloqueo: deja una carrera entre la verificación y el insert.
- Solo el índice único sin bloqueo: no protege RN-17 ni la cuenta de cupo en entrada general, y los apartados vencidos sin materializar lo harían fallar sin razón.

## Consecuencias
- Las escrituras de un mismo evento se hacen en fila. A la escala del brief (cientos de lugares, transacciones de milisegundos) la espera es imperceptible; eventos distintos no se bloquean entre sí.
- Las lecturas no bloquean.
- Toda nueva escritura que toque ocupación debe usar el mismo patrón; se revisa en el PR y lo cubre la prueba de concurrencia de RNF-3.
