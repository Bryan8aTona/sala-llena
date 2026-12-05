# ADR 0011: Contrato OpenAPI y tipos generados

- **Estado:** aceptada
- **Fecha:** 2026-12-05

## Contexto
El frontend usa TypeScript estricto y el backend define la forma de los datos en serializers de DRF. Si los tipos del frontend se escriben a mano, se desincronizan con la API y los errores aparecen hasta ejecutar.

## Decisión
- `drf-spectacular` genera el esquema OpenAPI desde los serializers y las vistas.
- `openapi-typescript` genera los tipos de `frontend/src/api/` desde ese esquema.
- `openapi-fetch` es el cliente HTTP tipado que los usa.
- El esquema y los tipos generados se versionan en el repositorio. La CI regenera ambos y falla si difieren de los versionados (se configura en la fase 3).

## Alternativas descartadas
- Tipos escritos a mano: se desincronizan sin aviso.
- Un generador de cliente completo (por ejemplo `openapi-generator`): genera mucho código, requiere Java y es más pesado de revisar que unos tipos.

## Consecuencias
- Un cambio en un serializer que rompe al frontend lo detecta `tsc` en `bash scripts/check`.
- Hay que anotar bien los serializers y las vistas para que el esquema sea preciso.
- Regenerar los tipos se vuelve un paso del ciclo cuando cambia la API.
