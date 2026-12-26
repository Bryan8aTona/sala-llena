"""Casos de uso de ventas manuales: registrar, anular y listar (RN-1, RN-12, RN-14, RN-16, RN-19,
RN-26, RN-31, RNF-7)."""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.db import IntegrityError, connection
from django.db.models import Sum
from django.test.utils import CaptureQueriesContext

from sala_llena.aplicacion import ventas as casos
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
from sala_llena.aplicacion.ventas import (
    PedidoVenta,
    Venta,
    VentaNoEncontrada,
    VentaYaRegistrada,
    anular_venta,
    listar_ventas,
    registrar_venta,
)
from sala_llena.datos.apartados import Apartado, Asignacion
from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento
from sala_llena.datos.historial import RegistroHistorial
from sala_llena.datos.lugares import Lugar
from sala_llena.dominio.apartados import EstadoApartado, Tipo
from sala_llena.dominio.codigos import ALFABETO
from sala_llena.dominio.lugares import LugarPedido, Ocupacion
from sala_llena.dominio.ventas import VentaEnConflicto, VentaInvalida

pytestmark = pytest.mark.django_db

AHORA = datetime(2027, 3, 1, 12, 0, tzinfo=UTC)


def evento_numerado(cuenta: Cuenta) -> Evento:
    """A1 y A3 al precio base ($150); A2 con precio propio ($200)."""
    evento = crear_evento(cuenta, nombre="Función", precio_base=Decimal("150.00"))
    lugares = [
        LugarPedido(None, 0, 0, "A1", None),
        LugarPedido(None, 0, 1, "A2", Decimal("200.00")),
        LugarPedido(None, 0, 2, "A3", None),
    ]
    configurar_lugares(cuenta, evento.pk, PedidoNumerada(1, 3, lugares), AHORA)
    evento.refresh_from_db()
    return evento


def evento_general(cuenta: Cuenta, cupo: int = 5) -> Evento:
    evento = crear_evento(cuenta, nombre="Función", precio_base=Decimal("150.00"))
    configurar_lugares(cuenta, evento.pk, PedidoGeneral(cupo), AHORA)
    evento.refresh_from_db()
    return evento


def ids(evento: Evento) -> dict[str, int]:
    return {lugar.etiqueta: lugar.pk for lugar in Lugar.objects.filter(evento=evento).activos()}


def pedido(
    *,
    tipo: Tipo = Tipo.EFECTIVO,
    nombre: str = "Luz Peña",
    telefono: str | None = None,
    lugares: Sequence[int] | None = None,
    cantidad: int | None = None,
    clave: uuid.UUID | None = None,
) -> PedidoVenta:
    return PedidoVenta(clave or uuid.uuid4(), tipo, nombre, telefono, lugares, cantidad)


def vender(cuenta: Cuenta, evento: Evento, *, ahora: datetime = AHORA, **datos: Any) -> Venta:
    venta, creada = registrar_venta(cuenta, evento.pk, pedido(**datos), ahora)
    assert creada
    return venta


def cobrado(evento: Evento) -> Decimal:
    """Lo cobrado: la suma de `precio` de las asignaciones de apartados pagados (ADR 0006)."""
    suma = Asignacion.objects.filter(
        apartado__evento=evento, apartado__estado=EstadoApartado.PAGADO.value
    ).aggregate(total=Sum("precio"))["total"]
    return suma or Decimal("0.00")


def guardado() -> tuple[list[Any], list[Any], list[Any]]:
    """Todo lo que una venta escribe, para comprobar que nada cambió."""
    return (
        list(Apartado.objects.order_by("id").values()),
        list(Asignacion.objects.order_by("id").values()),
        list(RegistroHistorial.objects.order_by("id").values()),
    )


def historial(evento: Evento) -> list[tuple[str, str, str, int, Any]]:
    return [
        (r.entidad, r.accion, r.actor, r.entidad_id, r.datos)
        for r in RegistroHistorial.objects.filter(evento=evento).order_by("id")
    ]


# --- Registrar -----------------------------------------------------------------------------------


