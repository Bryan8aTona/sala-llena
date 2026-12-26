"""Casos de uso de lugares: ver y configurar (RN-1, RN-8, RN-9, RN-10, RN-11, RN-12, RNF-7).

Unas pruebas sustituyen `ocupacion_de`; las del final usan ventas reales.
"""

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from sala_llena.aplicacion import lugares as casos
from sala_llena.aplicacion.cobro import guardar_datos_cobro
from sala_llena.aplicacion.eventos import (
    EventoNoEncontrado,
    crear_evento,
    editar_evento,
    pausar_evento,
    publicar_evento,
)
from sala_llena.aplicacion.lugares import (
    PedidoGeneral,
    PedidoNumerada,
    configurar_lugares,
    obtener_lugares,
)
from sala_llena.aplicacion.ventas import PedidoVenta, Venta, anular_venta, registrar_venta
from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento
from sala_llena.datos.lugares import Lugar
from sala_llena.dominio.apartados import Tipo
from sala_llena.dominio.lugares import LugaresInvalidos, LugarPedido, Modalidad, Ocupacion

pytestmark = pytest.mark.django_db

AHORA = datetime(2027, 3, 1, 12, 0, tzinfo=UTC)


def evento_de(cuenta: Cuenta) -> Evento:
    return crear_evento(cuenta, nombre="Función", precio_base=Decimal("150.00"))


def pedido(
    etiqueta: str,
    columna: int,
    *,
    fila: int = 0,
    id: int | None = None,
    precio: str | None = None,
) -> LugarPedido:
    return LugarPedido(id, fila, columna, etiqueta, None if precio is None else Decimal(precio))


def numerada(*pedidos: LugarPedido, filas: int = 2, columnas: int = 5) -> PedidoNumerada:
    return PedidoNumerada(filas, columnas, list(pedidos))


def activos(evento: Evento) -> dict[str, tuple[int | None, int | None, Decimal | None]]:
    return {
        lugar.etiqueta: (lugar.fila, lugar.columna, lugar.precio)
        for lugar in Lugar.objects.filter(evento=evento).activos()
    }


def ids(evento: Evento) -> dict[str, int]:
    return {lugar.etiqueta: lugar.id for lugar in Lugar.objects.filter(evento=evento).activos()}


def todo(evento: Evento) -> tuple[Any, list[Any]]:
    """Todo lo guardado del evento y sus lugares, para comprobar que nada cambió."""
    return (
        Evento.objects.filter(pk=evento.pk).values().get(),
        list(Lugar.objects.filter(evento=evento).order_by("id").values()),
    )


def ocupar(monkeypatch: pytest.MonkeyPatch, *ocupados: int) -> None:
    def falsa(evento: Evento, ahora: datetime) -> Ocupacion:
        return Ocupacion(frozenset(ocupados), tiene_apartados=True)

    monkeypatch.setattr(casos, "ocupacion_de", falsa)


def test_un_evento_sin_configurar_no_tiene_modalidad_ni_lugares(cuenta_a: Cuenta) -> None:  # RN-8
    estado = obtener_lugares(cuenta_a, evento_de(cuenta_a).pk, AHORA)

    assert (estado.modalidad, estado.filas, estado.columnas, estado.cupo) == (None,) * 4
    assert (estado.modalidad_editable, estado.ocupados, estado.lugares) == (True, 0, [])


