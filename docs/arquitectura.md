# Arquitectura

<!-- Lo escribe /arranque 2 tras aprobar el plan. -->

## Vista general

```mermaid
flowchart LR
  UI[Interfaz] --> Dominio[Lógica de negocio]
  Dominio --> Datos[Acceso a datos]
```

## Capas y módulos
- [Qué vive en cada capa; la lógica de negocio no depende de la interfaz ni de los datos]

## Flujo de datos
- [Cómo viaja un dato desde la interfaz hasta la persistencia y de regreso]

## Carpetas
- [Estructura del código y qué va en cada carpeta]

## Decisiones
- Ver `docs/decisiones/`.
