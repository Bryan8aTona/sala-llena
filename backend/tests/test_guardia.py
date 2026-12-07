"""RNF-1: las pruebas abortan si la base no es local y de pruebas."""

import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import NoReturn

import pytest

from config.guardia import aviso_de_base_apagada, base_responde, problemas_de_entorno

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


# --- Aviso rápido con la base apagada (issue #41) ---


def puerto_cerrado() -> int:
    """Un puerto local en el que no escucha nadie."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def test_base_responde_con_algo_escuchando() -> None:
    with socket.socket() as servidor:
        servidor.bind(("127.0.0.1", 0))
        servidor.listen()
        puerto = servidor.getsockname()[1]
        assert base_responde("127.0.0.1", puerto, 1.0)


def test_base_responde_falso_con_el_puerto_cerrado() -> None:
    assert not base_responde("127.0.0.1", puerto_cerrado(), 1.0)


def test_base_responde_pasa_el_tiempo_limite_y_lo_respeta(monkeypatch: pytest.MonkeyPatch) -> None:
    recibido: dict[str, object] = {}

    def conexion_que_se_agota(direccion: tuple[str, int], timeout: float) -> NoReturn:
        recibido.update(direccion=direccion, timeout=timeout)
        raise TimeoutError

    monkeypatch.setattr(socket, "create_connection", conexion_que_se_agota)
    assert not base_responde("localhost", 5432, 2.5)
    assert recibido == {"direccion": ("localhost", 5432), "timeout": 2.5}


def test_aviso_de_base_apagada_dice_como_levantarla() -> None:
    aviso = aviso_de_base_apagada("localhost", 5432)
    assert "bash scripts/base-local" in aviso
    assert "localhost:5432" in aviso


def test_pytest_avisa_pronto_con_la_base_apagada() -> None:
    inicio = time.monotonic()
    resultado = correr_pytest(
        DATABASE_URL_PRUEBAS=f"postgres://u:p@localhost:{puerto_cerrado()}/test_x"
    )
    assert time.monotonic() - inicio < 10
    assert resultado.returncode == pytest.ExitCode.USAGE_ERROR
    assert "bash scripts/base-local" in resultado.stderr


def test_la_guardia_va_antes_que_el_aviso_y_no_intenta_conectar_a_un_host_remoto() -> None:
    resultado = correr_pytest(
        DATABASE_URL_PRUEBAS="postgres://u:p@ep-ejemplo.us-east-2.aws.neon.tech/test_x"
    )
    assert "Guardia de entorno" in resultado.stderr
    assert "base-local" not in resultado.stderr


def test_pytest_sin_base_corre_las_pruebas_que_no_la_usan() -> None:
    resultado = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/test_capas.py"],
        cwd=BACKEND,
        env={
            **os.environ,
            "DATABASE_URL_PRUEBAS": f"postgres://u:p@localhost:{puerto_cerrado()}/test_x",
        },
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert resultado.returncode == pytest.ExitCode.OK, resultado.stdout + resultado.stderr
