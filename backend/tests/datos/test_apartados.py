"""Restricciones de `Apartado`, `Asignacion` y `RegistroHistorial`, y el estado efectivo (RN-14,
RN-19, RN-20, RN-26, RN-31): la base rechaza lo inválido aunque se salte el dominio."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.db import IntegrityError, transaction

from sala_llena.datos.apartados import Apartado, Asignacion
from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento
from sala_llena.datos.historial import RegistroHistorial
from sala_llena.datos.lugares import Lugar

pytestmark = pytest.mark.django_db

AHORA = datetime(2027, 3, 1, 12, 0, tzinfo=UTC)


def evento_de(cuenta: Cuenta) -> Evento:
    return Evento.objects.create(
        cuenta=cuenta,
        nombre="Función",
        slug_publico=f"funcion-{Evento.objects.count()}",
        precio_base=Decimal("150.00"),
    )


def lugar_de(evento: Evento) -> Lugar:
    numero = str(Lugar.objects.filter(evento=evento).count() + 1)
    return Lugar.objects.create(evento=evento, etiqueta=numero, etiqueta_normalizada=numero)


def apartado(evento: Evento, **cambios: Any) -> Apartado:
    """Una venta de efectivo, salvo lo que digan los `cambios`."""
    datos: dict[str, Any] = {
        "evento": evento,
        "tipo": "efectivo",
        "estado": "pagado",
        "referencia": f"{Apartado.objects.count():06d}",
        "nombre": "Luz",
        "nombre_normalizado": "luz",
    }
    return Apartado.objects.create(**{**datos, **cambios})


EN_LINEA: dict[str, Any] = {
    "tipo": "transferencia",
    "estado": "pendiente",
    "token_privado": "token-de-prueba",
    "telefono": "5512345678",
    "vence_en": AHORA,
}


@pytest.mark.parametrize(
    "cambios",
    [
        {},
        {"tipo": "cortesia"},
        {"estado": "cancelado", "cancelado_por": "organizadora"},
        {"telefono": "5512345678"},
        EN_LINEA,
        {**EN_LINEA, "estado": "avisado"},
        {**EN_LINEA, "estado": "vencido", "vence_en": None},
        {**EN_LINEA, "estado": "pagado"},
        {**EN_LINEA, "estado": "cancelado", "cancelado_por": "comprador"},
    ],
)
def test_la_base_acepta_los_apartados_validos(  # RN-26
    cuenta_a: Cuenta, cambios: dict[str, Any]
) -> None:
    apartado(evento_de(cuenta_a), **cambios)


@pytest.mark.parametrize(
    ("cambios", "restriccion"),
    [
        ({"tipo": "otro"}, "apartado_tipo_conocido"),
        ({**EN_LINEA, "estado": "otro"}, "apartado_estado_conocido"),
        ({"estado": "cancelado", "cancelado_por": "otro"}, "apartado_cancelado_por_conocido"),
        ({"nombre": ""}, "apartado_nombre_no_vacio"),
        ({"telefono": "55 1234567"}, "apartado_telefono_valido"),
        ({"telefono": "551234567"}, "apartado_telefono_valido"),
        ({"token_privado": "abc"}, "apartado_token_solo_en_transferencia"),
        ({**EN_LINEA, "token_privado": None}, "apartado_token_solo_en_transferencia"),
        ({**EN_LINEA, "telefono": None}, "apartado_telefono_obligatorio_en_transferencia"),
        ({**EN_LINEA, "vence_en": None}, "apartado_vence_en_si_sin_pagar"),
        ({**EN_LINEA, "estado": "avisado", "vence_en": None}, "apartado_vence_en_si_sin_pagar"),
        ({"estado": "pendiente", "vence_en": AHORA}, "apartado_venta_pagada_o_cancelada"),
        ({"estado": "vencido"}, "apartado_venta_pagada_o_cancelada"),
        ({"estado": "cancelado"}, "apartado_cancelado_por_solo_en_cancelado"),
        ({"cancelado_por": "organizadora"}, "apartado_cancelado_por_solo_en_cancelado"),
    ],
)
def test_la_base_rechaza_un_apartado_invalido(  # RN-19, RN-26
    cuenta_a: Cuenta, cambios: dict[str, Any], restriccion: str
) -> None:
    with pytest.raises(IntegrityError, match=restriccion), transaction.atomic():
        apartado(evento_de(cuenta_a), **cambios)


def test_la_referencia_es_unica_en_toda_la_base(
    cuenta_a: Cuenta, cuenta_b: Cuenta
) -> None:  # RN-19
    apartado(evento_de(cuenta_a), referencia="K7Q4RT")

    with pytest.raises(IntegrityError, match="apartado_referencia_unica"), transaction.atomic():
        apartado(evento_de(cuenta_b), referencia="K7Q4RT")


def test_el_token_privado_es_unico(cuenta_a: Cuenta) -> None:  # RN-19
    evento = evento_de(cuenta_a)
    apartado(evento, **EN_LINEA)

    with pytest.raises(IntegrityError, match="apartado_token_unico"), transaction.atomic():
        apartado(evento, **EN_LINEA)


def test_la_clave_no_se_repite_en_el_mismo_evento(cuenta_a: Cuenta) -> None:  # RN-26
    evento, otro = evento_de(cuenta_a), evento_de(cuenta_a)
    clave = uuid.uuid4()
    apartado(evento, clave_intento=clave)
    apartado(otro, clave_intento=clave)
    apartado(evento, clave_intento=None)
    apartado(evento, clave_intento=None)

    with pytest.raises(IntegrityError, match="apartado_clave_unica"), transaction.atomic():
        apartado(evento, clave_intento=clave)


def test_un_lugar_no_tiene_dos_asignaciones_activas(cuenta_a: Cuenta) -> None:  # RN-14
    evento = evento_de(cuenta_a)
    lugar = lugar_de(evento)
    precio = Decimal("0.00")
    Asignacion.objects.create(apartado=apartado(evento), lugar=lugar, precio=precio, activa=False)
    Asignacion.objects.create(apartado=apartado(evento), lugar=lugar, precio=precio)

    with pytest.raises(IntegrityError, match="asignacion_lugar_activo_unico"), transaction.atomic():
        Asignacion.objects.create(apartado=apartado(evento), lugar=lugar, precio=precio)


def test_una_asignacion_no_tiene_precio_negativo(cuenta_a: Cuenta) -> None:  # RN-12
    evento = evento_de(cuenta_a)

    with pytest.raises(IntegrityError, match="asignacion_precio"), transaction.atomic():
        Asignacion.objects.create(
            apartado=apartado(evento), lugar=lugar_de(evento), precio=Decimal("-0.01")
        )


@pytest.mark.parametrize(
    ("cambios", "ocupa"),
    [
        ({}, True),  # venta pagada
        ({"estado": "cancelado", "cancelado_por": "organizadora"}, True),  # manda `activa`
        ({**EN_LINEA, "vence_en": AHORA + timedelta(microseconds=1)}, True),
        ({**EN_LINEA, "vence_en": AHORA}, False),  # vence en este instante
        ({**EN_LINEA, "estado": "avisado", "vence_en": AHORA - timedelta(hours=1)}, False),
        ({**EN_LINEA, "estado": "pagado", "vence_en": AHORA - timedelta(hours=1)}, True),
    ],
)
def test_un_apartado_vencido_no_ocupa_aunque_nadie_lo_haya_materializado(  # RN-20
    cuenta_a: Cuenta, cambios: dict[str, Any], ocupa: bool
) -> None:
    evento = evento_de(cuenta_a)
    Asignacion.objects.create(
        apartado=apartado(evento, **cambios), lugar=lugar_de(evento), precio=Decimal("150.00")
    )

    assert Asignacion.objects.ocupando(AHORA).exists() is ocupa


def test_una_asignacion_inactiva_no_ocupa(cuenta_a: Cuenta) -> None:  # RN-20
    evento = evento_de(cuenta_a)
    Asignacion.objects.create(
        apartado=apartado(evento), lugar=lugar_de(evento), precio=Decimal("0.00"), activa=False
    )

    assert not Asignacion.objects.ocupando(AHORA).exists()


@pytest.mark.parametrize(
    "cambios", [{"entidad": "otra"}, {"actor": "otro"}], ids=["entidad", "actor"]
)
def test_la_base_rechaza_un_registro_de_historial_invalido(  # RN-31
    cuenta_a: Cuenta, cambios: dict[str, Any]
) -> None:
    datos: dict[str, Any] = {
        "cuenta": cuenta_a,
        "evento": evento_de(cuenta_a),
        "entidad": "apartado",
        "entidad_id": 1,
        "accion": "creado",
        "actor": "organizadora",
    }

    with pytest.raises(IntegrityError, match="historial_"), transaction.atomic():
        RegistroHistorial.objects.create(**{**datos, **cambios})


def test_de_cuenta_solo_devuelve_lo_de_la_cuenta(  # RN-1
    cuenta_a: Cuenta, cuenta_b: Cuenta
) -> None:
    propios = []
    for cuenta in (cuenta_a, cuenta_b):
        evento = evento_de(cuenta)
        venta = apartado(evento)
        asignacion = Asignacion.objects.create(
            apartado=venta, lugar=lugar_de(evento), precio=Decimal("0.00")
        )
        registro = RegistroHistorial.objects.create(
            cuenta=cuenta,
            evento=evento,
            entidad="apartado",
            entidad_id=venta.pk,
            accion="creado",
            actor="organizadora",
        )
        propios.append((venta, asignacion, registro))

    venta, asignacion, registro = propios[0]
    assert list(Apartado.objects.de_cuenta(cuenta_a)) == [venta]
    assert list(Asignacion.objects.de_cuenta(cuenta_a)) == [asignacion]
    assert list(RegistroHistorial.objects.de_cuenta(cuenta_a)) == [registro]
