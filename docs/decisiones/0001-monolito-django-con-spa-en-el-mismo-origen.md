# ADR 0001: Monolito Django con SPA React en el mismo origen

- **Estado:** aceptada
- **Fecha:** 2026-12-05

## Contexto
El brief fija Django + DRF en el backend y React + TypeScript + Vite en el frontend. La persona organizadora inicia sesión desde el teléfono, sobre todo en Safari y Chrome. El hosting inicial es gratuito y conviene tener un solo servicio que desplegar y mantener.

## Decisión
Un solo contenedor Docker. El build de Vite se copia en los estáticos de Django y lo sirve WhiteNoise detrás de gunicorn. La API responde bajo `/api/`, y cualquier otra ruta devuelve el `index.html` de la SPA. En desarrollo, el servidor de Vite reenvía `/api` a Django, de modo que el navegador siempre ve un solo origen.

## Alternativas descartadas
- Frontend en un hosting estático aparte y API en otro dominio: obliga a CORS y a cookies entre sitios, que Safari bloquea por defecto con su prevención de rastreo. Además son dos despliegues y dos configuraciones de entorno.
- Plantillas de Django sin SPA: el brief eligió React con TypeScript, y la cuadrícula de lugares interactiva se beneficia de un cliente rico.

## Consecuencias
- La sesión y la protección CSRF de Django funcionan sin configuración extra ([ADR 0007](0007-sesion-de-django-y-cuenta-propia.md)).
- Un despliegue publica frontend y backend juntos; no pueden quedar desfasados.
- La imagen necesita una etapa de Node para el build, y Django debe enrutar las rutas de la SPA hacia `index.html` sin tapar `/api/` ni `/admin` de Django.
- Escalar frontend y backend por separado no es posible, pero a esta escala (300 lugares por evento) no hace falta.
