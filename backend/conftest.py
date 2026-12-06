"""Configuración raíz de pytest: guardia de entorno (RNF-1)."""

import os

import pytest
from django.conf import settings

from config.guardia import problemas_de_entorno


def pytest_configure(config: pytest.Config) -> None:
    problemas = problemas_de_entorno(
        os.environ.get("DJANGO_SETTINGS_MODULE"),
        settings.DATABASES["default"],
    )
    if problemas:
        raise pytest.UsageError(
            "Guardia de entorno: estas pruebas no pueden correr aquí.\n- " + "\n- ".join(problemas)
        )
