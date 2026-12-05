# ADR 0012: Bibliotecas del frontend

- **Estado:** aceptada
- **Fecha:** 2026-12-05

## Contexto
La SPA tiene tres zonas (público, administración, entrada), casi todo su estado son datos del servidor, y debe verse bien en 360, 768 y 1280 px con accesibilidad básica (RNF-4, RNF-5). Conviene pocas dependencias.

## Decisión
- **React Router** para las rutas de las tres zonas.
- **TanStack Query** para pedir, guardar en caché, recargar e invalidar datos del servidor, con estados de carga y error uniformes.
- **CSS Modules**, que ya trae Vite, con variables CSS para colores y espacios. No hay biblioteca de componentes; los pocos componentes (cuadrícula, botones, diálogos de confirmación) se hacen a la medida para controlar contraste y zonas táctiles de 44 × 44 px.

## Alternativas descartadas
- Redux u otro gestor de estado global: casi todo el estado vive en el servidor; TanStack Query lo cubre con menos código.
- Pedir datos con `fetch` y `useEffect` a mano: repite la lógica de carga, error y recarga en cada pantalla.
- Tailwind CSS: agrega otra herramienta y otra sintaxis; CSS Modules basta para pocas pantallas.
- Una biblioteca de componentes (MUI, Chakra): pesa más y cuesta adaptarla al estilo y a las reglas de accesibilidad propias.

## Consecuencias
- Tres dependencias de ejecución en el frontend (más React y el cliente de [ADR 0011](0011-contrato-openapi-y-tipos-generados.md)).
- Los estilos y componentes base hay que escribirlos, pero son pocos y quedan bajo control.