def test_efectivo_en_numerada_cobra_el_precio_vigente_de_cada_lugar(  # RN-12, RN-26
    cuenta_a: Cuenta,
) -> None:
    evento = evento_numerado(cuenta_a)
    lugares = ids(evento)

    venta = vender(
        cuenta_a,
        evento,
        nombre="  Luz Peña ",
        telefono="+52 1 55 1234 5678",
        lugares=[lugares["A2"], lugares["A1"]],
    )

    assert (venta.tipo, venta.estado, venta.nombre) == ("efectivo", "pagado", "Luz Peña")
    assert (venta.telefono, venta.cantidad, str(venta.total)) == ("5512345678", 2, "350.00")
    assert venta.creado_en == AHORA
    assert [(x.id, x.etiqueta, str(x.precio)) for x in venta.lugares] == [
        (lugares["A1"], "A1", "150.00"),
        (lugares["A2"], "A2", "200.00"),
    ]
    apartado = Apartado.objects.get(pk=venta.id)
    assert (apartado.estado, apartado.pagado_en, apartado.creado_en) == ("pagado", AHORA, AHORA)
    assert (apartado.vence_en, apartado.token_privado, apartado.datos_cobro) == (None, None, {})
    assert apartado.nombre_normalizado == "luz pena"  # RN-29
    assert cobrado(evento) == Decimal("350.00")
    assert obtener_lugares(cuenta_a, evento.pk, AHORA).ocupados == 2


def test_cortesia_en_numerada_ocupa_y_cobra_cero(cuenta_a: Cuenta) -> None:  # RN-26
    evento = evento_numerado(cuenta_a)

    venta = vender(cuenta_a, evento, tipo=Tipo.CORTESIA, lugares=[ids(evento)["A2"]])

    assert (venta.tipo, venta.telefono, str(venta.total)) == ("cortesia", None, "0.00")
    assert [str(x.precio) for x in venta.lugares] == ["0.00"]
    assert cobrado(evento) == Decimal("0.00")
    assert obtener_lugares(cuenta_a, evento.pk, AHORA).ocupados == 1


@pytest.mark.parametrize(("tipo", "total"), [(Tipo.EFECTIVO, "300.00"), (Tipo.CORTESIA, "0.00")])
def test_en_general_el_sistema_asigna_y_no_muestra_los_numeros(  # RN-10, RN-26
    cuenta_a: Cuenta, tipo: Tipo, total: str
) -> None:
    evento = evento_general(cuenta_a)

    venta = vender(cuenta_a, evento, tipo=tipo, cantidad=2)

    assert (venta.cantidad, venta.lugares, str(venta.total)) == (2, [], total)
    asignados = Asignacion.objects.filter(apartado_id=venta.id).values_list(
        "lugar__etiqueta", flat=True
    )
    assert sorted(asignados) == ["1", "2"]
    assert obtener_lugares(cuenta_a, evento.pk, AHORA).ocupados == 2


@pytest.mark.parametrize("situacion", ["borrador", "publicado", "en_pausa", "cerrado", "iniciado"])
def test_se_vende_en_cualquier_estado_del_evento(  # RN-4, RN-26
    cuenta_a: Cuenta, situacion: str
) -> None:
    evento = evento_general(cuenta_a)
    ahora = AHORA
    if situacion != "borrador":
        editar_evento(
            cuenta_a,
            evento.pk,
            {
                "inicio": AHORA + timedelta(days=7),
                "cierre_apartados": AHORA + timedelta(days=1),
            },
        )
        guardar_datos_cobro(
            cuenta_a,
            banco="BBVA",
            titular="Ana",
            cuenta_o_clabe="032180000118359719",
            instrucciones="",
        )
        publicar_evento(cuenta_a, evento.pk)
    if situacion == "en_pausa":
        pausar_evento(cuenta_a, evento.pk)
    elif situacion == "cerrado":
        ahora = AHORA + timedelta(days=2)
    elif situacion == "iniciado":
        ahora = AHORA + timedelta(days=8)

    assert vender(cuenta_a, evento, ahora=ahora, cantidad=1).estado == "pagado"


