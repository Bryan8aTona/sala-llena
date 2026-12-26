"""Casos de uso de ventas manuales: registrar, anular y listar (RN-1, RN-14, RN-19, RN-26, RN-31).

No revisan el estado del evento ni sus fechas: se vende en borrador, en pausa, después del cierre
y después del inicio. Toda consulta pasa por `de_cuenta` (ADR 0008).

Sin `ahora`, la hora se toma ya con el evento bloqueado; las pruebas la fijan.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db import IntegrityError, transaction
from django.utils import timezone

from sala_llena.aplicacion.eventos import evento_bloqueado, obtener_evento
from sala_llena.aplicacion.historial import Cambio, registrar_en_historial
from sala_llena.aplicacion.vencimientos import vencer_pendientes
from sala_llena.datos.apartados import LUGAR_ACTIVO_UNICO, REFERENCIA_UNICA, Apartado, Asignacion
from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento
from sala_llena.datos.lugares import Lugar
from sala_llena.datos.ocupacion import ocupacion_de
from sala_llena.dominio.apartados import TIPOS_DE_VENTA, CanceladoPor, EstadoApartado, Tipo
from sala_llena.dominio.codigos import generar_codigo
from sala_llena.dominio.historial import AccionHistorial, Actor, Entidad
from sala_llena.dominio.lugares import LugarGuardado, Modalidad
from sala_llena.dominio.telefono import MENSAJE_TELEFONO, TelefonoInvalido, normalizar_telefono
from sala_llena.dominio.texto import normalizar_texto
from sala_llena.dominio.ventas import (
    MENSAJE_OTROS_DATOS,
    MENSAJE_SIN_LUGARES,
    MENSAJE_TIPO,
    MENSAJE_YA_NO_LIBRE,
    VentaEnConflicto,
    VentaInvalida,
    elegir_generales,
    elegir_numerados,
    precio_de_venta,
)

INTENTOS_DE_REFERENCIA = 5
MENSAJE_NOMBRE = "Escribe el nombre de la persona."


class VentaNoEncontrada(Exception):
    """No hay una venta con ese id en el evento (o es de otra cuenta, o es un apartado en línea)."""


class VentaYaRegistrada(VentaEnConflicto):
    """La clave ya es de una venta con otros datos. Lleva esa venta (vigente o anulada), para que
    la pantalla la muestre en vez de registrar otra."""

    def __init__(self, venta: "Venta") -> None:
        super().__init__(MENSAJE_OTROS_DATOS)
        self.venta = venta


@dataclass(frozen=True)
class PedidoVenta:
    """`lugares` es de la modalidad numerada y `cantidad` de la general; la otra se ignora porque
    la modalidad la decide el evento. `clave` identifica el intento: repetirlo no vende dos veces."""

    clave: UUID
    tipo: Tipo
    nombre: str
    telefono: str | None = None
    lugares: Sequence[int] | None = None
    cantidad: int | None = None


@dataclass(frozen=True)
class LugarVendido:
    id: int
    etiqueta: str
    precio: Decimal


@dataclass(frozen=True)
class Venta:
    """Lo que ve la persona organizadora. En entrada general los lugares internos no salen."""

    id: int
    tipo: str
    estado: str
    referencia: str
    nombre: str
    telefono: str | None
    cantidad: int
    lugares: list[LugarVendido]
    total: Decimal
    creado_en: datetime


def registrar_venta(
    cuenta: Cuenta, evento_id: int, pedido: PedidoVenta, ahora: datetime | None = None
) -> tuple[Venta, bool]:
    """Vende todo lo pedido o nada (RN-14), con el evento bloqueado (ADR 0004). Devuelve la venta
    y si se creó ahora: con una `clave` ya usada en el evento devuelve la de entonces.

    Lanza `EventoNoEncontrado`, `VentaInvalida` o `VentaEnConflicto`."""
    with transaction.atomic():
        evento = evento_bloqueado(cuenta, evento_id)
        ahora = ahora or timezone.now()  # tras esperar el turno: lo vencido entretanto no ocupa
        pedido = _normalizado(pedido)

        # Antes de mirar la ocupación: los lugares de un reintento los ocupa su propia venta.
        previa = (
            Apartado.objects.de_cuenta(cuenta)
            .filter(evento=evento, clave_intento=pedido.clave)
            .first()
        )
        if previa is not None:
            return _repetida(cuenta, evento, previa, pedido), False

        vencer_pendientes(evento, ahora)
        if evento.modalidad is None:
            raise VentaEnConflicto(MENSAJE_SIN_LUGARES)
        numerada = evento.modalidad == Modalidad.NUMERADA
        elegidos = _elegir(cuenta, evento, pedido, ahora)
        vendidos = [
            LugarVendido(
                x.id, x.etiqueta, precio_de_venta(pedido.tipo, x.precio, evento.precio_base)
            )
            for x in elegidos
        ]
        apartado = _crear(evento, pedido, vendidos, ahora)
        venta = _venta(apartado, vendidos, numerada)
        _anotar(evento, venta, AccionHistorial.CREADO, ahora)
        return venta, True


def anular_venta(
    cuenta: Cuenta, evento_id: int, venta_id: int, ahora: datetime | None = None
) -> Venta:
    """Libera los lugares y deja de sumar a lo cobrado, sin borrar nada (RN-26, RN-31). Anular
    una venta ya anulada no cambia nada."""
    with transaction.atomic():
        evento = evento_bloqueado(cuenta, evento_id)
        ahora = ahora or timezone.now()
        vencer_pendientes(evento, ahora)
        apartado = (
            Apartado.objects.de_cuenta(cuenta).filter(evento=evento).ventas().filter(pk=venta_id)
        ).first()
        if apartado is None:
            raise VentaNoEncontrada
        (venta,) = _leer(cuenta, evento, [apartado])
        if apartado.estado != EstadoApartado.PAGADO:
            return venta
        apartado.estado = EstadoApartado.CANCELADO.value
        apartado.cancelado_por = CanceladoPor.ORGANIZADORA.value
        apartado.save(update_fields=["estado", "cancelado_por"])
        Asignacion.objects.de_cuenta(cuenta).filter(apartado=apartado).update(activa=False)
        venta = replace(venta, estado=apartado.estado)
        _anotar(evento, venta, AccionHistorial.ANULADO, ahora)
        return venta


def listar_ventas(cuenta: Cuenta, evento_id: int) -> list[Venta]:
    """Las ventas vigentes, la más reciente primero. Consultas fijas (RNF-7)."""
    evento = obtener_evento(cuenta, evento_id)
    apartados = list(
        Apartado.objects.de_cuenta(cuenta)
        .filter(evento=evento)
        .ventas()
        .vigentes()
        .order_by("-creado_en", "-id")
    )
    return _leer(cuenta, evento, apartados)


def _normalizado(pedido: PedidoVenta) -> PedidoVenta:
    """El pedido como se guarda: nombre sin espacios alrededor y teléfono a 10 dígitos (RN-16)."""
    if pedido.tipo not in TIPOS_DE_VENTA:
        raise VentaInvalida({"tipo": [MENSAJE_TIPO]})
    nombre = pedido.nombre.strip()
    if not nombre:
        raise VentaInvalida({"nombre": [MENSAJE_NOMBRE]})
    telefono = None
    if pedido.telefono and pedido.telefono.strip():
        try:
            telefono = normalizar_telefono(pedido.telefono)
        except TelefonoInvalido as error:
            raise VentaInvalida({"telefono": [MENSAJE_TELEFONO]}) from error
    return replace(pedido, nombre=nombre, telefono=telefono)


def _repetida(cuenta: Cuenta, evento: Evento, previa: Apartado, pedido: PedidoVenta) -> Venta:
    """La venta que ya se registró con esta clave, si es la misma que se pide. Con otros datos se
    rechaza: devolver la vieja ocultaría que el cambio no se guardó."""
    (venta,) = _leer(cuenta, evento, [previa])
    if evento.modalidad == Modalidad.NUMERADA:
        mismos = sorted(pedido.lugares or []) == sorted(x.id for x in venta.lugares)
    else:
        mismos = pedido.cantidad == venta.cantidad
    iguales = (venta.tipo, venta.nombre, venta.telefono) == (
        pedido.tipo,
        pedido.nombre,
        pedido.telefono,
    )
    if not (mismos and iguales):
        raise VentaYaRegistrada(venta)
    return venta


def _elegir(
    cuenta: Cuenta, evento: Evento, pedido: PedidoVenta, ahora: datetime
) -> list[LugarGuardado]:
    """Lee los lugares y su ocupación ya con el evento bloqueado; el dominio decide."""
    activos = [
        LugarGuardado(x.id, x.fila, x.columna, x.etiqueta, x.precio)
        for x in Lugar.objects.de_cuenta(cuenta).filter(evento=evento).activos()
    ]
    ocupados = ocupacion_de(evento, ahora).ocupados
    if evento.modalidad == Modalidad.NUMERADA:
        return elegir_numerados(pedido.lugares, activos, ocupados)
    return elegir_generales(pedido.cantidad, activos, ocupados)


def _crear(
    evento: Evento, pedido: PedidoVenta, vendidos: list[LugarVendido], ahora: datetime
) -> Apartado:
    """El apartado `pagado` y sus asignaciones, juntos. Si la referencia choca, genera otra; tras
    `INTENTOS_DE_REFERENCIA` choques lanza el `IntegrityError` (RN-19)."""
    for intento in range(1, INTENTOS_DE_REFERENCIA + 1):
        try:
            # Un `atomic` anidado: el choque no deja rota la transacción de quien llama.
            with transaction.atomic():
                apartado = Apartado.objects.create(
                    evento=evento,
                    tipo=pedido.tipo.value,
                    estado=EstadoApartado.PAGADO.value,
                    referencia=generar_codigo(),
                    nombre=pedido.nombre,
                    nombre_normalizado=normalizar_texto(pedido.nombre),
                    telefono=pedido.telefono,
                    creado_en=ahora,
                    pagado_en=ahora,
                    clave_intento=pedido.clave,
                )
                Asignacion.objects.bulk_create(
                    Asignacion(apartado=apartado, lugar_id=x.id, precio=x.precio) for x in vendidos
                )
            return apartado
        except IntegrityError as error:
            restriccion = _restriccion(error)
            if restriccion == LUGAR_ACTIVO_UNICO:  # la última defensa (RN-14, ADR 0004)
                raise VentaEnConflicto(MENSAJE_YA_NO_LIBRE) from error
            if restriccion != REFERENCIA_UNICA or intento == INTENTOS_DE_REFERENCIA:
                raise
    raise AssertionError("inalcanzable")  # pragma: no cover


def _restriccion(error: IntegrityError) -> str | None:
    """El nombre de la restricción que rechazó la escritura, según PostgreSQL."""
    diagnostico = getattr(error.__cause__, "diag", None)
    return getattr(diagnostico, "constraint_name", None)


def _leer(cuenta: Cuenta, evento: Evento, apartados: list[Apartado]) -> list[Venta]:
    """Arma las ventas en el orden recibido, con una sola consulta para todos sus lugares."""
    lugares: dict[int, list[LugarVendido]] = {apartado.pk: [] for apartado in apartados}
    asignaciones = (
        Asignacion.objects.de_cuenta(cuenta)
        .filter(apartado__in=apartados)
        .select_related("lugar")
        .order_by("lugar__fila", "lugar__columna", "lugar_id")
    )
    for x in asignaciones:
        lugares[x.apartado_id].append(LugarVendido(x.lugar_id, x.lugar.etiqueta, x.precio))
    numerada = evento.modalidad == Modalidad.NUMERADA
    return [_venta(apartado, lugares[apartado.pk], numerada) for apartado in apartados]


def _venta(apartado: Apartado, lugares: list[LugarVendido], numerada: bool) -> Venta:
    return Venta(
        id=apartado.pk,
        tipo=apartado.tipo,
        estado=apartado.estado,
        referencia=apartado.referencia,
        nombre=apartado.nombre,
        telefono=apartado.telefono,
        cantidad=len(lugares),
        lugares=lugares if numerada else [],
        total=sum((x.precio for x in lugares), Decimal("0.00")),
        creado_en=apartado.creado_en,
    )


def _anotar(evento: Evento, venta: Venta, accion: AccionHistorial, ahora: datetime) -> None:
    """Sin nombre ni teléfono: el historial no se edita (RN-31)."""
    datos: dict[str, Any] = {"tipo": venta.tipo, "total": str(venta.total)}
    if venta.lugares:
        datos["lugares"] = [x.etiqueta for x in venta.lugares]
    else:
        datos["cantidad"] = venta.cantidad
    registrar_en_historial(
        evento, [Cambio(Entidad.APARTADO, venta.id, accion, Actor.ORGANIZADORA, ahora, datos)]
    )
