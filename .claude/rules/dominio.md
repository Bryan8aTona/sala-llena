---
paths:
  - "backend/sala_llena/dominio/**"
  - "backend/tests/dominio/**"
---

# Capa de dominio

- Solo biblioteca estándar. Nada de `django`, `rest_framework` ni otras capas del proyecto: `tests/test_capas.py` lo rechaza (ADR 0002).
- Montos con `Decimal` y dos cifras, nunca `float` (RNF-8). Fechas siempre con zona horaria; la hora actual llega como parámetro `ahora`, no se lee dentro de la regla, para poder probar vencimientos sin esperar.
- Los valores son `dataclass(frozen=True)` y los estados son `enum`. Los errores de negocio son excepciones propias del dominio; la API las traduce a HTTP.
- Cada regla cita su ID (`RN-n`) en el docstring y tiene pruebas en `backend/tests/dominio/` con sus casos borde de `docs/requerimientos.md`. Estas pruebas no usan la base.