def test_configurar_y_editar_una_cuadricula(cuenta_a: Cuenta) -> None:  # RN-9, RN-11, RN-12
    evento = evento_de(cuenta_a)
    configurar_lugares(
        cuenta_a,
        evento.pk,
        numerada(pedido(" A1 ", 0), pedido("A2", 1), pedido("A3", 2), pedido("A4", 3)),
        AHORA,
    )
    antes = ids(evento)
    assert set(antes) == {"A1", "A2", "A3", "A4"}

    estado = configurar_lugares(
        cuenta_a,
        evento.pk,
        numerada(
            pedido("A1", 4, fila=1, id=antes["A1"]),  # mover
            pedido("B2", 1, id=antes["A2"]),  # renombrar
            pedido("A3", 2, id=antes["A3"], precio="200"),  # precio
            pedido("A5", 3),  # agregar en la celda del quitado (A4)
            columnas=6,
        ),
        AHORA,
    )

    assert activos(evento) == {
        "A1": (1, 4, None),
        "B2": (0, 1, None),
        "A3": (0, 2, Decimal("200.00")),
        "A5": (0, 3, None),
    }
    assert {nombre: ids(evento)[nombre] for nombre in ("A1", "B2", "A3")} == {
        "A1": antes["A1"],
        "B2": antes["A2"],
        "A3": antes["A3"],
    }
    assert not Lugar.objects.get(pk=antes["A4"]).activo
    assert (estado.modalidad, estado.filas, estado.columnas) == (Modalidad.NUMERADA, 2, 6)
    assert [lugar.etiqueta for lugar in estado.lugares] == ["B2", "A3", "A5", "A1"]
    evento.refresh_from_db()
    assert (evento.modalidad, evento.filas, evento.columnas) == ("numerada", 2, 6)


def test_intercambiar_etiquetas_y_celdas_no_choca_con_los_indices(  # RN-9
    cuenta_a: Cuenta,
) -> None:
    evento = evento_de(cuenta_a)
    configurar_lugares(cuenta_a, evento.pk, numerada(pedido("A1", 0), pedido("A2", 1)), AHORA)
    antes = ids(evento)

    configurar_lugares(
        cuenta_a,
        evento.pk,
        numerada(pedido("A2", 0, id=antes["A1"]), pedido("A1", 1, id=antes["A2"])),
        AHORA,
    )
    assert ids(evento) == {"A2": antes["A1"], "A1": antes["A2"]}

    configurar_lugares(
        cuenta_a,
        evento.pk,
        numerada(pedido("A2", 1, id=antes["A1"]), pedido("A1", 0, id=antes["A2"])),
        AHORA,
    )
    assert activos(evento) == {"A2": (0, 1, None), "A1": (0, 0, None)}


def test_guardar_lo_mismo_no_cambia_nada(cuenta_a: Cuenta) -> None:  # RN-11
    evento = evento_de(cuenta_a)
    configurar_lugares(cuenta_a, evento.pk, numerada(pedido("A1", 0, precio="10")), AHORA)
    antes = todo(evento)

    configurar_lugares(
        cuenta_a,
        evento.pk,
        numerada(pedido("A1", 0, id=ids(evento)["A1"], precio="10.00")),
        AHORA,
    )

    assert todo(evento) == antes


def test_entrada_general_sube_y_baja_el_cupo(cuenta_a: Cuenta) -> None:  # RN-10
    evento = evento_de(cuenta_a)
    for cupo in (5, 8, 3):
        estado = configurar_lugares(cuenta_a, evento.pk, PedidoGeneral(cupo), AHORA)
        assert (estado.cupo, estado.lugares, estado.ocupados) == (cupo, [], 0)

    assert activos(evento) == {n: (None, None, None) for n in ("1", "2", "3")}
    evento.refresh_from_db()
    assert (evento.modalidad, evento.filas, evento.columnas) == ("general", None, None)


def test_cambiar_de_modalidad_desactiva_sin_borrar(cuenta_a: Cuenta) -> None:  # RN-8
    evento = evento_de(cuenta_a)
    configurar_lugares(cuenta_a, evento.pk, numerada(pedido("1", 0), pedido("A2", 1)), AHORA)

    configurar_lugares(cuenta_a, evento.pk, PedidoGeneral(2), AHORA)

    assert activos(evento) == {"1": (None, None, None), "2": (None, None, None)}
    assert Lugar.objects.filter(evento=evento, activo=False).count() == 2

    configurar_lugares(cuenta_a, evento.pk, numerada(pedido("1", 0)), AHORA)
    assert activos(evento) == {"1": (0, 0, None)}
    assert Lugar.objects.filter(evento=evento).count() == 5


