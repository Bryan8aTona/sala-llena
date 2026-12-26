"""RN-7 y RNF-8: qué es un gasto válido y cuánto suman."""

from decimal import Decimal

import pytest

from sala_llena.dominio.gastos import GastoInvalido, total_de_gastos, validar_gasto

CONCEPTO = "Escribe el concepto del gasto."
CONCEPTO_LARGO = "El concepto puede tener hasta 120 caracteres."
MONTO = "Escribe un monto válido, por ejemplo 1500.00."
CERO = "El monto debe ser mayor que cero."
DECIMALES = "Usa como máximo dos decimales."
ALTO = "El monto es demasiado alto."


def errores(concepto: str, monto: str) -> dict[str, list[str]]:
    with pytest.raises(GastoInvalido) as excinfo:
        validar_gasto(concepto, Decimal(monto))
    return excinfo.value.errores


@pytest.mark.parametrize("monto", ["0.01", "1500", "99999999.99"])
def test_un_monto_mayor_que_cero_se_acepta(monto: str) -> None:  # RN-7
    assert validar_gasto("Renta", Decimal(monto)) == "Renta"


def test_el_concepto_sale_sin_espacios_alrededor() -> None:  # RN-7
    assert validar_gasto("  Renta \n", Decimal("1")) == "Renta"
    assert validar_gasto(f"  {'x' * 120}  ", Decimal("1")) == "x" * 120


@pytest.mark.parametrize(
    ("monto", "mensaje"),
    [
        ("0", CERO),
        ("-0", CERO),
        ("-1", CERO),
        ("0.001", DECIMALES),
        ("1500.555", DECIMALES),
        ("100000000", ALTO),
        ("NaN", MONTO),
        ("Infinity", MONTO),
    ],
)
def test_un_monto_invalido_se_rechaza(monto: str, mensaje: str) -> None:  # RN-7, RNF-8
    assert errores("Renta", monto) == {"monto": [mensaje]}


@pytest.mark.parametrize(
    ("concepto", "mensaje"), [("", CONCEPTO), ("   ", CONCEPTO), ("x" * 121, CONCEPTO_LARGO)]
)
def test_un_concepto_invalido_se_rechaza(concepto: str, mensaje: str) -> None:  # RN-7
    assert errores(concepto, "1") == {"concepto": [mensaje]}


def test_los_dos_errores_salen_juntos() -> None:  # RN-7
    assert errores(" ", "0") == {"concepto": [CONCEPTO], "monto": [CERO]}


def test_el_total_es_exacto() -> None:  # RN-7, RNF-8
    assert str(total_de_gastos([Decimal("0.10"), Decimal("0.20")])) == "0.30"
    assert str(total_de_gastos([])) == "0.00"
