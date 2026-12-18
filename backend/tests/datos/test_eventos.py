"""Restricciones CHECK de `Evento`: la base rechaza lo inválido aunque se salte el dominio."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.db import IntegrityError, transaction

from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento

pytestmark = pytest.mark.django_db

INICIO = datetime(2027, 3, 15, 2, 0, tzinfo=UTC)


def crear(cuenta: Cuenta, **cambios: Any) -> Evento:
    datos: dict[str, Any] = {
        "cuenta": cuenta,
        "nombre": "Función",
        "slug_publico": f"funcion-{Evento.objects.count()}",
        "precio_base": Decimal("150.00"),
    }
    return Evento.objects.create(**{**datos, **cambios})


def test_un_evento_con_los_defectos_se_guarda(
    cuenta_a: Cuenta,
) -> None:  # RN-4, RN-15, RN-20, RN-21
    evento = crear(cuenta_a)

    evento.refresh_from_db()
    assert evento.estado == "borrador"
    assert (evento.max_por_apartado, evento.vigencia_horas, evento.prorroga_horas) == (6, 24, 48)
    assert evento.descripcion == ""
    assert evento.pregunta_nota == ""
    assert evento.inicio is None
    assert evento.cierre_apartados is None


def test_los_limites_validos_se_guardan(
    cuenta_a: Cuenta,
) -> None:  # RN-5, RN-12, RN-15, RN-20, RN-21
    crear(
        cuenta_a,
        slug_publico="limites",
        precio_base=Decimal("0.00"),
        max_por_apartado=100,
        vigencia_horas=720,
        prorroga_horas=1,
        inicio=INICIO,
        cierre_apartados=INICIO,
    )


@pytest.mark.parametrize(
    "cambios",
    [
        {"precio_base": Decimal("-0.01")},  # RN-12
        {"max_por_apartado": 0},  # RN-15
        {"max_por_apartado": 101},  # RN-15
        {"vigencia_horas": 0},  # RN-20
        {"vigencia_horas": 721},  # RN-20
        {"prorroga_horas": 0},  # RN-21
        {"prorroga_horas": 721},  # RN-21
        {"inicio": INICIO, "cierre_apartados": INICIO + timedelta(seconds=1)},  # RN-5
        {"inicio": None, "cierre_apartados": INICIO},  # RN-5
        {"estado": "cancelado"},  # RN-4
    ],
    ids=[
        "precio-negativo",
        "maximo-0",
        "maximo-101",
        "vigencia-0",
        "vigencia-721",
        "prorroga-0",
        "prorroga-721",
        "cierre-despues-del-inicio",
        "cierre-sin-inicio",
        "estado-desconocido",
    ],
)
def test_la_base_rechaza_lo_invalido(cuenta_a: Cuenta, cambios: dict[str, Any]) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        crear(cuenta_a, **cambios)


def test_el_slug_publico_es_unico(cuenta_a: Cuenta, cuenta_b: Cuenta) -> None:
    crear(cuenta_a, slug_publico="repetido")

    with pytest.raises(IntegrityError), transaction.atomic():
        crear(cuenta_b, slug_publico="repetido")
