"""Límite de intentos de inicio de sesión (ADR 0007).

La clave es siempre la IP, con o sin sesión. `ScopedRateThrottle` no sirve: con sesión toma el
`pk` del usuario, así que quien inicia sesión sobre otra sesión activa esquivaría el límite por
IP, y solo admite un alcance por vista, y aquí hacen falta dos tasas.
"""

from rest_framework.request import Request
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView


class LimitePorIP(SimpleRateThrottle):
    def get_cache_key(self, request: Request, view: APIView) -> str:
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class LimiteSesionPorMinuto(LimitePorIP):
    scope = "sesion_minuto"


class LimiteSesionPorHora(LimitePorIP):
    scope = "sesion_hora"