def test_el_maximo_por_apartado_no_aplica(cuenta_a: Cuenta) -> None:  # RN-15, RN-26
    evento = evento_general(cuenta_a, cupo=10)
    assert evento.max_por_apartado == 6

    assert vender(cuenta_a, evento, cantidad=10).cantidad == 10


def test_varias_ventas_con_el_mismo_telefono(cuenta_a: Cuenta) -> None:  # RN-17, RN-26
    evento = evento_general(cuenta_a)

    for _ in range(3):
        vender(cuenta_a, evento, telefono="5512345678", cantidad=1)


def test_cambiar_precios_no_altera_la_venta(cuenta_a: Cuenta) -> None:  # RN-12
    evento = evento_numerado(cuenta_a)
    lugares = ids(evento)
    vender(cuenta_a, evento, lugares=[lugares["A1"], lugares["A2"]])

    editar_evento(cuenta_a, evento.pk, {"precio_base": Decimal("999.00")})
    nuevos = [
        LugarPedido(lugares["A1"], 0, 0, "A1", None),
        LugarPedido(lugares["A2"], 0, 1, "A2", Decimal("1.00")),
    ]
    configurar_lugares(cuenta_a, evento.pk, PedidoNumerada(1, 3, nuevos), AHORA)

    (venta,) = listar_ventas(cuenta_a, evento.pk)
    assert str(venta.total) == "350.00"
    assert [str(x.precio) for x in venta.lugares] == ["150.00", "200.00"]


def test_un_evento_sin_lugares_configurados_no_vende(cuenta_a: Cuenta) -> None:  # RN-26
    evento = crear_evento(cuenta_a, nombre="Función", precio_base=Decimal("150.00"))

    with pytest.raises(VentaEnConflicto) as excinfo:
        registrar_venta(cuenta_a, evento.pk, pedido(cantidad=1), AHORA)

    assert excinfo.value.mensaje == "Configura los lugares del evento."
    assert guardado() == ([], [], [])


@pytest.mark.parametrize(
    ("datos", "campo"),
    [
        ({"tipo": Tipo.TRANSFERENCIA, "cantidad": 1}, "tipo"),
        ({"nombre": "   ", "cantidad": 1}, "nombre"),
        ({"telefono": "123", "cantidad": 1}, "telefono"),
        ({"cantidad": None, "lugares": [1]}, "cantidad"),
    ],
)
def test_un_pedido_invalido_no_guarda_nada(  # RN-16, RN-26
    cuenta_a: Cuenta, datos: dict[str, Any], campo: str
) -> None:
    evento = evento_general(cuenta_a)

    with pytest.raises(VentaInvalida) as excinfo:
        registrar_venta(cuenta_a, evento.pk, pedido(**datos), AHORA)

    assert list(excinfo.value.errores) == [campo]
    assert guardado() == ([], [], [])


@pytest.mark.parametrize("telefono", [None, "", "   "])
def test_el_telefono_es_opcional(cuenta_a: Cuenta, telefono: str | None) -> None:  # RN-16
    evento = evento_general(cuenta_a)

    assert vender(cuenta_a, evento, telefono=telefono, cantidad=1).telefono is None


# --- Ningún lugar dos veces -----------------------------------------------------------------------


def test_con_un_lugar_ocupado_no_se_vende_ninguno(cuenta_a: Cuenta) -> None:  # RN-14
    evento = evento_numerado(cuenta_a)
    lugares = ids(evento)
    vender(cuenta_a, evento, lugares=[lugares["A2"]])
    antes = guardado()

    with pytest.raises(VentaEnConflicto) as excinfo:
        registrar_venta(cuenta_a, evento.pk, pedido(lugares=[lugares["A1"], lugares["A2"]]), AHORA)

    assert (excinfo.value.mensaje, excinfo.value.lugares) == (
        "Ya está ocupado: A2.",
        [lugares["A2"]],
    )
    assert guardado() == antes


