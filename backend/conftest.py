"""Configuración raíz de pytest: guardia de entorno (RNF-1)."""

import os

import pytest
from django.conf import settings

from config.guardia import (
    PUERTO_POR_OMISION,
    TIEMPO_LIMITE_DE_BASE,
    aviso_de_base_apagada,
    base_responde,
    problemas_de_entorno,
)


def pytest_configure(config: pytest.Config) -> None:
    base = settings.DATABASES["default"]
    problemas = problemas_de_entorno(os.environ.get("DJANGO_SETTINGS_MODULE"), base)
    if problemas:
        raise pytest.UsageError(
            "Guardia de entorno: estas pruebas no pueden correr aquí.\n- " + "\n- ".join(problemas)
        )


def usa_la_base(item: pytest.Item) -> bool:
    fixtures = getattr(item, "fixturenames", ())
    return item.get_closest_marker("django_db") is not None or any(
        nombre in fixtures for nombre in ("db", "transactional_db")
    )


def pytest_collection_finish(session: pytest.Session) -> None:
    """Avisa pronto si la base está apagada, pero solo si alguna prueba la va a usar.

    Corre después de la guardia de `pytest_configure`, así que el host ya es local (RNF-1).
    Las pruebas puras (el dominio) siguen corriendo sin base.
    """
    if not any(usa_la_base(item) for item in session.items):
        return
    base = settings.DATABASES["default"]
    host = str(base["HOST"])
    puerto = int(base.get("PORT") or PUERTO_POR_OMISION)
    if not base_responde(host, puerto, TIEMPO_LIMITE_DE_BASE):
        raise pytest.UsageError(aviso_de_base_apagada(host, puerto))
