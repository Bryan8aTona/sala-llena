"""Sesión de administración: iniciar, consultar y cerrar (ADR 0007, spec 0001; RN-1, RNF-10)."""

from collections.abc import Callable
from typing import Any

import pytest
from django.contrib.sessions.models import Session
from rest_framework.test import APIClient

from sala_llena.api.limites import LimitePorIP
from sala_llena.datos.cuentas import Cuenta
from tests.conftest import CONTRASENA, RUTA_SESION

pytestmark = pytest.mark.django_db

MENSAJE_SIN_SESION = "Inicia sesión para continuar."
MENSAJE_CSRF = "No pudimos verificar tu petición. Recarga la página e inténtalo de nuevo."
MENSAJE_CREDENCIALES = "Usuario o contraseña incorrectos."
TREINTA_DIAS = 30 * 24 * 60 * 60

Respuesta = Any  # la respuesta del cliente de pruebas; los stubs no tipan `.json()`
Iniciar = Callable[[APIClient, str, str], Respuesta]
ClienteDe = Callable[[Cuenta], APIClient]
TokenCsrf = Callable[[APIClient], str]


@pytest.fixture
def anonimo() -> APIClient:
    return APIClient(enforce_csrf_checks=True)


@pytest.fixture
def iniciar(token_csrf: TokenCsrf) -> Iniciar:
    """POST de inicio de sesión con el token CSRF vigente del cliente."""

    def post(cliente: APIClient, usuario: str, contrasena: str) -> Respuesta:
        return cliente.post(
            RUTA_SESION,
            {"usuario": usuario, "contrasena": contrasena},
            format="json",
            HTTP_X_CSRFTOKEN=token_csrf(cliente),
        )

    return post


# --- POST: iniciar sesión ---------------------------------------------------------------------


def test_inicio_correcto_devuelve_la_cuenta_y_la_cookie_de_sesion(
    anonimo: APIClient, iniciar: Iniciar, cuenta_a: Cuenta
) -> None:  # RN-1
    respuesta = iniciar(anonimo, "ana", CONTRASENA)

    assert respuesta.status_code == 200
    assert respuesta.json() == {"usuario": "ana", "nombre": "Ana"}
    cookie = respuesta.cookies["sessionid"]
    assert cookie["httponly"]
    assert cookie["samesite"] == "Lax"
    assert int(cookie["max-age"]) == TREINTA_DIAS
    assert anonimo.get(RUTA_SESION).status_code == 200


def test_el_usuario_de_la_respuesta_es_el_guardado_no_el_escrito(
    anonimo: APIClient, iniciar: Iniciar, cuenta_a: Cuenta
) -> None:
    respuesta = iniciar(anonimo, "  ANA ", CONTRASENA)

    assert respuesta.status_code == 200
    assert respuesta.json() == {"usuario": "ana", "nombre": "Ana"}


def test_inicio_sin_token_csrf_da_403_y_no_crea_sesion(
    anonimo: APIClient, cuenta_a: Cuenta
) -> None:
    respuesta = anonimo.post(
        RUTA_SESION, {"usuario": "ana", "contrasena": CONTRASENA}, format="json"
    )

    assert respuesta.status_code == 403
    assert respuesta.json() == {"detail": MENSAJE_CSRF}
    assert "sessionid" not in respuesta.cookies
    assert not Session.objects.exists()


def test_inicio_con_token_csrf_invalido_da_403(anonimo: APIClient, cuenta_a: Cuenta) -> None:
    respuesta = anonimo.post(
        RUTA_SESION,
        {"usuario": "ana", "contrasena": CONTRASENA},
        format="json",
        HTTP_X_CSRFTOKEN="token-falso",
    )

    assert respuesta.status_code == 403
    assert respuesta.json() == {"detail": MENSAJE_CSRF}
    assert not Session.objects.exists()


def test_iniciar_sesion_rota_el_token_csrf(
    anonimo: APIClient, iniciar: Iniciar, token_csrf: TokenCsrf, cuenta_a: Cuenta
) -> None:
    antes = token_csrf(anonimo)

    respuesta = iniciar(anonimo, "ana", CONTRASENA)

    assert respuesta.status_code == 200
    assert respuesta.cookies["csrftoken"].value != antes


def test_un_post_sin_csrf_no_gasta_intentos_de_la_ip(
    anonimo: APIClient, iniciar: Iniciar, cuenta_a: Cuenta
) -> None:
    for _ in range(10):  # p. ej. un formulario de otro sitio en el navegador de la persona
        assert anonimo.post(RUTA_SESION, {}, format="json").status_code == 403

    assert iniciar(anonimo, "ana", CONTRASENA).status_code == 200


