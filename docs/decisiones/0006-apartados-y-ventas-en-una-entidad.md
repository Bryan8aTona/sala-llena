# ADR 0006: Apartados y ventas manuales en una entidad

- **Estado:** aceptada
- **Fecha:** 2026-12-05

## Contexto
Las ventas manuales (efectivo y cortesía, RN-26) ocupan lugares, aparecen en la búsqueda de entrada (RN-29), en el CSV (RN-30) con su tipo, en lo cobrado (RN-27) y reciben llegadas (RN-28), igual que los apartados pagados. Lo que cambia es cómo nacen y qué reglas les aplican.

## Decisión
Una sola tabla `Apartado` con `tipo` ∈ {`transferencia`, `efectivo`, `cortesia`}:

- Las ventas manuales nacen en `pagado`, y anularlas es pasarlas a `cancelado` con `cancelado_por = organizadora`.
- Todas tienen referencia.
- Solo `transferencia` tiene `token_privado` y teléfono obligatorio. Lo garantizan restricciones CHECK, y la ruta pública filtra por tipo.
- Las reglas propias del apartado en línea (RN-15, RN-17, RN-18, vigencia, aviso) solo se aplican en el caso de uso `apartar`.

## Alternativas descartadas
- Tablas separadas `Apartado` y `VentaManual`: duplica la búsqueda, la exportación, las llegadas, la generación de referencias únicas entre dos tablas y el cálculo de lo cobrado, o exige uniones en cada consulta.

## Consecuencias
- Lo cobrado es la suma de los apartados `pagado`, y las cortesías suman $0 porque sus asignaciones valen $0.
- Algunos campos no aplican a todos los tipos (`token_privado`, `vence_en`, `avisado_en`, `datos_cobro`). Las restricciones CHECK impiden combinaciones inválidas.
- Una venta manual nunca se puede consultar por enlace privado.
