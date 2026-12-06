"""RNF-1: las pruebas abortan si la base no es local y de pruebas."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from config.guardia import problemas_de_entorno

BACKEND = Path(__file__).resolve().parents[1]
PRUEBAS = "config.settings.pruebas"


def base(host: str = "localhost", nombre: str = "test_sala_llena") -> dict[str, object]:
    return {"HOST": host, "NAME": nombre, "TEST": {"NAME": nombre}}


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1", "db"])
def test_acepta_base_local_de_pruebas(host: str) -> None:
    assert problemas_de_entorno(PRUEBAS, base(host=host)) == []


@pytest.mark.parametrize("modulo", [None, "config.settings.local", "config.settings.produccion"])
def test_rechaza_otros_settings(modulo: str | None) -> None:
    problemas = problemas_de_entorno(modulo, base())
    assert len(problemas) == 1
    assert "DJANGO_SETTINGS_MODULE" in problemas[0]


@pytest.mark.parametrize("host", ["ep-ejemplo.us-east-2.aws.neon.tech", "10.0.0.5", ""])
def test_rechaza_host_no_local(host: str) -> None:
    problemas = problemas_de_entorno(PRUEBAS, base(host=host))
    assert len(problemas) == 1
    assert "host" in problemas[0]


def test_rechaza_base_sin_prefijo_de_pruebas() -> None:
    problemas = problemas_de_entorno(PRUEBAS, base(nombre="sala_llena"))
    assert problemas
    assert all("debe empezar con 'test_'" in p for p in problemas)


def test_rechaza_nombre_de_prueba_sin_prefijo() -> None:
    config = {"HOST": "localhost", "NAME": "test_sala_llena", "TEST": {"NAME": "sala_llena"}}
    assert len(problemas_de_entorno(PRUEBAS, config)) == 1


def correr_pytest(**variables: str) -> subprocess.CompletedProcess[str]:
    """Corre pytest en un proceso aparte con variables de entorno alteradas."""
    entorno = {**os.environ, **variables}
    return subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"],
        cwd=BACKEND,
        env=entorno,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def test_pytest_aborta_con_una_base_remota() -> None:
    resultado = correr_pytest(
        DATABASE_URL_PRUEBAS="postgres://u:p@ep-ejemplo.us-east-2.aws.neon.tech/test_x"
    )
    assert resultado.returncode == pytest.ExitCode.USAGE_ERROR
    assert "Guardia de entorno" in resultado.stderr


def test_pytest_aborta_con_settings_de_desarrollo() -> None:
    resultado = correr_pytest(DJANGO_SETTINGS_MODULE="config.settings.local")
    assert resultado.returncode == pytest.ExitCode.USAGE_ERROR
    assert "DJANGO_SETTINGS_MODULE" in resultado.stderr