def test_el_inicio_de_sesion_solo_acepta_json(
    anonimo: APIClient, token_csrf: TokenCsrf, cuenta_a: Cuenta
) -> None:
    respuesta = anonimo.post(
        RUTA_SESION,
        {"usuario": "ana", "contrasena": CONTRASENA},
        HTTP_X_CSRFTOKEN=token_csrf(anonimo),
        content_type="application/x-www-form-urlencoded",
    )

    assert respuesta.status_code == 415
    assert "sessionid" not in respuesta.cookies


def test_contrasena_incorrecta_y_usuario_inexistente_dan_la_misma_respuesta(
    anonimo: APIClient, iniciar: Iniciar, cuenta_a: Cuenta
) -> None:
    mala = iniciar(anonimo, "ana", "no-es-esta-1")
    inexistente = iniciar(anonimo, "nadie", "no-es-esta-1")

    assert (mala.status_code, mala.json()) == (400, {"detail": MENSAJE_CREDENCIALES})
    assert (inexistente.status_code, inexistente.json()) == (mala.status_code, mala.json())
    assert "sessionid" not in mala.cookies


def test_cuenta_inactiva_da_la_misma_respuesta_que_credenciales_incorrectas(
    anonimo: APIClient, iniciar: Iniciar, cuenta_a: Cuenta
) -> None:
    cuenta_a.is_active = False
    cuenta_a.save()

    respuesta = iniciar(anonimo, "ana", CONTRASENA)

    assert (respuesta.status_code, respuesta.json()) == (400, {"detail": MENSAJE_CREDENCIALES})


def test_inicio_sin_campos_da_400_con_errores_por_campo(
    anonimo: APIClient, token_csrf: TokenCsrf
) -> None:
    respuesta = anonimo.post(RUTA_SESION, {}, format="json", HTTP_X_CSRFTOKEN=token_csrf(anonimo))

    assert respuesta.status_code == 400
    assert set(respuesta.json()) == {"usuario", "contrasena"}


def test_iniciar_con_la_cuenta_b_sobre_la_sesion_de_a_deja_solo_la_de_b(
    cliente_de: ClienteDe, iniciar: Iniciar, cuenta_a: Cuenta, cuenta_b: Cuenta
) -> None:  # RN-1
    cliente = cliente_de(cuenta_a)
    sesion_de_a = cliente.cookies["sessionid"].value

    respuesta = iniciar(cliente, "beto", CONTRASENA)

    assert respuesta.status_code == 200
    assert cliente.get(RUTA_SESION).json() == {"usuario": "beto", "nombre": "Beto"}
    assert not Session.objects.filter(session_key=sesion_de_a).exists()


# --- GET: quién soy ---------------------------------------------------------------------------


def test_get_con_sesion_devuelve_la_cuenta(cliente_de: ClienteDe, cuenta_a: Cuenta) -> None:
    respuesta = cliente_de(cuenta_a).get(RUTA_SESION)

    assert respuesta.status_code == 200
    assert respuesta.json() == {"usuario": "ana", "nombre": "Ana"}


def test_get_sin_sesion_da_401_y_entrega_la_cookie_csrf(anonimo: APIClient) -> None:
    respuesta = anonimo.get(RUTA_SESION)

    assert respuesta.status_code == 401
    assert respuesta.json() == {"detail": MENSAJE_SIN_SESION}
    assert respuesta["WWW-Authenticate"] == "Session"
    assert respuesta.cookies["csrftoken"].value


def test_una_peticion_autenticada_renueva_la_cookie_de_sesion(
    cliente_de: ClienteDe, cuenta_a: Cuenta
) -> None:
    respuesta = cliente_de(cuenta_a).get(RUTA_SESION)

    cookie = respuesta.cookies["sessionid"]
    assert int(cookie["max-age"]) == TREINTA_DIAS


# --- DELETE: cerrar sesión --------------------------------------------------------------------


def test_cerrar_sesion_da_204_y_la_sesion_deja_de_existir(
    cliente_de: ClienteDe, token_csrf: TokenCsrf, cuenta_a: Cuenta
) -> None:
    cliente = cliente_de(cuenta_a)
    cookie_copiada = cliente.cookies["sessionid"].value

    respuesta = cliente.delete(RUTA_SESION, HTTP_X_CSRFTOKEN=token_csrf(cliente))

    assert respuesta.status_code == 204
    assert cliente.get(RUTA_SESION).status_code == 401
    # Aunque alguien haya copiado la cookie, ya no sirve.
    ladron = APIClient(enforce_csrf_checks=True)
    ladron.cookies["sessionid"] = cookie_copiada
    assert ladron.get(RUTA_SESION).status_code == 401


