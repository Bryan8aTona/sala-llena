"""Convención: toda ruta de administración vive bajo `admin/` y su nombre empieza con `admin-`.

`tests/api/test_aislamiento.py` falla si aparece una ruta de administración sin clasificar.
"""

from django.urls import URLPattern, URLResolver, path

from sala_llena.api.cobro import VistaDatosCobro
from sala_llena.api.eventos import VistaEvento, VistaEventos
from sala_llena.api.lugares import VistaLugaresEvento
from sala_llena.api.sesion import VistaSesion

urlpatterns: list[URLPattern | URLResolver] = [
    path("admin/sesion/", VistaSesion.as_view(), name="admin-sesion"),
    path("admin/datos-cobro/", VistaDatosCobro.as_view(), name="admin-datos-cobro"),
    path("admin/eventos/", VistaEventos.as_view(), name="admin-eventos"),
    path("admin/eventos/<int:pk>/", VistaEvento.as_view(), name="admin-evento"),
    path(
        "admin/eventos/<int:pk>/lugares/",
        VistaLugaresEvento.as_view(),
        name="admin-evento-lugares",
    ),
]
