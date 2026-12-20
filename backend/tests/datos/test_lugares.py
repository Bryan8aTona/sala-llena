"""Restricciones de `Lugar` y de la configuración de lugares en `Evento` (RN-9, RN-12): la base
rechaza lo inválido aunque se salte el dominio."""

from decimal import Decimal
from typing import Any

import pytest
from django.db import IntegrityError, transaction

from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento
from sala_llena.datos.lugares import Lugar

pytestmark = pytest.mark.django_db


def evento_de(cuenta: Cuenta, **cambios: Any) -> Evento:
    datos: dict[str, Any] = {
        "cuenta": cuenta,
        "nombre": "Función",
        "slug_publico": f"funcion-{Evento.objects.count()}",
        "precio_base": Decimal("150.00"),
    }
    return Evento.objects.create(**{**datos, **cambios})


def lugar(evento: Evento, **cambios: Any) -> Lugar:
    datos: dict[str, Any] = {
        "evento": evento,
        "etiqueta": "A1",
        "etiqueta_normalizada": "a1",
        "fila": 0,
        "columna": 0,
    }
    return Lugar.objects.create(**{**datos, **cambios})


def rechazado(evento: Evento, **cambios: Any) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        lugar(evento, **cambios)


@pytest.mark.parametrize(
    "cambios",
    [
        {"precio": Decimal("-0.01")},
        {"columna": None},
        {"fila": None},
        {"etiqueta_normalizada": ""},
    ],
)
def test_la_base_rechaza_un_lugar_invalido(  # RN-9, RN-12
    cuenta_a: Cuenta, cambios: dict[str, Any]
) -> None:
    rechazado(evento_de(cuenta_a), **cambios)


@pytest.mark.parametrize("precio", [None, Decimal("0.00")])
def test_precio_nulo_o_cero_se_guarda(cuenta_a: Cuenta, precio: Decimal | None) -> None:  # RN-12
    lugar(evento_de(cuenta_a), precio=precio)


def test_una_etiqueta_no_se_repite_entre_activos(cuenta_a: Cuenta) -> None:  # RN-9
    evento = evento_de(cuenta_a)
    lugar(evento)

    rechazado(evento, etiqueta="a1", columna=1)


def test_una_celda_no_se_repite_entre_activos(cuenta_a: Cuenta) -> None:  # RN-9
    evento = evento_de(cuenta_a)
    lugar(evento)

    rechazado(evento, etiqueta="A2", etiqueta_normalizada="a2")


def test_un_inactivo_no_ocupa_etiqueta_ni_celda(cuenta_a: Cuenta) -> None:  # RN-9, RN-11
    evento = evento_de(cuenta_a)
    lugar(evento, activo=False)

    lugar(evento)
    lugar(evento_de(cuenta_a))  # otro evento: misma etiqueta y celda

    assert Lugar.objects.activos().count() == 2


def test_los_lugares_de_entrada_general_no_chocan_por_la_celda(cuenta_a: Cuenta) -> None:  # RN-10
    evento = evento_de(cuenta_a)

    for numero in ("1", "2"):
        lugar(evento, etiqueta=numero, etiqueta_normalizada=numero, fila=None, columna=None)


def test_una_etiqueta_que_crece_al_normalizarse_cabe(cuenta_a: Cuenta) -> None:  # RN-9
    lugar(evento_de(cuenta_a), etiqueta="ß" * 20, etiqueta_normalizada="ss" * 20)


@pytest.mark.parametrize(
    "cambios",
    [
        {"modalidad": "numerada"},
        {"modalidad": "numerada", "filas": 3},
        {"modalidad": "general", "columnas": 3},
        {"filas": 3, "columnas": 3},
        {"modalidad": "numerada", "filas": 51, "columnas": 3},
        {"modalidad": "numerada", "filas": 3, "columnas": 0},
        {"modalidad": "otra"},
    ],
)
def test_la_base_rechaza_una_configuracion_de_evento_invalida(  # RN-8, RN-9
    cuenta_a: Cuenta, cambios: dict[str, Any]
) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        evento_de(cuenta_a, **cambios)


@pytest.mark.parametrize(
    "cambios",
    [{}, {"modalidad": "general"}, {"modalidad": "numerada", "filas": 50, "columnas": 1}],
)
def test_la_base_acepta_las_configuraciones_validas(  # RN-8, RN-9
    cuenta_a: Cuenta, cambios: dict[str, Any]
) -> None:
    evento_de(cuenta_a, **cambios)


def test_de_cuenta_solo_devuelve_los_lugares_de_la_cuenta(  # RN-1
    cuenta_a: Cuenta, cuenta_b: Cuenta
) -> None:
    propio = lugar(evento_de(cuenta_a))
    lugar(evento_de(cuenta_b))

    assert list(Lugar.objects.de_cuenta(cuenta_a)) == [propio]
