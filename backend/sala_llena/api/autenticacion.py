"""Autenticación por sesión de Django con respuestas en español (ADR 0007, RNF-10)."""

from drf_spectacular.authentication import SessionScheme
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import PermissionDenied
from rest_framework.request import Request

MENSAJE_CSRF = "No pudimos verificar tu petición. Recarga la página e inténtalo de nuevo."


class AutenticacionSesion(SessionAuthentication):
    """Sesión de Django con CSRF. Sin sesión responde 401 (no 403) para que la SPA sepa que
    debe mandar al inicio de sesión; un CSRF faltante o inválido sí es 403."""

    def authenticate_header(self, request: Request) -> str:
        return "Session"

    def enforce_csrf(self, request: Request) -> None:
        try:
            super().enforce_csrf(request)
        except PermissionDenied as error:
            raise PermissionDenied(MENSAJE_CSRF) from error


class AutenticacionSesionScheme(SessionScheme):  # type: ignore[no-untyped-call]
    """drf-spectacular solo reconoce `SessionAuthentication` exacta; esto cubre la subclase."""

    target_class = "sala_llena.api.autenticacion.AutenticacionSesion"