def test_en_general_sin_lugares_suficientes_no_se_vende_ninguno(cuenta_a: Cuenta) -> None:  # RN-14
    evento = evento_general(cuenta_a, cupo=3)
    vender(cuenta_a, evento, cantidad=2)
    antes = guardado()

    with pytest.raises(VentaEnConflicto) as excinfo:
        registrar_venta(cuenta_a, evento.pk, pedido(cantidad=2), AHORA)

    assert excinfo.value.mensaje == "Solo queda 1 lugar libre."
    assert guardado() == antes


def test_al_subir_el_cupo_se_venden_los_lugares_nuevos(cuenta_a: Cuenta) -> None:  # RN-10, RN-11
    evento = evento_general(cuenta_a, cupo=1)
    primera = vender(cuenta_a, evento, cantidad=1)

    configurar_lugares(cuenta_a, evento.pk, PedidoGeneral(3), AHORA)

    assert vender(cuenta_a, evento, cantidad=2).cantidad == 2
    assert [v.cantidad for v in listar_ventas(cuenta_a, evento.pk) if v.id == primera.id] == [1]


def test_el_indice_unico_es_la_ultima_defensa(  # RN-14, ADR 0004
    cuenta_a: Cuenta, monkeypatch: pytest.MonkeyPatch
) -> None:
    evento = evento_numerado(cuenta_a)
    a1 = ids(evento)["A1"]
    vender(cuenta_a, evento, lugares=[a1])
    antes = guardado()

    def nada_ocupado(evento: Evento, ahora: datetime) -> Ocupacion:
        return Ocupacion(frozenset(), tiene_apartados=False)

    monkeypatch.setattr(casos, "ocupacion_de", nada_ocupado)
    with pytest.raises(VentaEnConflicto) as excinfo:
        registrar_venta(cuenta_a, evento.pk, pedido(lugares=[a1]), AHORA)

    assert (excinfo.value.mensaje, excinfo.value.lugares) == (
        "Un lugar que elegiste ya no está libre. Recarga la página.",
        [],
    )
    assert guardado() == antes


@pytest.mark.parametrize("cual", ["quitado", "de_otro_evento"])
def test_solo_se_venden_los_lugares_activos_del_evento(
    cuenta_a: Cuenta, cual: str
) -> None:  # RN-26
    evento, otro = evento_numerado(cuenta_a), evento_numerado(cuenta_a)
    if cual == "quitado":
        pedido_id = ids(evento)["A2"]
        solo_a1 = [LugarPedido(ids(evento)["A1"], 0, 0, "A1", None)]
        configurar_lugares(cuenta_a, evento.pk, PedidoNumerada(1, 3, solo_a1), AHORA)
    else:
        pedido_id = ids(otro)["A2"]

    with pytest.raises(VentaInvalida) as excinfo:
        registrar_venta(cuenta_a, evento.pk, pedido(lugares=[pedido_id]), AHORA)

    assert excinfo.value.errores == {
        "lugares": ["Un lugar que elegiste ya no existe. Recarga la página."]
    }
    assert guardado() == ([], [], [])


# --- Repetir un envío ----------------------------------------------------------------------------


@pytest.mark.parametrize("numerada", [True, False])
def test_repetir_la_clave_devuelve_la_misma_venta(
    cuenta_a: Cuenta, numerada: bool
) -> None:  # RN-26
    evento = evento_numerado(cuenta_a) if numerada else evento_general(cuenta_a, cupo=2)
    clave = uuid.uuid4()
    if numerada:
        a1, a2 = ids(evento)["A1"], ids(evento)["A2"]
        primero: dict[str, Any] = {"lugares": [a1, a2]}
        repetido: dict[str, Any] = {"lugares": [a2, a1]}
    else:
        primero = repetido = {"cantidad": 2}
    venta = vender(cuenta_a, evento, clave=clave, telefono="5512345678", **primero)
    editar_evento(cuenta_a, evento.pk, {"precio_base": Decimal("999.00")})
    antes = guardado()

    otra_vez = pedido(clave=clave, telefono="+52 55 1234 5678", nombre="Luz Peña ", **repetido)
    assert registrar_venta(cuenta_a, evento.pk, otra_vez, AHORA) == (venta, False)
    assert guardado() == antes


