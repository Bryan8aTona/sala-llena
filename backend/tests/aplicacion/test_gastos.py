"""Casos de uso de gastos: agregar, editar, anular y listar (RN-1, RN-7, RN-31, RNF-7)."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from sala_llena.aplicacion import gastos as casos
from sala_llena.aplicacion.cobro import guardar_datos_cobro
from sala_llena.aplicacion.eventos import (
    EventoNoEncontrado,
    crear_evento,
    pausar_evento,
    publicar_evento,
)
from sala_llena.aplicacion.gastos import (
    GastoAnulado,
    GastoNoEncontrado,
    GastoYaRegistrado,
    agregar_gasto,
    anular_gasto,
    editar_gasto,
    listar_gastos,
)
from sala_llena.aplicacion.lugares import PedidoGeneral, configurar_lugares
from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento
from sala_llena.datos.gastos import Gasto
from sala_llena.datos.historial import RegistroHistorial
from sala_llena.dominio.gastos import GastoInvalido

pytestmark = pytest.mark.django_db

AHORA = datetime(2027, 3, 1, 12, 0, tzinfo=UTC)


def evento_de(cuenta: Cuenta, **datos: Any) -> Evento:
    return crear_evento(cuenta, nombre="Función", precio_base=Decimal("150.00"), **datos)


def agregar(cuenta: Cuenta, evento: Evento, concepto: str = "Renta", monto: str = "5000") -> Gasto:
    gasto, creado = agregar_gasto(cuenta, evento.pk, uuid.uuid4(), concepto, Decimal(monto), AHORA)
    assert creado
    return gasto


def lista(cuenta: Cuenta, evento: Evento) -> tuple[list[tuple[str, str]], str]:
    """Los vigentes como (concepto, monto) y su total."""
    vigentes = listar_gastos(cuenta, evento.pk)
    return [(g.concepto, str(g.monto)) for g in vigentes.gastos], str(vigentes.total)


def guardado() -> tuple[list[Any], list[Any]]:
    """Todo lo que un gasto escribe, para comprobar que nada cambió."""
    return (
        list(Gasto.objects.order_by("id").values()),
        list(RegistroHistorial.objects.order_by("id").values()),
    )


def historial(evento: Evento) -> list[tuple[str, str, str, int, Any]]:
    return [
        (r.entidad, r.accion, r.actor, r.entidad_id, r.datos)
        for r in RegistroHistorial.objects.filter(evento=evento).order_by("id")
    ]


# --- Agregar, editar, anular y listar ------------------------------------------------------------


def test_los_vigentes_suman_y_salen_del_mas_reciente_al_mas_antiguo(  # RN-7, RNF-8
    cuenta_a: Cuenta,
) -> None:
    evento = evento_de(cuenta_a)
    assert lista(cuenta_a, evento) == ([], "0.00")

    agregar(cuenta_a, evento, "  Renta ", "5000")
    agregar(cuenta_a, evento, "Sonido", "0.10")

    assert lista(cuenta_a, evento) == (
        [("Sonido", "0.10"), ("Renta", "5000.00")],
        "5000.10",
    )


def test_editar_cambia_el_total(cuenta_a: Cuenta) -> None:  # RN-7
    evento = evento_de(cuenta_a)
    gasto = agregar(cuenta_a, evento)

    editado = editar_gasto(
        cuenta_a,
        evento.pk,
        gasto.pk,
        {"concepto": " Renta de la sala ", "monto": Decimal("5500.55")},
        AHORA,
    )

    assert (editado.concepto, str(editado.monto)) == ("Renta de la sala", "5500.55")
    assert lista(cuenta_a, evento) == ([("Renta de la sala", "5500.55")], "5500.55")


def test_un_anulado_deja_de_sumar_y_no_se_borra(cuenta_a: Cuenta) -> None:  # RN-7, RN-31
    evento = evento_de(cuenta_a)
    renta = agregar(cuenta_a, evento)
    agregar(cuenta_a, evento, "Sonido", "800")

    anulado = anular_gasto(cuenta_a, evento.pk, renta.pk, AHORA)

    assert anulado.anulado
    assert lista(cuenta_a, evento) == ([("Sonido", "800.00")], "800.00")
    assert Gasto.objects.get(pk=renta.pk).anulado


def _publicado(cuenta: Cuenta) -> Evento:
    evento = evento_de(cuenta, inicio=datetime(2027, 3, 15, 20, 0, tzinfo=UTC))
    configurar_lugares(cuenta, evento.pk, PedidoGeneral(10), AHORA)
    guardar_datos_cobro(
        cuenta,
        banco="BBVA",
        titular="Ana López",
        cuenta_o_clabe="032180000118359719",
        instrucciones="",
    )
    publicar_evento(cuenta, evento.pk)
    return evento


def _pausado(cuenta: Cuenta) -> Evento:
    evento = _publicado(cuenta)
    pausar_evento(cuenta, evento.pk)
    return evento


def _pasado(cuenta: Cuenta) -> Evento:
    return evento_de(cuenta, inicio=datetime(2020, 3, 15, 20, 0, tzinfo=UTC))


@pytest.mark.parametrize("crear", [evento_de, _publicado, _pausado, _pasado])
def test_se_registran_en_cualquier_estado_y_fecha(cuenta_a: Cuenta, crear: Any) -> None:  # RN-7
    evento = crear(cuenta_a)

    gasto = agregar(cuenta_a, evento)
    editar_gasto(cuenta_a, evento.pk, gasto.pk, {"monto": Decimal("1")}, AHORA)
    anular_gasto(cuenta_a, evento.pk, gasto.pk, AHORA)

    assert lista(cuenta_a, evento) == ([], "0.00")


def test_editar_un_anulado_no_cambia_nada(cuenta_a: Cuenta) -> None:  # RN-7
    evento = evento_de(cuenta_a)
    gasto = agregar(cuenta_a, evento)
    anular_gasto(cuenta_a, evento.pk, gasto.pk, AHORA)
    antes = guardado()

    with pytest.raises(GastoAnulado) as excinfo:
        editar_gasto(cuenta_a, evento.pk, gasto.pk, {"monto": Decimal("1")}, AHORA)

    assert excinfo.value.gasto.pk == gasto.pk
    assert guardado() == antes


@pytest.mark.parametrize(("concepto", "monto"), [(" ", "1"), ("Renta", "0"), ("Renta", "1.005")])
def test_un_gasto_invalido_no_escribe_nada(  # RN-7, RNF-8
    cuenta_a: Cuenta, concepto: str, monto: str
) -> None:
    evento = evento_de(cuenta_a)
    gasto = agregar(cuenta_a, evento)
    antes = guardado()

    with pytest.raises(GastoInvalido):
        agregar_gasto(cuenta_a, evento.pk, uuid.uuid4(), concepto, Decimal(monto), AHORA)
    with pytest.raises(GastoInvalido):
        editar_gasto(
            cuenta_a,
            evento.pk,
            gasto.pk,
            {"concepto": concepto, "monto": Decimal(monto)},
            AHORA,
        )

    assert guardado() == antes


# --- Clave por intento ---------------------------------------------------------------------------


def test_repetir_la_clave_no_suma_dos_veces(cuenta_a: Cuenta) -> None:  # RN-7
    evento = evento_de(cuenta_a)
    clave = uuid.uuid4()
    gasto, _ = agregar_gasto(cuenta_a, evento.pk, clave, "Renta", Decimal("5000"), AHORA)
    antes = guardado()

    otra, creado = agregar_gasto(cuenta_a, evento.pk, clave, " Renta ", Decimal("5000.00"), AHORA)

    assert (otra.pk, creado) == (gasto.pk, False)
    assert guardado() == antes


@pytest.mark.parametrize(("concepto", "monto"), [("Renta", "5500"), ("Sala", "5000")])
def test_la_clave_con_otros_datos_se_rechaza_con_el_guardado(  # RN-7
    cuenta_a: Cuenta, concepto: str, monto: str
) -> None:
    evento = evento_de(cuenta_a)
    clave = uuid.uuid4()
    gasto, _ = agregar_gasto(cuenta_a, evento.pk, clave, "Renta", Decimal("5000"), AHORA)
    antes = guardado()

    with pytest.raises(GastoYaRegistrado) as excinfo:
        agregar_gasto(cuenta_a, evento.pk, clave, concepto, Decimal(monto), AHORA)

    assert excinfo.value.gasto.pk == gasto.pk
    assert guardado() == antes


def test_la_clave_se_compara_con_los_datos_actuales(cuenta_a: Cuenta) -> None:  # RN-7
    evento = evento_de(cuenta_a)
    clave = uuid.uuid4()
    gasto, _ = agregar_gasto(cuenta_a, evento.pk, clave, "Renta", Decimal("5000"), AHORA)
    editar_gasto(cuenta_a, evento.pk, gasto.pk, {"monto": Decimal("5500")}, AHORA)

    with pytest.raises(GastoYaRegistrado):
        agregar_gasto(cuenta_a, evento.pk, clave, "Renta", Decimal("5000"), AHORA)
    igual, creado = agregar_gasto(cuenta_a, evento.pk, clave, "Renta", Decimal("5500"), AHORA)

    assert (igual.pk, creado) == (gasto.pk, False)


def test_la_clave_de_un_anulado_no_lo_revive(cuenta_a: Cuenta) -> None:  # RN-7
    evento = evento_de(cuenta_a)
    clave = uuid.uuid4()
    gasto, _ = agregar_gasto(cuenta_a, evento.pk, clave, "Renta", Decimal("5000"), AHORA)
    anular_gasto(cuenta_a, evento.pk, gasto.pk, AHORA)

    previo, creado = agregar_gasto(cuenta_a, evento.pk, clave, "Renta", Decimal("5000"), AHORA)

    assert (previo.pk, previo.anulado, creado) == (gasto.pk, True, False)
    assert lista(cuenta_a, evento) == ([], "0.00")


# --- Historial -----------------------------------------------------------------------------------


def test_cada_cambio_queda_en_el_historial(cuenta_a: Cuenta) -> None:  # RN-31, RNF-8
    evento = evento_de(cuenta_a)
    gasto = agregar(cuenta_a, evento)
    editar_gasto(cuenta_a, evento.pk, gasto.pk, {"monto": Decimal("5500")}, AHORA)
    editar_gasto(
        cuenta_a,
        evento.pk,
        gasto.pk,
        {"concepto": "Sala", "monto": Decimal("5500")},
        AHORA,
    )
    anular_gasto(cuenta_a, evento.pk, gasto.pk, AHORA)

    def registro(accion: str, datos: Any) -> tuple[str, str, str, int, Any]:
        return ("gasto", accion, "organizadora", gasto.pk, datos)

    assert historial(evento) == [
        registro("creado", {"concepto": "Renta", "monto": "5000.00"}),
        registro("editado", {"anterior": {"monto": "5000.00"}, "nuevo": {"monto": "5500.00"}}),
        registro("editado", {"anterior": {"concepto": "Renta"}, "nuevo": {"concepto": "Sala"}}),
        registro("anulado", {"concepto": "Sala", "monto": "5500.00"}),
    ]
    assert {r.ocurrido_en for r in RegistroHistorial.objects.all()} == {AHORA}


def test_editar_sin_cambios_y_anular_dos_veces_no_dejan_registro(cuenta_a: Cuenta) -> None:  # RN-31
    evento = evento_de(cuenta_a)
    gasto = agregar(cuenta_a, evento)
    antes = guardado()

    editar_gasto(cuenta_a, evento.pk, gasto.pk, {}, AHORA)
    editar_gasto(
        cuenta_a,
        evento.pk,
        gasto.pk,
        {"concepto": " Renta ", "monto": Decimal("5000.00")},
        AHORA,
    )
    assert guardado() == antes

    anular_gasto(cuenta_a, evento.pk, gasto.pk, AHORA)
    antes = guardado()
    otra_vez = anular_gasto(cuenta_a, evento.pk, gasto.pk, AHORA)

    assert otra_vez.anulado
    assert guardado() == antes


# --- Aislamiento y consultas ---------------------------------------------------------------------


def test_un_gasto_de_otra_cuenta_o_de_otro_evento_no_existe(  # RN-1
    cuenta_a: Cuenta, cuenta_b: Cuenta
) -> None:
    evento, otro = evento_de(cuenta_a), evento_de(cuenta_a)
    gasto = agregar(cuenta_a, evento)
    ajeno = evento_de(cuenta_b)
    antes = guardado()

    for cuenta, donde, error in (
        (cuenta_b, evento, EventoNoEncontrado),
        (cuenta_b, ajeno, GastoNoEncontrado),
        (cuenta_a, otro, GastoNoEncontrado),
    ):
        with pytest.raises(error):
            editar_gasto(cuenta, donde.pk, gasto.pk, {"monto": Decimal("1")}, AHORA)
        with pytest.raises(error):
            anular_gasto(cuenta, donde.pk, gasto.pk, AHORA)
    with pytest.raises(EventoNoEncontrado):
        agregar_gasto(cuenta_b, evento.pk, uuid.uuid4(), "Renta", Decimal("1"), AHORA)
    with pytest.raises(EventoNoEncontrado):
        listar_gastos(cuenta_b, evento.pk)

    assert guardado() == antes


def test_listar_hace_las_mismas_consultas_con_1_y_con_50(cuenta_a: Cuenta) -> None:  # RNF-7
    evento = evento_de(cuenta_a)
    agregar(cuenta_a, evento)
    with CaptureQueriesContext(connection) as con_uno:
        casos.listar_gastos(cuenta_a, evento.pk)
    for _ in range(49):
        agregar(cuenta_a, evento)

    with CaptureQueriesContext(connection) as con_50:
        vigentes = casos.listar_gastos(cuenta_a, evento.pk)

    assert len(vigentes.gastos) == 50
    assert len(con_50) == len(con_uno) == 2
