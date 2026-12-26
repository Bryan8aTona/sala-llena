"""Vencimiento perezoso: materializar lo vencido antes de escribir (RN-20, RN-31, ADR 0003).

Todavía no hay forma de apartar en línea: los apartados se crean directo en la base.
"""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from sala_llena.aplicacion import lugares as casos_de_lugares
from sala_llena.aplicacion import ventas as casos_de_ventas
from sala_llena.aplicacion.eventos import crear_evento, evento_bloqueado
from sala_llena.aplicacion.lugares import (
    PedidoGeneral,
    configurar_lugares,
    obtener_lugares,
)
from sala_llena.aplicacion.vencimientos import vencer_pendientes
from sala_llena.aplicacion.ventas import PedidoVenta, anular_venta, registrar_venta
from sala_llena.datos.apartados import Apartado, Asignacion
from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento
from sala_llena.datos.historial import RegistroHistorial
from sala_llena.datos.lugares import Lugar
from sala_llena.dominio.apartados import Tipo
from sala_llena.dominio.ventas import VentaEnConflicto

pytestmark = pytest.mark.django_db

AHORA = datetime(2027, 3, 1, 12, 0, tzinfo=UTC)
UNA_HORA = timedelta(hours=1)


def evento_de(cuenta: Cuenta, cupo: int = 3) -> Evento:
    evento = crear_evento(cuenta, nombre="Función", precio_base=Decimal("150.00"))
    configurar_lugares(cuenta, evento.pk, PedidoGeneral(cupo), AHORA)
    evento.refresh_from_db()
    return evento


def lugar(evento: Evento, etiqueta: str) -> Lugar:
    return Lugar.objects.filter(evento=evento).activos().get(etiqueta=etiqueta)


def en_linea(
    evento: Evento,
    etiqueta: str,
    vence_en: datetime,
    *,
    estado: str = "pendiente",
) -> Apartado:
    apartado = Apartado.objects.create(
        evento=evento,
        tipo="transferencia",
        estado=estado,
        referencia=uuid.uuid4().hex[:6],
        token_privado=uuid.uuid4().hex,
        telefono="5512345678",
        nombre="Luz",
        nombre_normalizado="luz",
        vence_en=vence_en,
    )
    Asignacion.objects.create(
        apartado=apartado, lugar=lugar(evento, etiqueta), precio=Decimal("150.00")
    )
    return apartado


def estado_de(apartado: Apartado) -> tuple[str, list[bool]]:
    apartado.refresh_from_db()
    return apartado.estado, list(apartado.asignaciones.values_list("activa", flat=True))


def vencer(evento: Evento, ahora: datetime = AHORA) -> None:
    with transaction.atomic():
        vencer_pendientes(evento, ahora)


def pedido(cantidad: int) -> PedidoVenta:
    return PedidoVenta(uuid.uuid4(), Tipo.EFECTIVO, "Ana", cantidad=cantidad)


def test_vence_los_que_tocan_con_la_hora_en_que_vencieron(cuenta_a: Cuenta) -> None:  # RN-20, RN-31
    evento = evento_de(cuenta_a)
    pendiente = en_linea(evento, "1", AHORA - UNA_HORA)
    avisado = en_linea(evento, "2", AHORA, estado="avisado")  # justo en el instante
    vigente = en_linea(evento, "3", AHORA + timedelta(microseconds=1))

    vencer(evento)

    assert estado_de(pendiente) == ("vencido", [False])
    assert estado_de(avisado) == ("vencido", [False])
    assert estado_de(vigente) == ("pendiente", [True])
    registros = RegistroHistorial.objects.order_by("entidad_id")
    assert [
        (r.entidad, r.entidad_id, r.accion, r.actor, r.ocurrido_en, r.datos, r.cuenta_id)
        for r in registros
    ] == [
        (
            "apartado",
            pendiente.pk,
            "vencido",
            "sistema",
            AHORA - UNA_HORA,
            {"estado_anterior": "pendiente"},
            cuenta_a.pk,
        ),
        (
            "apartado",
            avisado.pk,
            "vencido",
            "sistema",
            AHORA,
            {"estado_anterior": "avisado"},
            cuenta_a.pk,
        ),
    ]


def test_no_toca_los_pagados_ni_los_de_otro_evento_y_no_repite(cuenta_a: Cuenta) -> None:  # RN-20
    evento, otro = evento_de(cuenta_a), evento_de(cuenta_a)
    pagado = en_linea(evento, "1", AHORA - UNA_HORA, estado="pagado")
    ajeno = en_linea(otro, "1", AHORA - UNA_HORA)
    en_linea(evento, "2", AHORA - UNA_HORA)

    vencer(evento)
    vencer(evento)

    assert estado_de(pagado) == ("pagado", [True])
    assert estado_de(ajeno) == ("pendiente", [True])
    assert RegistroHistorial.objects.count() == 1