def test_cerrar_sesion_sin_csrf_da_403_y_la_sesion_sigue(
    cliente_de: ClienteDe, cuenta_a: Cuenta
) -> None:
    cliente = cliente_de(cuenta_a)

    respuesta = cliente.delete(RUTA_SESION)

    assert respuesta.status_code == 403
    assert respuesta.json() == {"detail": MENSAJE_CSRF}
    assert cliente.get(RUTA_SESION).status_code == 200


def test_cerrar_sesion_sin_sesion_da_401(anonimo: APIClient, token_csrf: TokenCsrf) -> None:
    respuesta = anonimo.delete(RUTA_SESION, HTTP_X_CSRFTOKEN=token_csrf(anonimo))

    assert respuesta.status_code == 401
    assert respuesta.json() == {"detail": MENSAJE_SIN_SESION}


# --- Límite de intentos -----------------------------------------------------------------------


def test_el_sexto_intento_en_un_minuto_da_429_con_mensaje_y_retry_after(
    anonimo: APIClient, iniciar: Iniciar, cuenta_a: Cuenta
) -> None:
    for _ in range(5):
        assert iniciar(anonimo, "ana", "no-es-esta-1").status_code == 400

    respuesta = iniciar(anonimo, "ana", "no-es-esta-1")

    assert respuesta.status_code == 429
    assert respuesta.json() == {"detail": "Demasiados intentos. Inténtalo de nuevo en 1 minuto."}
    assert int(respuesta["Retry-After"]) > 0


def test_un_inicio_correcto_tambien_consume_intentos(
    anonimo: APIClient, iniciar: Iniciar, cuenta_a: Cuenta
) -> None:
    for _ in range(5):
        iniciar(anonimo, "ana", "no-es-esta-1")

    assert iniciar(anonimo, "ana", CONTRASENA).status_code == 429


def test_el_limite_por_hora_corta_aunque_cada_minuto_tenga_pocos_intentos(
    anonimo: APIClient, iniciar: Iniciar, cuenta_a: Cuenta, monkeypatch: pytest.MonkeyPatch
) -> None:
    reloj = [1_000_000.0]
    monkeypatch.setattr(LimitePorIP, "timer", staticmethod(lambda: reloj[0]))
    for _ in range(20):
        assert iniciar(anonimo, "ana", "no-es-esta-1").status_code == 400
        reloj[0] += 100  # un intento cada 100 s: nunca más de uno por minuto

    respuesta = iniciar(anonimo, "ana", "no-es-esta-1")

    assert respuesta.status_code == 429
    espera = int(respuesta["Retry-After"])
    assert espera > 60
    minutos = -(-espera // 60)
    assert respuesta.json() == {
        "detail": f"Demasiados intentos. Inténtalo de nuevo en {minutos} minutos."
    }


def test_get_y_delete_no_consumen_intentos(
    anonimo: APIClient, iniciar: Iniciar, token_csrf: TokenCsrf, cuenta_a: Cuenta
) -> None:
    token = token_csrf(anonimo)
    for _ in range(10):
        assert anonimo.get(RUTA_SESION).status_code == 401
        assert anonimo.delete(RUTA_SESION, HTTP_X_CSRFTOKEN=token).status_code == 401

    for _ in range(5):
        assert iniciar(anonimo, "ana", "no-es-esta-1").status_code == 400


def test_con_sesion_activa_el_limite_sigue_contando_por_ip(
    cliente_de: ClienteDe, iniciar: Iniciar, cuenta_a: Cuenta, cuenta_b: Cuenta
) -> None:  # RN-1
    con_sesion = cliente_de(cuenta_a)

    for _ in range(5):
        assert iniciar(con_sesion, "beto", "no-es-esta-1").status_code == 400

    assert iniciar(con_sesion, "beto", CONTRASENA).status_code == 429


def test_el_contador_de_la_ip_es_el_mismo_con_o_sin_sesion(
    cliente_de: ClienteDe, anonimo: APIClient, iniciar: Iniciar, cuenta_a: Cuenta, cuenta_b: Cuenta
) -> None:  # RN-1
    con_sesion = cliente_de(cuenta_a)
    for _ in range(3):
        iniciar(con_sesion, "beto", "no-es-esta-1")
    for _ in range(2):
        iniciar(anonimo, "beto", "no-es-esta-1")

    assert iniciar(anonimo, "beto", "no-es-esta-1").status_code == 429
    assert iniciar(con_sesion, "beto", "no-es-esta-1").status_code == 429
