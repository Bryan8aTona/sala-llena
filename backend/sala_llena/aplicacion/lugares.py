"""Casos de uso de lugares: ver y configurar (RN-8, RN-9, RN-10, RN-11 y RN-12) y copiarlos
al duplicar (RN-6). Toda consulta pasa por `de_cuenta` (ADR 0008)."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from django.db import models, transaction
from django.utils import timezone

from sala_llena.aplicacion.eventos import EventoNoEncontrado, evento_bloqueado
from sala_llena.aplicacion.vencimientos import vencer_pendientes
from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento
from sala_llena.datos.lugares import Lugar
from sala_llena.datos.ocupacion import ocupacion_de
from sala_llena.dominio.eventos import MENSAJE_PUBLICADO_SIN_LUGARES, Estado, exige_requisitos
from sala_llena.dominio.lugares import (
    LugaresInvalidos,
    LugarGuardado,
    LugarPedido,
    Modalidad,
    Plan,
    normalizar_etiqueta,
    planear_general,
    planear_numerada,
)

_LOTE = 500  # filas por `UPDATE` en bloque


@dataclass(frozen=True)
class PedidoNumerada:
    filas: int
    columnas: int
    lugares: list[LugarPedido]


@dataclass(frozen=True)
class PedidoGeneral:
    cupo: int


@dataclass(frozen=True)
class LugarDeEstado:
    id: int
    fila: int | None
    columna: int | None
    etiqueta: str
    precio: Decimal | None
    ocupado: bool


@dataclass(frozen=True)
class EstadoLugares:
    """Lo que ve la persona organizadora. En entrada general los lugares internos no salen."""

    modalidad: Modalidad | None
    modalidad_editable: bool
    filas: int | None
    columnas: int | None
    cupo: int | None
    ocupados: int
    lugares: list[LugarDeEstado]


def obtener_lugares(cuenta: Cuenta, evento_id: int, ahora: datetime) -> EstadoLugares:
    try:
        evento = Evento.objects.de_cuenta(cuenta).get(pk=evento_id)
    except Evento.DoesNotExist as error:
        raise EventoNoEncontrado from error
    return _estado(cuenta, evento, ahora)


def configurar_lugares(
    cuenta: Cuenta,
    evento_id: int,
    pedido: PedidoNumerada | PedidoGeneral,
    ahora: datetime | None = None,
) -> EstadoLugares:
    """Deja los lugares como dice `pedido`, todo o nada. Con el evento bloqueado (ADR 0004), la
    ocupación no cambia entre que se revisa y se escribe. Lanza `LugaresInvalidos`.

    RN-4, RN-9: con el evento publicado o en pausa, una cuadrícula sin lugares se rechaza."""
    with transaction.atomic():
        evento = evento_bloqueado(cuenta, evento_id)
        ahora = ahora or timezone.now()  # tras esperar el turno: lo vencido entretanto no ocupa
        vencer_pendientes(evento, ahora)
        if (
            exige_requisitos(Estado(evento.estado))
            and isinstance(pedido, PedidoNumerada)
            and not pedido.lugares
        ):
            raise LugaresInvalidos({"lugares": [MENSAJE_PUBLICADO_SIN_LUGARES]})
        activos = list(_activos(cuenta, evento))
        ocupacion = ocupacion_de(evento, ahora)
        guardados = [LugarGuardado(x.id, x.fila, x.columna, x.etiqueta, x.precio) for x in activos]
        actual = Modalidad(evento.modalidad) if evento.modalidad else None
        if isinstance(pedido, PedidoNumerada):
            plan = planear_numerada(
                actual, guardados, pedido.filas, pedido.columnas, pedido.lugares, ocupacion
            )
            evento.modalidad = Modalidad.NUMERADA.value
            evento.filas, evento.columnas = pedido.filas, pedido.columnas
        else:
            plan = planear_general(actual, guardados, pedido.cupo, ocupacion)
            evento.modalidad = Modalidad.GENERAL.value
            evento.filas, evento.columnas = None, None
        _aplicar(cuenta, evento, activos, plan)
        evento.save(update_fields=["modalidad", "filas", "columnas"])
        return _estado(cuenta, evento, ahora)


def copiar_lugares(cuenta: Cuenta, origen: Evento, destino: Evento) -> None:
    """RN-6: los lugares activos de `origen`, en filas nuevas de `destino` y en el orden en que se
    crearon. Va dentro de la transacción que bloqueó a `origen` (ADR 0004)."""
    Lugar.objects.bulk_create(
        Lugar(
            evento=destino,
            etiqueta=lugar.etiqueta,
            etiqueta_normalizada=lugar.etiqueta_normalizada,
            fila=lugar.fila,
            columna=lugar.columna,
            precio=lugar.precio,
        )
        for lugar in _activos(cuenta, origen).order_by("id")
    )


def _activos(cuenta: Cuenta, evento: Evento) -> models.QuerySet[Lugar]:
    return (
        Lugar.objects.de_cuenta(cuenta)
        .filter(evento=evento)
        .activos()
        .order_by("fila", "columna", "id")
    )


def _aplicar(cuenta: Cuenta, evento: Evento, activos: list[Lugar], plan: Plan) -> None:
    propios = Lugar.objects.de_cuenta(cuenta).filter(evento=evento)
    propios.filter(pk__in=plan.desactivar).update(activo=False)

    por_id = {lugar.id: lugar for lugar in activos}
    movidos: list[Lugar] = []  # cambian de etiqueta o celda
    revaluados: list[Lugar] = []  # solo cambian de precio
    for pedido in plan.actualizar:
        assert pedido.id is not None
        lugar = por_id[pedido.id]
        cambia = (lugar.etiqueta, lugar.fila, lugar.columna) != (
            pedido.etiqueta,
            pedido.fila,
            pedido.columna,
        )
        (movidos if cambia else revaluados).append(lugar)
        lugar.etiqueta = pedido.etiqueta
        lugar.etiqueta_normalizada = normalizar_etiqueta(pedido.etiqueta)
        lugar.fila, lugar.columna = pedido.fila, pedido.columna
        lugar.precio = pedido.precio
        lugar.activo = True  # los movidos se reactivan con `bulk_update`, ya actualizados
    # Los índices únicos parciales no se pueden diferir: se sacan de ellos antes de actualizarlos,
    # y así dos lugares pueden intercambiar etiqueta o celda.
    propios.filter(pk__in=[lugar.id for lugar in movidos]).update(activo=False)
    Lugar.objects.bulk_update(
        movidos,
        ["etiqueta", "etiqueta_normalizada", "fila", "columna", "precio", "activo"],
        batch_size=_LOTE,
    )
    Lugar.objects.bulk_update(revaluados, ["precio"], batch_size=_LOTE)
    Lugar.objects.bulk_create(
        Lugar(
            evento=evento,
            etiqueta=nuevo.etiqueta,
            etiqueta_normalizada=normalizar_etiqueta(nuevo.etiqueta),
            fila=nuevo.fila,
            columna=nuevo.columna,
            precio=nuevo.precio,
        )
        for nuevo in plan.crear
    )


def _estado(cuenta: Cuenta, evento: Evento, ahora: datetime) -> EstadoLugares:
    """Consultas fijas, sin importar cuántos lugares haya (RNF-7)."""
    activos = list(_activos(cuenta, evento))
    ocupacion = ocupacion_de(evento, ahora)
    modalidad = Modalidad(evento.modalidad) if evento.modalidad else None
    lugares = [
        LugarDeEstado(x.id, x.fila, x.columna, x.etiqueta, x.precio, x.id in ocupacion.ocupados)
        for x in activos
    ]
    return EstadoLugares(
        modalidad=modalidad,
        modalidad_editable=not ocupacion.tiene_apartados,
        filas=evento.filas,
        columnas=evento.columnas,
        cupo=len(activos) if modalidad == Modalidad.GENERAL else None,
        ocupados=sum(1 for lugar in lugares if lugar.ocupado),
        lugares=lugares if modalidad == Modalidad.NUMERADA else [],
    )
