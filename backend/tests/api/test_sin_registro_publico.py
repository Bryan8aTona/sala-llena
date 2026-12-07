"""RN-2: ninguna ruta pública permite crear cuentas."""

import pytest
from django.test import Client
from django.urls import URLPattern, URLResolver, get_resolver

from sala_llena.datos.cuentas import Cuenta


def rutas(patrones: list[URLPattern | URLResolver], prefijo: str = "") -> list[str]:
    encontradas: list[str] = []
    for patron in patrones:
        texto = prefijo + str(patron.pattern)
        if isinstance(patron, URLResolver):
            encontradas.extend(rutas(patron.url_patterns, texto))
        else:
            encontradas.append(texto)
    return encontradas


@pytest.mark.django_db
@pytest.mark.parametrize("metodo", ["post", "put", "patch"])
@pytest.mark.parametrize(
    "ruta",
    [
        "/api/cuentas/",
        "/api/cuenta/",
        "/api/registro/",
        "/api/registrar/",
        "/api/auth/registration/",
    ],
)
def test_las_rutas_de_registro_no_existen(metodo: str, ruta: str) -> None:  # RN-2
    cliente = Client()
    datos = {"username": "intrusa", "password": "secreta-123", "nombre": "Intrusa"}

    respuesta = getattr(cliente, metodo)(ruta, datos, content_type="application/json")

    assert respuesta.status_code == 404
    assert not Cuenta.objects.exists()


def test_ninguna_ruta_declarada_habla_de_registro() -> None:  # RN-2
    todas = rutas(get_resolver().url_patterns)
    assert [r for r in todas if "regist" in r or "signup" in r or "cuentas" in r] == []
