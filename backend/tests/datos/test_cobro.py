"""Restricciones de `DatosCobro`: la base rechaza lo inválido aunque se salte el dominio (RN-3)."""

from typing import Any

import pytest
from django.db import DataError, IntegrityError, transaction

from sala_llena.datos.cobro import DatosCobro
from sala_llena.datos.cuentas import Cuenta

pytestmark = pytest.mark.django_db

CLABE = "032180000118359719"


def crear(cuenta: Cuenta, **cambios: Any) -> DatosCobro:
    datos: dict[str, Any] = {
        "cuenta": cuenta,
        "banco": "BBVA",
        "titular": "Ana López",
        "cuenta_o_clabe": CLABE,
    }
    return DatosCobro.objects.create(**{**datos, **cambios})


def test_los_datos_con_los_defectos_se_guardan(cuenta_a: Cuenta) -> None:  # RN-3
    datos = crear(cuenta_a)

    datos.refresh_from_db()
    assert (datos.banco, datos.titular, datos.cuenta_o_clabe) == ("BBVA", "Ana López", CLABE)
    assert datos.instrucciones == ""
    assert DatosCobro.objects.de_cuenta(cuenta_a).get() == datos


@pytest.mark.parametrize("numero", ["1" * 10, "1" * 11, "1" * 16, "1" * 18])
def test_los_largos_validos_se_guardan(cuenta_a: Cuenta, numero: str) -> None:  # RN-3
    crear(cuenta_a, cuenta_o_clabe=numero)


@pytest.mark.parametrize(
    "cambios",
    [
        {"banco": ""},
        {"titular": ""},
        {"cuenta_o_clabe": "1234abcd56"},
        {"cuenta_o_clabe": "1" * 9},
        {"cuenta_o_clabe": "1" * 12},
        {"cuenta_o_clabe": "1" * 17},
        {"cuenta_o_clabe": "٠" * 10},
        {"cuenta_o_clabe": ""},
        {"cuenta_o_clabe": "1234 5678 90"},
        {"cuenta_o_clabe": "1234567890\n"},
    ],
)
def test_la_base_rechaza_lo_invalido(cuenta_a: Cuenta, cambios: dict[str, Any]) -> None:  # RN-3
    with pytest.raises(IntegrityError), transaction.atomic():
        crear(cuenta_a, **cambios)


def test_la_base_rechaza_mas_de_18_digitos(cuenta_a: Cuenta) -> None:  # RN-3
    # El largo de la columna lo corta antes que el CHECK.
    with pytest.raises(DataError), transaction.atomic():
        crear(cuenta_a, cuenta_o_clabe="1" * 19)


def test_la_base_rechaza_una_segunda_fila_para_la_misma_cuenta(cuenta_a: Cuenta) -> None:  # RN-3
    crear(cuenta_a)

    with pytest.raises(IntegrityError), transaction.atomic():
        crear(cuenta_a)


def test_cada_cuenta_puede_tener_sus_datos(cuenta_a: Cuenta, cuenta_b: Cuenta) -> None:  # RN-3
    crear(cuenta_a)
    crear(cuenta_b)

    assert DatosCobro.objects.count() == 2
