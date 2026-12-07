"""Fixtures compartidas. La guardia de entorno vive en `backend/conftest.py` y no se toca aquí."""

from collections.abc import Callable, Iterator

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from sala_llena.datos.cuentas import Cuenta

RUTA_SESION = "/api/admin/sesion/"
CONTRASENA = "secreta-123"


@pytest.fixture(autouse=True)
def cache_limpia() -> Iterator[None]:
    """El throttling vive en la caché: sin esto, los intentos de una prueba cuentan en la otra."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def cuenta_a(db: None) -> Cuenta:
    return Cuenta.objects.create_user(username="ana", password=CONTRASENA, nombre="Ana")


@pytest.fixture
def cuenta_b(db: None) -> Cuenta:
    return Cuenta.objects.create_user(username="beto", password=CONTRASENA, nombre="Beto")


@pytest.fixture
def cliente_de() -> Callable[[Cuenta], APIClient]:
    """Cliente con la sesión de `cuenta` ya iniciada y la verificación de CSRF activa."""

    def crear(cuenta: Cuenta) -> APIClient:
        cliente = APIClient(enforce_csrf_checks=True)
        cliente.force_login(cuenta)
        return cliente

    return crear


@pytest.fixture
def token_csrf() -> Callable[[APIClient], str]:
    """Devuelve el token CSRF vigente del cliente, pidiéndolo a la API si todavía no lo tiene."""

    def obtener(cliente: APIClient) -> str:
        if "csrftoken" not in cliente.cookies:
            cliente.get(RUTA_SESION)
        return str(cliente.cookies["csrftoken"].value)

    return obtener