def test_con_apartados_no_cambia_la_modalidad(  # RN-8
    cuenta_a: Cuenta, monkeypatch: pytest.MonkeyPatch
) -> None:
    evento = evento_de(cuenta_a)
    configurar_lugares(cuenta_a, evento.pk, numerada(pedido("A1", 0)), AHORA)
    antes = todo(evento)
    ocupar(monkeypatch)

    with pytest.raises(LugaresInvalidos) as excinfo:
        configurar_lugares(cuenta_a, evento.pk, PedidoGeneral(10), AHORA)

    assert excinfo.value.errores == {
        "modalidad": ["Ya no puedes cambiar la modalidad: el evento tiene apartados o ventas."]
    }
    assert todo(evento) == antes
    assert obtener_lugares(cuenta_a, evento.pk, AHORA).modalidad_editable is False


def test_con_ocupados_no_se_quitan_ni_se_renombran(  # RN-11
    cuenta_a: Cuenta, monkeypatch: pytest.MonkeyPatch
) -> None:
    evento = evento_de(cuenta_a)
    configurar_lugares(cuenta_a, evento.pk, numerada(pedido("A1", 0), pedido("A2", 1)), AHORA)
    antes = todo(evento)
    guardados = ids(evento)
    ocupar(monkeypatch, guardados["A1"])

    with pytest.raises(LugaresInvalidos) as excinfo:
        configurar_lugares(cuenta_a, evento.pk, numerada(pedido("Z", 3)), AHORA)

    assert excinfo.value.errores == {"lugares_quitados": ["No puedes quitar lugares ocupados: A1."]}
    assert todo(evento) == antes
    estado = obtener_lugares(cuenta_a, evento.pk, AHORA)
    assert estado.ocupados == 1
    assert [(lugar.etiqueta, lugar.ocupado) for lugar in estado.lugares] == [
        ("A1", True),
        ("A2", False),
    ]


def test_el_cupo_no_baja_de_los_ocupados(  # RN-11
    cuenta_a: Cuenta, monkeypatch: pytest.MonkeyPatch
) -> None:
    evento = evento_de(cuenta_a)
    configurar_lugares(cuenta_a, evento.pk, PedidoGeneral(4), AHORA)
    antes = todo(evento)
    ocupar(monkeypatch, ids(evento)["3"], ids(evento)["4"])

    with pytest.raises(LugaresInvalidos) as excinfo:
        configurar_lugares(cuenta_a, evento.pk, PedidoGeneral(1), AHORA)

    assert excinfo.value.errores == {
        "cupo": ["El cupo no puede ser menor que los 2 lugares ocupados."]
    }
    assert todo(evento) == antes

    configurar_lugares(cuenta_a, evento.pk, PedidoGeneral(2), AHORA)
    assert set(ids(evento)) == {"3", "4"}


@pytest.mark.parametrize("evento_id", [None, 999_999_999])
def test_otra_cuenta_no_ve_ni_configura(  # RN-1
    cuenta_a: Cuenta, cuenta_b: Cuenta, evento_id: int | None
) -> None:
    ajeno = evento_de(cuenta_a)
    pk = evento_id or ajeno.pk

    with pytest.raises(EventoNoEncontrado):
        obtener_lugares(cuenta_b, pk, AHORA)
    with pytest.raises(EventoNoEncontrado):
        configurar_lugares(cuenta_b, pk, PedidoGeneral(5), AHORA)
    assert not Lugar.objects.exists()