@pytest.mark.parametrize(
    "cambio",
    [
        {"nombre": "Otra persona"},
        {"tipo": Tipo.CORTESIA},
        {"telefono": "5500000000"},
        {"telefono": None},
        {"cantidad": 2},
        {"cantidad": None},
    ],
)
def test_la_misma_clave_con_otros_datos_no_crea_nada(  # RN-26
    cuenta_a: Cuenta, cambio: dict[str, Any]
) -> None:
    evento = evento_general(cuenta_a)
    datos: dict[str, Any] = {"clave": uuid.uuid4(), "telefono": "5512345678", "cantidad": 1}
    original = vender(cuenta_a, evento, **datos)
    antes = guardado()

    with pytest.raises(VentaYaRegistrada) as excinfo:
        registrar_venta(cuenta_a, evento.pk, pedido(**{**datos, **cambio}), AHORA)

    assert excinfo.value.mensaje == (
        "Esta venta ya se registró con otros datos. Revisa la lista de ventas."
    )
    assert excinfo.value.lugares == []
    assert excinfo.value.venta == original
    assert guardado() == antes


@pytest.mark.parametrize("etiquetas", [["A1"], ["A1", "A3"], ["A1", "A2", "A2"]])
def test_la_misma_clave_con_otros_lugares_no_crea_nada(  # RN-26
    cuenta_a: Cuenta, etiquetas: list[str]
) -> None:
    evento = evento_numerado(cuenta_a)
    lugares = ids(evento)
    clave = uuid.uuid4()
    vender(cuenta_a, evento, clave=clave, lugares=[lugares["A1"], lugares["A2"]])
    antes = guardado()

    with pytest.raises(VentaEnConflicto):
        registrar_venta(
            cuenta_a,
            evento.pk,
            pedido(clave=clave, lugares=[lugares[e] for e in etiquetas]),
            AHORA,
        )

    assert guardado() == antes


def test_la_misma_clave_en_otro_evento_crea_otra_venta(cuenta_a: Cuenta) -> None:  # RN-26
    clave = uuid.uuid4()

    ventas = [vender(cuenta_a, evento_general(cuenta_a), clave=clave, cantidad=1) for _ in range(2)]

    assert ventas[0].id != ventas[1].id


def test_repetir_la_clave_de_una_anulada_no_la_revive(cuenta_a: Cuenta) -> None:  # RN-26
    evento = evento_general(cuenta_a)
    clave = uuid.uuid4()
    venta = vender(cuenta_a, evento, clave=clave, cantidad=1)
    anular_venta(cuenta_a, evento.pk, venta.id, AHORA)

    repetida, creada = registrar_venta(cuenta_a, evento.pk, pedido(clave=clave, cantidad=1), AHORA)

    assert (repetida.id, repetida.estado, creada) == (venta.id, "cancelado", False)
    assert listar_ventas(cuenta_a, evento.pk) == []


def test_la_clave_de_una_anulada_con_otros_datos_la_devuelve_anulada(  # RN-26
    cuenta_a: Cuenta,
) -> None:
    evento = evento_general(cuenta_a)
    clave = uuid.uuid4()
    original = vender(cuenta_a, evento, clave=clave, cantidad=1)
    anular_venta(cuenta_a, evento.pk, original.id, AHORA)

    with pytest.raises(VentaYaRegistrada) as excinfo:
        registrar_venta(cuenta_a, evento.pk, pedido(clave=clave, cantidad=2), AHORA)

    assert (excinfo.value.venta.id, excinfo.value.venta.estado) == (original.id, "cancelado")
    assert listar_ventas(cuenta_a, evento.pk) == []


# --- Anular ----------------------------------------------------------------------------------------


