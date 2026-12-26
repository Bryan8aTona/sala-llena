"""Restricciones de `Gasto`: la base rechaza lo inválido aunque se salte el dominio (RN-7)."""

import uuid
from decimal import Decimal
from typing import Any

import pytest
from django.db import IntegrityError, transaction

from sala_llena.aplicacion.eventos import crear_evento
from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento
from sala_llena.datos.gastos import Gasto

pytestmark = pytest.mark.django_db


def evento_de(cuenta: Cuenta) -> Evento:
    return crear_evento(cuenta, nombre="Función", precio_base=Decimal("150.00"))


def crear(evento: Evento, **cambios: Any) -> Gasto:
    datos: dict[str, Any] = {"evento": evento, "concepto": "Renta", "monto": Decimal("5000.00")}
    return Gasto.objects.create(**{**datos, **cambios})


def test_un_gasto_nace_vigente_y_es_de_su_cuenta(cuenta_a: Cuenta, cuenta_b: Cuenta) -> None:
    gasto = crear(evento_de(cuenta_a))  # RN-1, RN-7

    assert not gasto.anulado
    assert Gasto.objects.de_cuenta(cuenta_a).vigentes().get() == gasto
    assert not Gasto.objects.de_cuenta(cuenta_b).exists()


@pytest.mark.parametrize(
    "cambios", [{"concepto": ""}, {"monto": Decimal("0")}, {"monto": Decimal("-0.01")}]
)
def test_la_base_rechaza_lo_invalido(cuenta_a: Cuenta, cambios: dict[str, Any]) -> None:  # RN-7
    evento = evento_de(cuenta_a)

    with pytest.raises(IntegrityError), transaction.atomic():
        crear(evento, **cambios)


def test_la_clave_es_unica_por_evento(cuenta_a: Cuenta) -> None:  # RN-7
    evento, otro = evento_de(cuenta_a), evento_de(cuenta_a)
    clave = uuid.uuid4()
    crear(evento, clave_intento=clave)
    crear(otro, clave_intento=clave)

    with pytest.raises(IntegrityError), transaction.atomic():
        crear(evento, clave_intento=clave)


def test_puede_haber_varios_sin_clave(cuenta_a: Cuenta) -> None:  # RN-6
    evento = evento_de(cuenta_a)
    crear(evento)
    crear(evento)

    assert Gasto.objects.count() == 2
