# ADR 0002: Capas con dominio puro

- **Estado:** aceptada
- **Fecha:** 2026-12-05

## Contexto
La metodología exige que la lógica de negocio viva en su propia capa, separada de la interfaz y de los datos. Las 31 reglas de negocio tienen casos borde de fechas, montos y estados que deben probarse rápido y sin base de datos.

## Decisión
El backend es un solo app Django con cuatro paquetes:

- `dominio/`: Python puro con las reglas;
- `aplicacion/`: casos de uso con transacciones e historial;
- `datos/`: modelos, migraciones y consultas;
- `api/`: DRF delgado.

Las dependencias van hacia adentro: `api` → `aplicacion` → (`dominio`, `datos`), y `datos` → `dominio` solo para tipos. `dominio/` solo importa la biblioteca estándar. Una prueba recorre los archivos de `dominio/` con `ast` y falla si encuentra un import de `django`, `rest_framework`, `aplicacion`, `datos` o `api`.

## Alternativas descartadas
- Reglas en los modelos («modelos gordos»), en los serializers o en las vistas: mezcla persistencia y HTTP con la regla, cuesta probarla sin base y se dispersa entre archivos.
- Varios apps Django (`cuentas`, `eventos`, `apartados`): crea dependencias cruzadas entre migraciones sin aportar aislamiento real, porque todo gira alrededor del evento.
- `import-linter` para vigilar las capas: es una dependencia más para algo que una prueba de veinte líneas cubre.

## Consecuencias
- Las pruebas del dominio corren en milisegundos y cubren la mayoría de los casos borde.
- Hay algo de traducción entre modelos de Django y valores del dominio (dataclasses, enums).
- La prueba de imports solo vigila `dominio/`; las demás direcciones se cuidan en la revisión del PR.