def test_anular_libera_los_lugares_y_sale_de_lo_cobrado(cuenta_a: Cuenta) -> None:  # RN-26, RN-31
    evento = evento_numerado(cuenta_a)
    a1 = ids(evento)["A1"]
    venta = vender(cuenta_a, evento, lugares=[a1])
    vender(cuenta_a, evento, lugares=[ids(evento)["A2"]])
    assert cobrado(evento) == Decimal("350.00")

    anulada = anular_venta(cuenta_a, evento.pk, venta.id, AHORA)

    assert (anulada.id, anulada.estado, str(anulada.total)) == (venta.id, "cancelado", "150.00")
    assert cobrado(evento) == Decimal("200.00")
    apartado = Apartado.objects.get(pk=venta.id)
    assert (apartado.estado, apartado.cancelado_por) == ("cancelado", "organizadora")
    # Se desactiva, no se borra, y conserva el precio.
    assert list(Asignacion.objects.filter(apartado=apartado).values_list("activa", "precio")) == [
        (False, Decimal("150.00"))
    ]
    assert obtener_lugares(cuenta_a, evento.pk, AHORA).ocupados == 1
    assert vender(cuenta_a, evento, lugares=[a1]).id != venta.id


def test_anular_dos_veces_no_cambia_nada(cuenta_a: Cuenta) -> None:  # RN-26
    evento = evento_general(cuenta_a)
    venta = vender(cuenta_a, evento, cantidad=1)
    primera = anular_venta(cuenta_a, evento.pk, venta.id, AHORA)
    antes = guardado()

    assert anular_venta(cuenta_a, evento.pk, venta.id, AHORA + timedelta(hours=1)) == primera
    assert guardado() == antes


def test_solo_se_anulan_las_ventas_del_evento_y_de_la_cuenta(  # RN-1
    cuenta_a: Cuenta, cuenta_b: Cuenta
) -> None:
    evento, otro = evento_general(cuenta_a), evento_general(cuenta_a)
    ajeno = evento_general(cuenta_b)
    de_otro_evento = vender(cuenta_a, otro, cantidad=1)
    de_otra_cuenta = vender(cuenta_b, ajeno, cantidad=1)
    en_linea = Apartado.objects.create(
        evento=evento,
        tipo="transferencia",
        estado="pagado",
        referencia="K7Q4RT",
        token_privado="token",
        telefono="5512345678",
        nombre="Luz",
        nombre_normalizado="luz",
    )
    antes = guardado()

    for venta_id in (de_otro_evento.id, de_otra_cuenta.id, en_linea.pk, 999_999_999):
        with pytest.raises(VentaNoEncontrada):
            anular_venta(cuenta_a, evento.pk, venta_id, AHORA)
    assert guardado() == antes
    assert listar_ventas(cuenta_a, evento.pk) == []


@pytest.mark.parametrize("evento_id", [None, 999_999_999])
def test_otra_cuenta_no_registra_ni_lista_ni_anula(  # RN-1
    cuenta_a: Cuenta, cuenta_b: Cuenta, evento_id: int | None
) -> None:
    evento = evento_general(cuenta_a)
    venta = vender(cuenta_a, evento, cantidad=1)
    pk = evento_id or evento.pk
    antes = guardado()

    with pytest.raises(EventoNoEncontrado):
        registrar_venta(cuenta_b, pk, pedido(cantidad=1), AHORA)
    with pytest.raises(EventoNoEncontrado):
        anular_venta(cuenta_b, pk, venta.id, AHORA)
    with pytest.raises(EventoNoEncontrado):
        listar_ventas(cuenta_b, pk)
    assert guardado() == antes


# --- Listar ----------------------------------------------------------------------------------------


def test_el_listado_trae_las_vigentes_de_la_mas_reciente_a_la_mas_antigua(  # RN-26
    cuenta_a: Cuenta,
) -> None:
    evento = evento_general(cuenta_a, cupo=10)
    antigua = vender(cuenta_a, evento, ahora=AHORA - timedelta(hours=1), cantidad=1)
    anulada = vender(cuenta_a, evento, cantidad=1)
    primera = vender(cuenta_a, evento, cantidad=1)
    segunda = vender(cuenta_a, evento, cantidad=2)  # mismo instante que `primera`
    anular_venta(cuenta_a, evento.pk, anulada.id, AHORA)

    assert listar_ventas(cuenta_a, evento.pk) == [segunda, primera, antigua]


