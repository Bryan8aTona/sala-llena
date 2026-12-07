"""Humo de punta a punta: inicio de sesión a través del proxy de Vite (ADR 0007, RNF-12).

El proxy reenvía `Origin: http://localhost:5173` a Django. Ni Vitest (servidor falso) ni el
cliente de pruebas de Django recorren ese camino: aquí corren Vite y Django de verdad, contra
la base de pruebas (RNF-1). Necesita Node y las dependencias del frontend instaladas.
"""

import json
import os
import shutil
import socket
import subprocess
import time
from collections.abc import Iterator
from http.cookiejar import CookieJar
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import (
    HTTPCookieProcessor,
    OpenerDirector,
    ProxyHandler,
    Request,
    build_opener,
)

import pytest
from pytest_django.fixtures import Settings
from pytest_django.live_server_helper import LiveServer

from config.guardia import base_responde
from config.settings import local
from sala_llena.datos.cuentas import Cuenta
from tests.conftest import CONTRASENA, RUTA_SESION

pytestmark = pytest.mark.django_db(transaction=True)

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
# El origen que manda el navegador en desarrollo, aunque aquí Vite escuche en un puerto libre.
ORIGEN_SPA = "http://localhost:5173"
# IP y no `localhost`: Node podría resolverlo a `::1` y Django escucha en IPv4.
HOST = "127.0.0.1"
SEGUNDOS_DE_ARRANQUE = 30


def puerto_libre() -> int:
    with socket.socket() as enchufe:
        enchufe.bind((HOST, 0))
        return int(enchufe.getsockname()[1])


@pytest.fixture(scope="module")
def vite(live_server: LiveServer, tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    """Servidor de desarrollo de Vite que reenvía `/api` al Django de pruebas."""
    node = shutil.which("node")
    programa = FRONTEND / "node_modules" / "vite" / "bin" / "vite.js"
    if node is None or not programa.is_file():
        pytest.fail("Esta prueba necesita Node y, en `frontend/`, haber corrido `npm ci`.")

    puerto = puerto_libre()
    registro = tmp_path_factory.mktemp("vite") / "vite.log"
    with registro.open("wb") as salida:
        proceso = subprocess.Popen(
            [node, str(programa), "--host", HOST, "--port", str(puerto), "--strictPort"],
            cwd=FRONTEND,
            env={**os.environ, "API_URL": f"http://{HOST}:{urlsplit(live_server.url).port}"},
            stdout=salida,
            stderr=subprocess.STDOUT,
        )
        try:
            limite = time.monotonic() + SEGUNDOS_DE_ARRANQUE
            while not base_responde(HOST, puerto, 0.5):  # comprueba cualquier puerto TCP
                if proceso.poll() is not None or time.monotonic() > limite:
                    pytest.fail(f"Vite no arrancó:\n{registro.read_text('utf-8', 'replace')}")
                time.sleep(0.1)
            yield f"http://{HOST}:{puerto}"
        finally:
            proceso.terminate()
            try:
                proceso.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proceso.kill()
                proceso.wait()


@pytest.fixture
def como_en_desarrollo(settings: Settings) -> Settings:
    """Aplica de `config.settings.local` lo que decide si Django acepta la petición del proxy."""
    settings.ALLOWED_HOSTS = local.ALLOWED_HOSTS
    # Con `getattr`: si alguien borra el ajuste, la prueba falla con el 403 real.
    settings.CSRF_TRUSTED_ORIGINS = getattr(local, "CSRF_TRUSTED_ORIGINS", [])
    return settings


def pedir(navegador: OpenerDirector, peticion: Request) -> tuple[int, Any]:
    peticion.add_header("Origin", ORIGEN_SPA)
    try:
        with navegador.open(peticion, timeout=30) as respuesta:
            estado, cuerpo = respuesta.status, respuesta.read()
    except HTTPError as error:
        estado, cuerpo = error.code, error.read()
    try:
        return estado, json.loads(cuerpo)
    except ValueError:  # p. ej. el error del propio proxy, que no es JSON
        return estado, cuerpo.decode("utf-8", "replace")


def iniciar_sesion(url: str, usuario: str) -> tuple[OpenerDirector, int, Any]:
    """Lo que hace la SPA: GET para recibir el token y POST con `X-CSRFToken`."""
    cookies = CookieJar()
    # Sin proxies del entorno: la petición va directo a Vite.
    navegador = build_opener(ProxyHandler({}), HTTPCookieProcessor(cookies))
    estado, cuerpo = pedir(navegador, Request(url + RUTA_SESION))
    assert estado == 401, cuerpo
    token = next(cookie.value for cookie in cookies if cookie.name == "csrftoken")
    assert token

    datos = json.dumps({"usuario": usuario, "contrasena": CONTRASENA}).encode()
    encabezados = {"Content-Type": "application/json", "X-CSRFToken": token}
    estado, cuerpo = pedir(navegador, Request(url + RUTA_SESION, datos, encabezados))
    return navegador, estado, cuerpo


def test_se_inicia_sesion_a_traves_del_proxy(
    vite: str, como_en_desarrollo: Settings, cuenta_a: Cuenta
) -> None:
    navegador, estado, cuerpo = iniciar_sesion(vite, cuenta_a.username)

    assert estado == 200, cuerpo
    assert pedir(navegador, Request(vite + RUTA_SESION)) == (
        200,
        {"usuario": "ana", "nombre": "Ana"},
    )


def test_sin_confiar_en_el_origen_de_vite_el_inicio_da_403(
    vite: str, como_en_desarrollo: Settings, cuenta_a: Cuenta
) -> None:
    """Control: demuestra en cada corrida que este recorrido detecta el error."""
    como_en_desarrollo.CSRF_TRUSTED_ORIGINS = []

    _, estado, cuerpo = iniciar_sesion(vite, cuenta_a.username)

    assert estado == 403, cuerpo
    assert cuerpo == {
        "detail": "No pudimos verificar tu petición. Recarga la página e inténtalo de nuevo."
    }