def test_hace_las_mismas_consultas_con_uno_o_con_muchos(cuenta_a: Cuenta) -> None:  # RNF-7
    consultas = []
    for cuantos in (1, 20):
        evento = evento_de(cuenta_a, cupo=cuantos)
        for numero in range(1, cuantos + 1):
            en_linea(evento, str(numero), AHORA - UNA_HORA)
        with CaptureQueriesContext(connection) as contexto:
            vencer(evento)
        consultas.append(len(contexto))

    assert consultas[0] == consultas[1]


def test_un_lugar_vencido_sin_materializar_se_ve_libre_y_se_vende(
    cuenta_a: Cuenta,
) -> None:  # RN-20
    evento = evento_de(cuenta_a, cupo=1)
    vencido = en_linea(evento, "1", AHORA)
    assert obtener_lugares(cuenta_a, evento.pk, AHORA).ocupados == 0
    assert estado_de(vencido) == ("pendiente", [True])  # leer no escribe

    registrar_venta(cuenta_a, evento.pk, pedido(1), AHORA)

    assert estado_de(vencido) == ("vencido", [False])
    assert [r.accion for r in RegistroHistorial.objects.order_by("id")] == ["vencido", "creado"]


def test_si_la_venta_falla_el_vencimiento_se_deshace(cuenta_a: Cuenta) -> None:  # RN-14, RN-20
    evento = evento_de(cuenta_a, cupo=1)
    vencido = en_linea(evento, "1", AHORA)

    with pytest.raises(VentaEnConflicto):
        registrar_venta(cuenta_a, evento.pk, pedido(2), AHORA)

    assert estado_de(vencido) == ("pendiente", [True])
    assert not RegistroHistorial.objects.exists()


def test_anular_tambien_materializa_lo_vencido(cuenta_a: Cuenta) -> None:  # RN-20, ADR 0003
    evento = evento_de(cuenta_a)
    venta, _ = registrar_venta(cuenta_a, evento.pk, pedido(1), AHORA)
    vencido = en_linea(evento, "3", AHORA + UNA_HORA)

    anular_venta(cuenta_a, evento.pk, venta.id, AHORA + UNA_HORA)

    assert estado_de(vencido) == ("vencido", [False])


def test_un_lugar_vencido_sin_materializar_se_puede_quitar(
    cuenta_a: Cuenta,
) -> None:  # RN-11, RN-20
    evento = crear_evento(cuenta_a, nombre="Función", precio_base=Decimal("150.00"))
    configurar_lugares(cuenta_a, evento.pk, PedidoGeneral(2), AHORA)
    evento.refresh_from_db()
    vencido = en_linea(evento, "2", AHORA)

    configurar_lugares(cuenta_a, evento.pk, PedidoGeneral(1), AHORA)

    assert estado_de(vencido) == ("vencido", [False])
    assert not Lugar.objects.get(evento=evento, etiqueta="2").activo
    # Con un apartado vencido, la modalidad sigue fija (RN-8).
    assert not obtener_lugares(cuenta_a, evento.pk, AHORA).modalidad_editable


@pytest.mark.parametrize("operacion", ["vender", "anular", "configurar"])
def test_sin_ahora_la_hora_se_toma_ya_con_el_bloqueo(  # RN-20
    cuenta_a: Cuenta, monkeypatch: pytest.MonkeyPatch, operacion: str
) -> None:
    """El apartado vence mientras la petición espera su turno: ya no ocupa."""
    evento = evento_de(cuenta_a, cupo=2)
    venta, _ = registrar_venta(cuenta_a, evento.pk, pedido(1), AHORA)
    vencido = en_linea(evento, "2", AHORA + UNA_HORA)
    reloj = [AHORA]
    monkeypatch.setattr(timezone, "now", lambda: reloj[0])

    def tras_esperar(cuenta: Cuenta, evento_id: int) -> Evento:
        bloqueado = evento_bloqueado(cuenta, evento_id)
        reloj[0] = AHORA + 2 * UNA_HORA
        return bloqueado

    for modulo in (casos_de_ventas, casos_de_lugares):
        monkeypatch.setattr(modulo, "evento_bloqueado", tras_esperar)

    if operacion == "vender":
        nueva, _ = registrar_venta(cuenta_a, evento.pk, pedido(1))
        assert nueva.creado_en == AHORA + 2 * UNA_HORA
    elif operacion == "anular":
        anular_venta(cuenta_a, evento.pk, venta.id)
    else:
        configurar_lugares(cuenta_a, evento.pk, PedidoGeneral(1))

    assert estado_de(vencido) == ("vencido", [False])
