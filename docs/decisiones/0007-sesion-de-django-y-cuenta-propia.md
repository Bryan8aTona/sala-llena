# ADR 0007: Sesión de Django y modelo de cuenta propio

- **Estado:** aceptada
- **Fecha:** 2026-12-05

## Contexto
Solo la persona organizadora inicia sesión (o quien comparte su cuenta). Quien compra no tiene cuenta y entra por enlaces. Las cuentas se crean por comando (RN-2). La SPA y la API comparten origen ([ADR 0001](0001-monolito-django-con-spa-en-el-mismo-origen.md)).

## Decisión
- Autenticación con la sesión de Django: cookie `HttpOnly`, `Secure` en producción y `SameSite=Lax`, con protección CSRF en toda petición que modifica.
- DRF usa `SessionAuthentication`.
- El modelo de usuario es propio (`Cuenta`, basado en `AbstractUser`) desde la primera migración.
- El inicio de sesión tiene límite de intentos con el throttling integrado de DRF.

## Alternativas descartadas
- JWT guardado en el navegador: si se guarda en `localStorage`, cualquier XSS lo roba; además obliga a renovar tokens y no aporta nada con un solo origen.
- Usar el `User` de Django sin modelo propio: cambiarlo después de la primera migración es una de las migraciones más costosas de Django.

## Consecuencias
- No hay registro público ni recuperación de contraseña por correo. La recuperación sigue como pregunta abierta; mientras tanto, el dueño la cambia por comando.
- La SPA debe leer el token CSRF de la cookie y enviarlo en cada petición que modifica.
- El límite de intentos de inicio de sesión no protege el apartado público contra teléfonos inventados; eso sigue como pregunta abierta en los requerimientos.
