"""RN-2: las cuentas organizadoras se crean solo con el comando `crear_cuenta`."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command

from sala_llena.datos.cuentas import Cuenta


def test_el_modelo_de_usuario_es_cuenta() -> None:
    assert get_user_model() is Cuenta


@pytest.mark.django_db
def test_crea_la_cuenta_con_usuario_contrasena_y_nombre() -> None:  # RN-2
    call_command("crear_cuenta", "ana", "--nombre", "Ana Pérez", "--contrasena", "secreta-123")

    cuenta = Cuenta.objects.get(username="ana")
    assert cuenta.nombre == "Ana Pérez"
    assert cuenta.check_password("secreta-123")
    assert not cuenta.is_staff
    assert not cuenta.is_superuser


@pytest.mark.django_db
def test_usuario_repetido_falla_sin_modificar_la_cuenta() -> None:  # RN-2
    call_command("crear_cuenta", "ana", "--nombre", "Ana", "--contrasena", "original-123")

    with pytest.raises(CommandError, match="ana"):
        call_command("crear_cuenta", "ana", "--nombre", "Otra", "--contrasena", "nueva-456")

    cuenta = Cuenta.objects.get(username="ana")
    assert cuenta.nombre == "Ana"
    assert cuenta.check_password("original-123")
    assert Cuenta.objects.count() == 1


@pytest.mark.django_db
def test_usuario_repetido_ignora_mayusculas() -> None:  # RN-2
    call_command("crear_cuenta", "ana", "--nombre", "Ana", "--contrasena", "original-123")

    with pytest.raises(CommandError):
        call_command("crear_cuenta", "ANA", "--nombre", "Otra", "--contrasena", "nueva-456")

    assert Cuenta.objects.count() == 1


@pytest.mark.django_db
def test_nombre_de_mas_de_120_caracteres_falla() -> None:
    with pytest.raises(CommandError, match="120"):
        call_command("crear_cuenta", "ana", "--nombre", "x" * 121, "--contrasena", "secreta-123")

    assert not Cuenta.objects.exists()


@pytest.mark.django_db
def test_pide_la_contrasena_si_no_se_da(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("getpass.getpass", lambda prompt="": "desde-el-prompt-1")

    call_command("crear_cuenta", "ana", "--nombre", "Ana")

    assert Cuenta.objects.get(username="ana").check_password("desde-el-prompt-1")


@pytest.mark.django_db
@pytest.mark.parametrize("usuario", ["", "   ", "con espacio", "x" * 151])
def test_usuario_invalido_falla(usuario: str) -> None:
    with pytest.raises(CommandError):
        call_command("crear_cuenta", usuario, "--nombre", "Ana", "--contrasena", "secreta-123")

    assert not Cuenta.objects.exists()


@pytest.mark.django_db
def test_contrasena_de_mas_de_128_caracteres_falla() -> None:  # RN-2
    with pytest.raises(CommandError, match="128"):
        call_command("crear_cuenta", "ana", "--nombre", "Ana", "--contrasena", "a1-" * 50)

    assert not Cuenta.objects.exists()


@pytest.mark.django_db
def test_contrasena_debil_falla() -> None:
    with pytest.raises(CommandError):
        call_command("crear_cuenta", "ana", "--nombre", "Ana", "--contrasena", "1")

    assert not Cuenta.objects.exists()
