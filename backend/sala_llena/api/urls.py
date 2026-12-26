"""Convención: toda ruta de administración vive bajo `admin/` y su nombre empieza con `admin-`.

`tests/api/test_aislamiento.py` falla si aparece una ruta de administración sin clasificar.
"""

from django.urls import URLPattern, URLResolver, path

from sala_llena.api.cobro import VistaDatosCobro
from sala_llena.api.eventos import (
    VistaCerrar,
    VistaDuplicar,
    VistaEvento,
    VistaEventos,
    VistaPausar,
    VistaPublicar,
    VistaReanudar,
)
from sala_llena.api.gastos import VistaAnularGasto, VistaGasto, VistaGastos
from sala_llena.api.lugares import VistaLugaresEvento
from sala_llena.api.sesion import VistaSesion
from sala_llena.api.ventas import VistaAnularVenta, VistaVentas

urlpatterns: list[URLPattern | URLResolver] = [
    path("admin/sesion/", VistaSesion.as_view(), name="admin-sesion"),
    path("admin/datos-cobro/", VistaDatosCobro.as_view(), name="admin-datos-cobro"),
    path("admin/eventos/", VistaEventos.as_view(), name="admin-eventos"),
    path("admin/eventos/<int:pk>/", VistaEvento.as_view(), name="admin-evento"),
    path("admin/eventos/<int:pk>/publicar/", VistaPublicar.as_view(), name="admin-evento-publicar"),
    path("admin/eventos/<int:pk>/pausar/", VistaPausar.as_view(), name="admin-evento-pausar"),
    path("admin/eventos/<int:pk>/reanudar/", VistaReanudar.as_view(), name="admin-evento-reanudar"),
    path("admin/eventos/<int:pk>/cerrar/", VistaCerrar.as_view(), name="admin-evento-cerrar"),
    path("admin/eventos/<int:pk>/duplicar/", VistaDuplicar.as_view(), name="admin-evento-duplicar"),
    path(
        "admin/eventos/<int:pk>/lugares/",
        VistaLugaresEvento.as_view(),
        name="admin-evento-lugares",
    ),
    path("admin/eventos/<int:pk>/ventas/", VistaVentas.as_view(), name="admin-evento-ventas"),
    path(
        "admin/eventos/<int:pk>/ventas/<int:venta_id>/anular/",
        VistaAnularVenta.as_view(),
        name="admin-venta-anular",
    ),
    path("admin/eventos/<int:pk>/gastos/", VistaGastos.as_view(), name="admin-evento-gastos"),
    path("admin/eventos/<int:pk>/gastos/<int:gasto_id>/", VistaGasto.as_view(), name="admin-gasto"),
    path(
        "admin/eventos/<int:pk>/gastos/<int:gasto_id>/anular/",
        VistaAnularGasto.as_view(),
        name="admin-gasto-anular",
    ),
]
