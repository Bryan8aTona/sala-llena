"""Urlconf de prueba: simula que alguien agrega rutas de administración sin clasificarlas.

Las vistas son ficticias. `admin-evento-detalle` oculta todo (como debe hacerlo una ruta bien
aislada) y `admin-evento-con-fuga` devuelve datos de una cuenta a quien los pida: sirve para
comprobar que la prueba de aislamiento falla cuando hay una fuga.
"""

from django.urls import URLPattern, URLResolver, include, path, re_path
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView


class EventoOculto(APIView):
    def get(self, request: Request, pk: int) -> Response:
        raise NotFound


class EventoConFuga(APIView):
    def get(self, request: Request, pk: int) -> Response:
        return Response({"nombre": "Función de Ana"})


class SinNombre(APIView):
    def get(self, request: Request) -> Response:
        return Response({})


urlpatterns: list[URLPattern | URLResolver] = [
    path("api/admin/eventos/<int:pk>/", EventoOculto.as_view(), name="admin-evento-detalle"),
    path("api/admin/fugas/<int:pk>/", EventoConFuga.as_view(), name="admin-evento-con-fuga"),
    path("api/admin/sin-nombre/", SinNombre.as_view()),
    path(
        "api/", include([re_path(r"^admin/regex/$", SinNombre.as_view(), name="admin-con-regex")])
    ),
    path("", include("config.urls")),
]
