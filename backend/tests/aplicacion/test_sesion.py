"""Caso de uso de inicio de sesión: qué credenciales se aceptan (spec 0001, ADR 0007)."""

import pytest

from sala_llena.aplicacion.sesion import autenticar
from sala_llena.datos.cuentas import Cuenta

pytestmark = pytest.mark.django_db


def test_credenciales_correctas_devuelven_la_cuenta(cuenta_a: Cuenta) -> None:
    assert autenticar("ana", "secreta-123") == cuenta_a


def test_contrasena_incorrecta_devuelve_none(cuenta_a: Cuenta) -> None:
    assert autenticar("ana", "otra-cosa-456") is None


def test_usuario_inexistente_devuelve_none(cuenta_a: Cuenta) -> None:
    assert autenticar("nadie", "secreta-123") is None


def test_cuenta_inactiva_devuelve_none(cuenta_a: Cuenta) -> None:
    cuenta_a.is_active = False
    cuenta_a.save()

    assert autenticar("ana", "secreta-123") is None


def test_no_distingue_mayusculas_ni_espacios_alrededor(cuenta_a: Cuenta) -> None:
    assert autenticar("  Ana ", "secreta-123") == cuenta_a
    assert autenticar("ANA", "secreta-123") == cuenta_a


def test_la_contrasena_si_distingue_mayusculas_y_conserva_espacios(cuenta_a: Cuenta) -> None:
    assert autenticar("ana", "SECRETA-123") is None
    assert autenticar("ana", " secreta-123") is None


def test_no_mezcla_cuentas_con_usuarios_parecidos(cuenta_a: Cuenta, cuenta_b: Cuenta) -> None:
    assert autenticar("beto", "secreta-123") == cuenta_b


def test_con_usuario_inexistente_igual_se_llama_a_authenticate(
    cuenta_a: Cuenta, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Conserva la mitigación de tiempos de `ModelBackend`: no devuelve antes de hashear."""
    llamadas: list[str] = []

    def espia(**credenciales: str) -> None:
        llamadas.append(credenciales["username"])

    monkeypatch.setattr("sala_llena.aplicacion.sesion.authenticate", espia)

    assert autenticar("  nadie ", "secreta-123") is None
    assert llamadas == ["nadie"]


def test_usuario_con_acento_descompuesto_coincide_con_el_guardado(db: None) -> None:
    jose = Cuenta.objects.create_user(username="josé", password="secreta-123", nombre="José")

    assert autenticar("josé", "secreta-123") == jose  # «e» + acento combinado


def test_con_cuentas_que_solo_difieren_en_mayusculas_gana_la_exacta(db: None) -> None:
    mayuscula = Cuenta.objects.create_user(username="Ana", password="una-clave-1", nombre="A")
    minuscula = Cuenta.objects.create_user(username="ana", password="otra-clave-2", nombre="a")

    assert autenticar("ana", "otra-clave-2") == minuscula
    assert autenticar("Ana", "una-clave-1") == mayuscula