# --- Referencia e historial ------------------------------------------------------------------------


def test_la_referencia_usa_el_alfabeto_sin_confundibles(cuenta_a: Cuenta) -> None:  # RN-19
    referencia = vender(cuenta_a, evento_general(cuenta_a), cantidad=1).referencia

    assert len(referencia) == 6
    assert set(referencia) <= set(ALFABETO)


def test_si_la_referencia_choca_se_genera_otra(  # RN-19
    cuenta_a: Cuenta, monkeypatch: pytest.MonkeyPatch
) -> None:
    evento = evento_general(cuenta_a)
    codigos = iter(["AAAAAA", "AAAAAA", "AAAAAA", "BBBBBB"])
    monkeypatch.setattr(casos, "generar_codigo", lambda: next(codigos))
    vender(cuenta_a, evento, cantidad=1)

    assert vender(cuenta_a, evento, cantidad=1).referencia == "BBBBBB"
    assert Asignacion.objects.count() == 2


def test_tras_cinco_choques_de_referencia_falla_sin_guardar(  # RN-19
    cuenta_a: Cuenta, monkeypatch: pytest.MonkeyPatch
) -> None:
    evento = evento_general(cuenta_a)
    monkeypatch.setattr(casos, "generar_codigo", lambda: "AAAAAA")
    vender(cuenta_a, evento, cantidad=1)
    antes = guardado()

    with pytest.raises(IntegrityError, match="apartado_referencia_unica"):
        registrar_venta(cuenta_a, evento.pk, pedido(cantidad=1), AHORA)

    assert guardado() == antes


def test_historial_de_una_venta_numerada(cuenta_a: Cuenta) -> None:  # RN-31
    evento = evento_numerado(cuenta_a)
    lugares = ids(evento)
    venta = vender(cuenta_a, evento, telefono="5512345678", lugares=[lugares["A2"], lugares["A1"]])

    anular_venta(cuenta_a, evento.pk, venta.id, AHORA + timedelta(hours=1))

    datos = {"tipo": "efectivo", "total": "350.00", "lugares": ["A1", "A2"]}
    assert historial(evento) == [
        ("apartado", "creado", "organizadora", venta.id, datos),
        ("apartado", "anulado", "organizadora", venta.id, datos),
    ]
    registros = RegistroHistorial.objects.order_by("id")
    assert [(r.cuenta_id, r.ocurrido_en) for r in registros] == [
        (cuenta_a.pk, AHORA),
        (cuenta_a.pk, AHORA + timedelta(hours=1)),
    ]


def test_historial_de_una_venta_general(cuenta_a: Cuenta) -> None:  # RN-31
    evento = evento_general(cuenta_a)
    venta = vender(cuenta_a, evento, tipo=Tipo.CORTESIA, cantidad=2)

    anular_venta(cuenta_a, evento.pk, venta.id, AHORA)

    datos = {"tipo": "cortesia", "total": "0.00", "cantidad": 2}
    assert [(accion, d) for _, accion, _, _, d in historial(evento)] == [
        ("creado", datos),
        ("anulado", datos),
    ]


# --- Consultas fijas -------------------------------------------------------------------------------


def test_listar_y_registrar_no_consultan_mas_por_haber_mas(cuenta_a: Cuenta) -> None:  # RNF-7
    consultas = []
    for cupo in (5, 500):
        evento = evento_general(cuenta_a, cupo=cupo)
        vender(cuenta_a, evento, cantidad=1)
        vender(cuenta_a, evento, cantidad=cupo - 3)
        with CaptureQueriesContext(connection) as al_registrar:
            vender(cuenta_a, evento, cantidad=1)
        with CaptureQueriesContext(connection) as al_listar:
            ventas = listar_ventas(cuenta_a, evento.pk)
        assert sum(v.cantidad for v in ventas) == cupo - 1
        consultas.append((len(al_registrar), len(al_listar)))

    assert consultas[0] == consultas[1]
