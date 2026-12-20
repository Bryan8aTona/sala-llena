"""Manejo de errores de la API: mensajes en español de México, de tú (RNF-10)."""

import math
from typing import Any

from rest_framework.exceptions import ErrorDetail, NotAuthenticated, NotFound, ParseError, Throttled
from rest_framework.response import Response
from rest_framework.views import exception_handler

MENSAJE_SIN_SESION = "Inicia sesión para continuar."
MENSAJE_NO_ENCONTRADO = "No encontrado."
MENSAJE_ILEGIBLE = "No pudimos leer los datos enviados."


def mensaje_de_limite(espera: int | None) -> str:
    """«Demasiados intentos…» con la espera en minutos redondeados hacia arriba."""
    base = "Demasiados intentos. Inténtalo de nuevo en"
    if not espera:
        return f"{base} unos minutos."
    minutos = math.ceil(espera / 60)
    return f"{base} {minutos} {'minuto' if minutos == 1 else 'minutos'}."


def manejar_error(exc: Exception, contexto: dict[str, Any]) -> Response | None:
    """Envuelve el manejador de DRF y traduce los mensajes que DRF deja en inglés.

    Se reemplaza `detail` en la excepción y no se construye otra: así `Retry-After` y
    `WWW-Authenticate` se conservan.
    """
    if isinstance(exc, NotAuthenticated):
        exc.detail = ErrorDetail(MENSAJE_SIN_SESION, code=exc.default_code)
    elif isinstance(exc, NotFound):
        # Solo se traduce el mensaje por defecto de DRF; uno que la vista ya escribió se respeta.
        if str(exc.detail) == str(NotFound.default_detail):
            exc.detail = ErrorDetail(MENSAJE_NO_ENCONTRADO, code=exc.default_code)
    elif isinstance(exc, ParseError):
        exc.detail = ErrorDetail(MENSAJE_ILEGIBLE, code=exc.default_code)
    elif isinstance(exc, Throttled):
        espera: int | None = getattr(exc, "wait", None)
        exc.detail = ErrorDetail(mensaje_de_limite(espera), code=exc.default_code)
    return exception_handler(exc, contexto)
