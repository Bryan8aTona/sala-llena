"""Caso de uso de duplicar un evento (RN-1, RN-6, RN-7, RN-31, RNF-7)."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.db import connection, models
from django.test.utils import CaptureQueriesContext

from sala_llena.aplicacion import gastos as casos_de_gastos
from sala_llena.aplicacion.cobro import guardar_datos_cobro
from sala_llena.aplicacion.duplicar import duplicar_evento
from sala_llena.aplicacion.eventos import (
    EventoNoEncontrado,
    crear_evento,
    editar_evento,
    listar_eventos,
    pausar_evento,
    publicar_evento,
)
from sala_llena.aplicacion.gastos import agregar_gasto, anular_gasto, editar_gasto, listar_gastos
from sala_llena.aplicacion.lugares import (
    PedidoGeneral,
    PedidoNumerada,
    configurar_lugares,
    obtener_lugares,
)
from sala_llena.aplicacion.ventas import PedidoVenta, registrar_venta
from sala_llena.datos.apartados import Apartado, Asignacion
from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento
from sala_llena.datos.gastos import Gasto
from sala_llena.datos.historial import RegistroHistorial
from sala_llena.datos.lugares import Lugar
from sala_llena.dominio.apartados import Tipo
from sala_llena.dominio.lugares import LugarPedido, Modalidad

pytestmark = pytest.mark.django_db

AHORA = datetime(2027, 3, 1, 12, 0, tzinfo=UTC)

# La tabla «Qué se copia» de la spec 0008: cada campo está en una de las dos columnas.
COPIADOS: dict[type[models.Model], set[str]] = {
    Evento: {
        "cuenta",
        "nombre",
        "descripcion",
        "modalidad",
        "filas",
        "columnas",
        "precio_base",
        "max_por_apartado",
        "vigencia_horas",
        "prorroga_horas",
        "pregunta_nota",
    },
    Lugar: {"etiqueta", "etiqueta_normalizada", "fila", "columna", "precio"},
    Gasto: {"concepto", "monto"},
}
NO_COPIADOS: dict[type[models.Model], set[str]] = {
    Evento: {"id", "slug_publico", "estado", "inicio", "cierre_apartados", "creado_en"},
    Lugar: {"id", "evento", "activo"},
    Gasto: {"id", "evento", "anulado", "clave_intento"},
}


def evento_de(cuenta: Cuenta, **datos: Any) -> Evento:
    datos = {"nombre": "Función de marzo", "precio_base": Decimal("150.00"), **datos}
    return crear_evento(cuenta, **datos)


def lugar_en(etiqueta: str, fila: int, columna: int, precio: str | None = None) -> LugarPedido:
    return LugarPedido(None, fila, columna, etiqueta, None if precio is None else Decimal(precio))


def numerada(cuenta: Cuenta, evento: Evento, *pedidos: LugarPedido) -> None:
    configurar_lugares(cuenta, evento.pk, PedidoNumerada(2, 4, list(pedidos)), AHORA)


def general(cuenta: Cuenta, evento: Evento, cupo: int) -> None:
    configurar_lugares(cuenta, evento.pk, PedidoGeneral(cupo), AHORA)


def gasto(cuenta: Cuenta, evento: Evento, concepto: str = "Renta", monto: str = "5000") -> Gasto:
    nuevo, _ = agregar_gasto(cuenta, evento.pk, uuid.uuid4(), concepto, Decimal(monto), AHORA)
    return nuevo


def duplicar(cuenta: Cuenta, evento: Evento) -> Evento:
    return duplicar_evento(cuenta, evento.pk, AHORA)


def filas_de(modelo: type[models.Model], **filtro: Any) -> list[dict[str, Any]]:
    return list(modelo._default_manager.filter(**filtro).order_by("id").values())


def lugares_de(evento: Evento) -> list[tuple[Any, ...]]:
    """Los lugares activos, sin lo que cada copia tiene de propio."""
    return list(
        Lugar.objects.filter(evento=evento)
        .activos()
        .order_by("id")
        .values_list("etiqueta", "etiqueta_normalizada", "fila", "columna", "precio")
    )


def gastos_de(evento: Evento) -> list[tuple[str, str]]:
    return [
        (x.concepto, str(x.monto))
        for x in Gasto.objects.filter(evento=evento).vigentes().order_by("id")
    ]


def todo(evento: Evento) -> list[list[dict[str, Any]]]:
    """Todo lo guardado de un evento, en todas las tablas, para comprobar que nada cambió."""
    return [
        filas_de(Evento, pk=evento.pk),
        filas_de(Lugar, evento=evento),
        filas_de(Gasto, evento=evento),
        filas_de(Apartado, evento=evento),
        filas_de(Asignacion, apartado__evento=evento),
        filas_de(RegistroHistorial, evento=evento),
    ]


def original_completo(cuenta: Cuenta) -> Evento:
    """Publicado, con todos los campos distintos a los de defecto, lugares y gastos."""
    evento = evento_de(
        cuenta,
        descripcion="Trae tu cojín.",
        inicio=datetime(2099, 3, 15, 20, 0, tzinfo=UTC),
        cierre_apartados=datetime(2099, 3, 15, 18, 0, tzinfo=UTC),
        precio_base=Decimal("175.50"),
        max_por_apartado=3,
        vigencia_horas=12,
        prorroga_horas=36,
        pregunta_nota="¿Quién te invitó?",
    )
    numerada(cuenta, evento, lugar_en("A1", 0, 0), lugar_en("VIP 1", 1, 2, "300.00"))
    gasto(cuenta, evento, "Renta", "5000")
    gasto(cuenta, evento, "Sonido", "800.50")
    guardar_datos_cobro(
        cuenta,
        banco="BBVA",
        titular="Ana",
        cuenta_o_clabe="032180000118359719",
        instrucciones="",
    )
    publicar_evento(cuenta, evento.pk)
    evento.refresh_from_db()
    return evento


@pytest.mark.parametrize("modelo", [Evento, Lugar, Gasto])
def test_cada_campo_tiene_decidido_si_se_copia(modelo: type[models.Model]) -> None:  # RN-6
    """Un campo nuevo hace fallar esta prueba hasta decidir si se copia (spec 0008)."""
    campos = {campo.name for campo in modelo._meta.concrete_fields}

    assert COPIADOS[modelo].isdisjoint(NO_COPIADOS[modelo])
    assert COPIADOS[modelo] | NO_COPIADOS[modelo] == campos


def test_copia_la_configuracion_y_nace_en_borrador_sin_fechas(cuenta_a: Cuenta) -> None:  # RN-6
    original = original_completo(cuenta_a)

    nuevo = duplicar(cuenta_a, original)

    nuevo.refresh_from_db()
    for campo in COPIADOS[Evento]:
        assert getattr(nuevo, campo) == getattr(original, campo), campo
    assert nuevo.pk != original.pk
    assert nuevo.estado == "borrador"
    assert (nuevo.inicio, nuevo.cierre_apartados) == (None, None)
    assert nuevo.slug_publico != original.slug_publico
    assert nuevo.slug_publico.startswith("funcion-de-marzo-")
    assert nuevo.creado_en > original.creado_en
    assert nuevo in listar_eventos(cuenta_a, AHORA)


def test_copia_la_cuadricula_con_pasillos_y_precios_propios(cuenta_a: Cuenta) -> None:  # RN-6
    original = evento_de(cuenta_a)
    numerada(
        cuenta_a,
        original,
        lugar_en("B2", 1, 3),
        lugar_en("A1", 0, 0, "200.00"),
        lugar_en("Ñ 3", 0, 2),
    )

    nuevo = duplicar(cuenta_a, original)

    assert lugares_de(nuevo) == lugares_de(original)
    assert (nuevo.modalidad, nuevo.filas, nuevo.columnas) == (Modalidad.NUMERADA, 2, 4)
    assert not set(Lugar.objects.filter(evento=nuevo).values_list("id", flat=True)) & set(
        Lugar.objects.filter(evento=original).values_list("id", flat=True)
    )
    assert all(x.activo for x in Lugar.objects.filter(evento=nuevo))


def test_copia_el_cupo_con_huecos_en_las_etiquetas(cuenta_a: Cuenta) -> None:  # RN-6
    original = evento_de(cuenta_a)
    general(cuenta_a, original, 5)
    Lugar.objects.filter(evento=original, etiqueta__in=["2", "4"]).update(activo=False)

    nuevo = duplicar(cuenta_a, original)

    assert [x[0] for x in lugares_de(nuevo)] == ["1", "3", "5"]
    assert obtener_lugares(cuenta_a, nuevo.pk, AHORA).cupo == 3


def test_un_evento_sin_lugares_configurados_se_duplica_sin_ellos(cuenta_a: Cuenta) -> None:  # RN-6
    nuevo = duplicar(cuenta_a, evento_de(cuenta_a))

    assert (nuevo.modalidad, nuevo.filas, nuevo.columnas) == (None, None, None)
    assert not Lugar.objects.filter(evento=nuevo).exists()


def test_una_cuadricula_sin_lugares_se_copia(cuenta_a: Cuenta) -> None:  # RN-6
    original = evento_de(cuenta_a)
    numerada(cuenta_a, original)

    nuevo = duplicar(cuenta_a, original)

    assert (nuevo.modalidad, nuevo.filas, nuevo.columnas) == (Modalidad.NUMERADA, 2, 4)
    assert lugares_de(nuevo) == []


def test_no_copia_lugares_inactivos_ni_gastos_anulados(cuenta_a: Cuenta) -> None:  # RN-6, RN-7
    original = evento_de(cuenta_a)
    numerada(cuenta_a, original, lugar_en("A1", 0, 0), lugar_en("A2", 0, 1))
    a1 = Lugar.objects.get(evento=original, etiqueta="A1")
    configurar_lugares(
        cuenta_a,
        original.pk,
        PedidoNumerada(2, 4, [LugarPedido(a1.pk, 0, 0, "A1", None)]),
        AHORA,
    )
    gasto(cuenta_a, original, "Renta", "5000")
    anular_gasto(cuenta_a, original.pk, gasto(cuenta_a, original, "Sonido", "800").pk, AHORA)

    nuevo = duplicar(cuenta_a, original)

    assert [x["etiqueta"] for x in filas_de(Lugar, evento=nuevo)] == ["A1"]
    assert [x["concepto"] for x in filas_de(Gasto, evento=nuevo)] == ["Renta"]
    assert str(listar_gastos(cuenta_a, nuevo.pk).total) == "5000.00"


def test_sin_gastos_el_duplicado_tampoco_tiene(cuenta_a: Cuenta) -> None:  # RN-7
    nuevo = duplicar(cuenta_a, evento_de(cuenta_a))

    assert not Gasto.objects.filter(evento=nuevo).exists()
    assert not RegistroHistorial.objects.filter(evento=nuevo).exists()


def test_no_copia_ventas_apartados_ni_llegadas(cuenta_a: Cuenta) -> None:  # RN-6
    original = evento_de(cuenta_a)
    numerada(cuenta_a, original, *[lugar_en(f"A{i + 1}", 0, i) for i in range(3)])
    a1, a2, _ = Lugar.objects.filter(evento=original).order_by("columna")
    pedido = PedidoVenta(uuid.uuid4(), Tipo.EFECTIVO, "Luz", lugares=[a1.pk])
    registrar_venta(cuenta_a, original.pk, pedido, AHORA)
    Asignacion.objects.filter(lugar=a1).update(llegada_en=AHORA)
    apartado = Apartado.objects.create(
        evento=original,
        tipo="transferencia",
        estado="pendiente",
        referencia="ABC234",
        token_privado=uuid.uuid4().hex,
        telefono="5512345678",
        nombre="Sol",
        nombre_normalizado="sol",
        vence_en=AHORA + timedelta(hours=1),
    )
    Asignacion.objects.create(apartado=apartado, lugar=a2, precio=Decimal("150.00"))
    gasto(cuenta_a, original)
    antes = todo(original)

    nuevo = duplicar(cuenta_a, original)

    estado = obtener_lugares(cuenta_a, nuevo.pk, AHORA)
    assert [x.ocupado for x in estado.lugares] == [False, False, False]
    assert estado.modalidad_editable
    assert not Apartado.objects.filter(evento=nuevo).exists()
    assert not Asignacion.objects.filter(apartado__evento=nuevo).exists()
    assert todo(original) == antes


def test_los_gastos_y_lugares_de_la_copia_son_independientes(
    cuenta_a: Cuenta,
) -> None:  # RN-6, RN-7
    original = evento_de(cuenta_a)
    numerada(cuenta_a, original, lugar_en("A1", 0, 0))
    renta = gasto(cuenta_a, original, "Renta", "5000")
    sonido = gasto(cuenta_a, original, "Sonido", "800")
    nuevo = duplicar(cuenta_a, original)
    copia_de_renta, copia_de_sonido = Gasto.objects.filter(evento=nuevo).order_by("id")

    editar_gasto(cuenta_a, nuevo.pk, copia_de_renta.pk, {"monto": Decimal("6000")}, AHORA)
    anular_gasto(cuenta_a, nuevo.pk, copia_de_sonido.pk, AHORA)
    numerada(cuenta_a, nuevo, lugar_en("Z9", 1, 1))

    assert gastos_de(original) == [("Renta", "5000.00"), ("Sonido", "800.00")]
    assert [x[0] for x in lugares_de(original)] == ["A1"]

    editar_gasto(cuenta_a, original.pk, renta.pk, {"concepto": "Sala"}, AHORA)
    anular_gasto(cuenta_a, original.pk, sonido.pk, AHORA)
    numerada(cuenta_a, original, lugar_en("B1", 1, 0))

    assert gastos_de(nuevo) == [("Renta", "6000.00")]
    assert [x[0] for x in lugares_de(nuevo)] == ["Z9"]


def test_editar_el_original_no_cambia_el_duplicado(cuenta_a: Cuenta) -> None:  # RN-6
    original = evento_de(cuenta_a)
    nuevo = duplicar(cuenta_a, original)

    editar_evento(cuenta_a, original.pk, {"nombre": "Otra", "precio_base": Decimal("1.00")})

    nuevo.refresh_from_db()
    assert (nuevo.nombre, str(nuevo.precio_base)) == ("Función de marzo", "150.00")


@pytest.mark.parametrize("estado", ["borrador", "publicado", "pausado", "pasado"])
def test_se_duplica_en_cualquier_estado(cuenta_a: Cuenta, estado: str) -> None:  # RN-6
    original = original_completo(cuenta_a)
    if estado == "borrador":
        Evento.objects.filter(pk=original.pk).update(estado="borrador")
    elif estado == "pausado":
        pausar_evento(cuenta_a, original.pk)
    elif estado == "pasado":
        Evento.objects.filter(pk=original.pk).update(
            inicio=datetime(2020, 1, 1, tzinfo=UTC), cierre_apartados=None
        )

    nuevo = duplicar(cuenta_a, original)
    otro = duplicar(cuenta_a, nuevo)

    assert (nuevo.estado, otro.estado) == ("borrador", "borrador")
    assert lugares_de(otro) == lugares_de(original)
    assert gastos_de(otro) == gastos_de(original)


def test_cada_gasto_copiado_queda_en_el_historial_del_nuevo(cuenta_a: Cuenta) -> None:  # RN-31
    original = evento_de(cuenta_a)
    gasto(cuenta_a, original, "Renta", "5000")
    gasto(cuenta_a, original, "Sonido", "800.5")
    antes = filas_de(RegistroHistorial)

    nuevo = duplicar(cuenta_a, original)

    copias = Gasto.objects.filter(evento=nuevo).order_by("id")
    registros = RegistroHistorial.objects.exclude(pk__in=[x["id"] for x in antes]).order_by("id")
    assert [
        (
            r.evento_id,
            r.cuenta_id,
            r.entidad,
            r.accion,
            r.actor,
            r.entidad_id,
            r.datos,
            r.ocurrido_en,
        )
        for r in registros
    ] == [
        (
            nuevo.pk,
            cuenta_a.pk,
            "gasto",
            "creado",
            "organizadora",
            copia.pk,
            {"concepto": copia.concepto, "monto": f"{copia.monto:.2f}"},
            AHORA,
        )
        for copia in copias
    ]
    assert [x.clave_intento for x in copias] == [None, None]


def test_el_evento_de_otra_cuenta_no_se_duplica(cuenta_a: Cuenta, cuenta_b: Cuenta) -> None:  # RN-1
    original = original_completo(cuenta_a)
    antes = todo(original), Evento.objects.count()

    with pytest.raises(EventoNoEncontrado):
        duplicar_evento(cuenta_b, original.pk, AHORA)

    assert (todo(original), Evento.objects.count()) == antes


def test_si_falla_la_copia_de_gastos_no_queda_nada(  # RN-6
    cuenta_a: Cuenta, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = original_completo(cuenta_a)
    antes = Evento.objects.count(), Lugar.objects.count(), Gasto.objects.count()

    def fallar(*args: Any) -> None:
        raise RuntimeError("sin historial")

    monkeypatch.setattr(casos_de_gastos, "registrar_en_historial", fallar)

    with pytest.raises(RuntimeError):
        duplicar(cuenta_a, original)

    assert (Evento.objects.count(), Lugar.objects.count(), Gasto.objects.count()) == antes


def test_las_consultas_no_crecen_con_los_lugares_ni_los_gastos(cuenta_a: Cuenta) -> None:  # RNF-7
    def consultas(lugares: int, gastos: int) -> int:
        original = evento_de(cuenta_a)
        general(cuenta_a, original, lugares)
        for numero in range(gastos):
            gasto(cuenta_a, original, f"Gasto {numero}", "1")
        with CaptureQueriesContext(connection) as capturadas:
            nuevo = duplicar(cuenta_a, original)
        assert len(lugares_de(nuevo)) == lugares
        assert len(gastos_de(nuevo)) == gastos
        return len(capturadas)

    assert consultas(1, 1) == consultas(500, 50)
