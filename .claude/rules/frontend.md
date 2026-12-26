---
paths:
  - "frontend/src/**"
---

# Frontend

- Sin reglas de negocio: el servidor decide disponibilidad, vencimientos y montos; la interfaz muestra y formatea.
- Los tipos de la API salen de `src/api/esquema.d.ts`, que se genera con `bash scripts/contrato`. No se edita a mano ni se escriben tipos de respuesta propios (ADR 0011).
- Datos del servidor con TanStack Query; estilos con CSS Modules (ADR 0012).
- Textos en español de México, de tú, claros y breves (RNF-10). Montos como `$1,234.00` y fechas en `America/Mexico_City` con `src/lib/formato.ts` (RNF-8, RNF-9).
- Zonas táctiles de 44 × 44 px como mínimo; el estado de un lugar no se distingue solo por color (RNF-5). Probar en 360 px de ancho primero (RNF-4).
- Cancelar, anular y deshacer piden confirmación antes de llamar a la API (RNF-11).
- Los guardados usan `useGuardar` (`src/api/guardado.ts`); el lint impide `useMutation` fuera de ahí y de `sesion.ts`.
- Mientras se guarda, bloquea el formulario que la respuesta va a reemplazar.
- Un aviso sobre una acción va junto a su botón; compruébalo a 360 px sin desplazar la pantalla.
- Al editar, envía solo los campos que la persona cambió.
- Las pruebas buscan por rol y texto visible (`getByRole`, `getByText`), no por clases ni ids.