def test_el_id_de_un_lugar_de_otra_cuenta_no_existe(  # RN-1
    cuenta_a: Cuenta, cuenta_b: Cuenta
) -> None:
    ajeno = evento_de(cuenta_a)
    configurar_lugares(cuenta_a, ajeno.pk, numerada(pedido("A1", 0)), AHORA)
    propio = evento_de(cuenta_b)
    antes = todo(ajeno)

    with pytest.raises(LugaresInvalidos) as excinfo:
        configurar_lugares(
            cuenta_b, propio.pk, numerada(pedido("Mío", 1, id=ids(ajeno)["A1"])), AHORA
        )

    assert excinfo.value.errores == {
        "lugares": [{"id": ["Este lugar ya no existe. Recarga la página."]}]
    }
    assert todo(ajeno) == antes


def test_ver_los_lugares_no_consulta_mas_por_tener_mas(cuenta_a: Cuenta) -> None:  # RNF-7
    consultas = []
    for filas in (1, 50):
        evento = evento_de(cuenta_a)
        columnas = 5 if filas == 1 else 10
        pedidos = [pedido(f"{f}-{c}", c, fila=f) for f in range(filas) for c in range(columnas)]
        configurar_lugares(
            cuenta_a, evento.pk, numerada(*pedidos, filas=filas, columnas=columnas), AHORA
        )
        with CaptureQueriesContext(connection) as contexto:
            estado = obtener_lugares(cuenta_a, evento.pk, AHORA)
        assert len(estado.lugares) == filas * columnas  # 5 y 500
        consultas.append(len(contexto))

    assert consultas[0] == consultas[1]


# --- Un evento publicado no se queda sin lugares (RN-4, RN-9) ------------------------------------


def publicar_con_inicio(cuenta: Cuenta, evento: Evento) -> None:
    editar_evento(cuenta, evento.pk, {"inicio": datetime(2027, 3, 15, 2, 0, tzinfo=UTC)})
    guardar_datos_cobro(
        cuenta, banco="BBVA", titular="Ana", cuenta_o_clabe="032180000118359719", instrucciones=""
    )
    publicar_evento(cuenta, evento.pk)


@pytest.mark.parametrize("pausar", [False, True])
def test_numerada_sin_lugares_en_un_evento_publicado_se_rechaza(
    cuenta_a: Cuenta, pausar: bool
) -> None:  # RN-4, RN-9
    evento = evento_de(cuenta_a)
    configurar_lugares(cuenta_a, evento.pk, numerada(pedido("A1", 0)), AHORA)
    publicar_con_inicio(cuenta_a, evento)
    if pausar:
        pausar_evento(cuenta_a, evento.pk)
    antes = activos(evento)

    with pytest.raises(LugaresInvalidos) as error:
        configurar_lugares(cuenta_a, evento.pk, numerada(), AHORA)

    assert error.value.errores == {"lugares": ["Un evento publicado necesita al menos un lugar."]}
    assert activos(evento) == antes


def test_numerada_sin_lugares_en_un_borrador_se_guarda(cuenta_a: Cuenta) -> None:  # RN-4, RN-9
    evento = evento_de(cuenta_a)
    configurar_lugares(cuenta_a, evento.pk, numerada(pedido("A1", 0)), AHORA)

    configurar_lugares(cuenta_a, evento.pk, numerada(), AHORA)

    assert activos(evento) == {}


def test_cambiar_a_general_en_un_evento_publicado_se_permite(cuenta_a: Cuenta) -> None:  # RN-4
    evento = evento_de(cuenta_a)
    configurar_lugares(cuenta_a, evento.pk, numerada(pedido("A1", 0)), AHORA)
    publicar_con_inicio(cuenta_a, evento)

    estado = configurar_lugares(cuenta_a, evento.pk, PedidoGeneral(10), AHORA)

    assert estado.modalidad == Modalidad.GENERAL
    assert estado.cupo == 10


# --- Con ventas reales (RN-8, RN-11) ------------------------------------------------------------


