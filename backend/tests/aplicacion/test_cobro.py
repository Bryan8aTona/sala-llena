"""Casos de uso de los datos de cobro: ver y guardar (RN-1, RN-3)."""

from typing import Any

import pytest

from sala_llena.aplicacion.cobro import SinDatosCobro, guardar_datos_cobro, obtener_datos_cobro
from sala_llena.datos.cobro import DatosCobro
from sala_llena.datos.cuentas import Cuenta
from sala_llena.dominio.cobro import DatosCobroInvalidos

pytestmark = pytest.mark.django_db

CLABE = "032180000118359719"


def guardar(cuenta: Cuenta, **cambios: Any) -> DatosCobro:
    datos: dict[str, Any] = {
        "banco": "BBVA",
        "titular": "Ana López",
        "cuenta_o_clabe": CLABE,
        "instrucciones": "Pon tu referencia en el concepto.",
    }
    return guardar_datos_cobro(cuenta, **{**datos, **cambios})


def test_sin_datos_obtener_lanza_sin_datos_cobro(cuenta_a: Cuenta) -> None:  # RN-3
    with pytest.raises(SinDatosCobro):
        obtener_datos_cobro(cuenta_a)


def test_guardar_crea_los_datos(cuenta_a: Cuenta) -> None:  # RN-3
    datos = guardar(cuenta_a)

    assert obtener_datos_cobro(cuenta_a) == datos
    assert (datos.banco, datos.titular, datos.cuenta_o_clabe) == ("BBVA", "Ana López", CLABE)
    assert datos.instrucciones == "Pon tu referencia en el concepto."


def test_guardar_otra_vez_reemplaza_la_misma_fila(cuenta_a: Cuenta) -> None:  # RN-3
    primera = guardar(cuenta_a)

    segunda = guardar(cuenta_a, banco="Banorte", titular="Ana L.")

    assert segunda.pk == primera.pk
    assert DatosCobro.objects.count() == 1
    guardados = obtener_datos_cobro(cuenta_a)
    assert (guardados.banco, guardados.titular) == ("Banorte", "Ana L.")


def test_unas_instrucciones_vacias_borran_las_anteriores(cuenta_a: Cuenta) -> None:  # RN-3
    guardar(cuenta_a)

    guardar(cuenta_a, instrucciones="")

    assert obtener_datos_cobro(cuenta_a).instrucciones == ""


def test_mandar_los_mismos_datos_deja_la_misma_fila(cuenta_a: Cuenta) -> None:  # RN-3
    primera = guardar(cuenta_a)

    segunda = guardar(cuenta_a)

    assert segunda.pk == primera.pk
    assert DatosCobro.objects.count() == 1


def test_el_numero_se_guarda_normalizado(cuenta_a: Cuenta) -> None:  # RN-3
    guardar(cuenta_a, cuenta_o_clabe="0321 8000 0118 3597 19")

    assert DatosCobro.objects.get().cuenta_o_clabe == CLABE


@pytest.mark.parametrize(
    "numero", ["032180000118359718", "4111111111111112", "123456789012", "abc", ""]
)
def test_un_numero_invalido_lanza_y_no_cambia_nada(cuenta_a: Cuenta, numero: str) -> None:  # RN-3
    antes = guardar(cuenta_a)

    with pytest.raises(DatosCobroInvalidos) as error:
        guardar(cuenta_a, banco="Otro", cuenta_o_clabe=numero)

    assert list(error.value.errores) == ["cuenta_o_clabe"]
    despues = DatosCobro.objects.get()
    assert (despues.banco, despues.cuenta_o_clabe) == (antes.banco, CLABE)


def test_un_numero_invalido_no_crea_nada(cuenta_a: Cuenta) -> None:  # RN-3
    with pytest.raises(DatosCobroInvalidos):
        guardar(cuenta_a, cuenta_o_clabe="123")

    assert not DatosCobro.objects.exists()


def test_los_datos_de_a_no_se_leen_con_la_cuenta_b(
    cuenta_a: Cuenta, cuenta_b: Cuenta
) -> None:  # RN-1
    guardar(cuenta_a)

    with pytest.raises(SinDatosCobro):
        obtener_datos_cobro(cuenta_b)


def test_guardar_con_b_crea_los_de_b_y_no_toca_los_de_a(
    cuenta_a: Cuenta, cuenta_b: Cuenta
) -> None:  # RN-1
    de_a = guardar(cuenta_a)

    de_b = guardar(cuenta_b, banco="Banorte", titular="Beto Ruiz", cuenta_o_clabe="1234567890")

    assert de_b.pk != de_a.pk
    assert DatosCobro.objects.count() == 2
    de_a.refresh_from_db()
    assert (de_a.banco, de_a.titular, de_a.cuenta_o_clabe) == ("BBVA", "Ana López", CLABE)
    assert obtener_datos_cobro(cuenta_b).titular == "Beto Ruiz"