def vender(cuenta: Cuenta, evento: Evento, *lugares: int, cantidad: int | None = None) -> Venta:
    pedido_venta = PedidoVenta(
        uuid.uuid4(), Tipo.EFECTIVO, "Luz", lugares=list(lugares), cantidad=cantidad
    )
    venta, _ = registrar_venta(cuenta, evento.pk, pedido_venta, AHORA)
    return venta


def test_la_modalidad_queda_fija_desde_la_primera_venta(cuenta_a: Cuenta) -> None:  # RN-8
    evento = evento_de(cuenta_a)
    configurar_lugares(cuenta_a, evento.pk, numerada(pedido("A1", 0)), AHORA)
    venta = vender(cuenta_a, evento, ids(evento)["A1"])

    for anulada in (False, True):
        if anulada:
            anular_venta(cuenta_a, evento.pk, venta.id, AHORA)
        with pytest.raises(LugaresInvalidos) as excinfo:
            configurar_lugares(cuenta_a, evento.pk, PedidoGeneral(10), AHORA)
        assert list(excinfo.value.errores) == ["modalidad"]
        assert obtener_lugares(cuenta_a, evento.pk, AHORA).modalidad_editable is False


def test_un_lugar_vendido_no_se_quita_ni_se_renombra_ni_se_mueve(cuenta_a: Cuenta) -> None:  # RN-11
    evento = evento_de(cuenta_a)
    configurar_lugares(cuenta_a, evento.pk, numerada(pedido("A1", 0), pedido("A2", 1)), AHORA)
    a1, a2 = ids(evento)["A1"], ids(evento)["A2"]
    venta = vender(cuenta_a, evento, a1)
    antes = todo(evento)

    for pedidos, errores in [
        (
            [pedido("A2", 1, id=a2)],
            {"lugares_quitados": ["No puedes quitar lugares ocupados: A1."]},
        ),
        (
            [pedido("Z", 0, id=a1), pedido("A2", 1, id=a2)],
            {"lugares": [{"etiqueta": ["No puedes cambiar la etiqueta de un lugar ocupado."]}, {}]},
        ),
        (
            [pedido("A1", 3, id=a1), pedido("A2", 1, id=a2)],
            {"lugares": [{"celda": ["No puedes mover un lugar ocupado."]}, {}]},
        ),
    ]:
        with pytest.raises(LugaresInvalidos) as excinfo:
            configurar_lugares(cuenta_a, evento.pk, numerada(*pedidos), AHORA)
        assert excinfo.value.errores == errores
        assert todo(evento) == antes

    estado = configurar_lugares(
        cuenta_a,
        evento.pk,
        numerada(pedido("A1", 0, id=a1, precio="300"), pedido("A2", 1, id=a2)),
        AHORA,
    )
    assert [(x.etiqueta, x.ocupado, x.precio) for x in estado.lugares] == [
        ("A1", True, Decimal("300.00")),
        ("A2", False, None),
    ]

    anular_venta(cuenta_a, evento.pk, venta.id, AHORA)
    configurar_lugares(cuenta_a, evento.pk, numerada(pedido("A2", 1, id=a2)), AHORA)
    assert set(ids(evento)) == {"A2"}


def test_el_cupo_no_baja_de_los_vendidos(cuenta_a: Cuenta) -> None:  # RN-11
    evento = evento_de(cuenta_a)
    configurar_lugares(cuenta_a, evento.pk, PedidoGeneral(4), AHORA)
    venta = vender(cuenta_a, evento, cantidad=2)

    with pytest.raises(LugaresInvalidos) as excinfo:
        configurar_lugares(cuenta_a, evento.pk, PedidoGeneral(1), AHORA)
    assert excinfo.value.errores == {
        "cupo": ["El cupo no puede ser menor que los 2 lugares ocupados."]
    }

    anular_venta(cuenta_a, evento.pk, venta.id, AHORA)
    assert configurar_lugares(cuenta_a, evento.pk, PedidoGeneral(1), AHORA).cupo == 1
