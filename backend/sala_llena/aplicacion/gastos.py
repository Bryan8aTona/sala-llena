"""Casos de uso de gastos: agregar, editar, anular, listar y copiar (RN-1, RN-6, RN-7, RN-31).

No revisan el estado del evento ni sus fechas: hay gastos antes de publicar y después de la
función. Tampoco vencen apartados: un gasto no toca la ocupación (ADR 0004). Toda consulta pasa
por `de_cuenta` (ADR 0008).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from sala_llena.aplicacion.eventos import evento_bloqueado, obtener_evento
from sala_llena.aplicacion.historial import Cambio, registrar_en_historial
from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento
from sala_llena.datos.gastos import Gasto, GastoQuerySet
from sala_llena.dominio.gastos import total_de_gastos, validar_gasto
from sala_llena.dominio.historial import AccionHistorial, Actor, Entidad

_CENTAVO = Decimal("0.01")
MENSAJE_ANULADO = "Este gasto está anulado y ya no se puede editar."
MENSAJE_OTROS_DATOS = "Este gasto ya se registró con otros datos."


class GastoNoEncontrado(Exception):
    """No hay un gasto con ese id en el evento (o es de otra cuenta)."""


class GastoEnConflicto(Exception):
    """Lo pedido choca con el gasto como está guardado. Lo lleva, para que la pantalla lo
    muestre."""

    mensaje: str

    def __init__(self, gasto: Gasto) -> None:
        super().__init__(self.mensaje)
        self.gasto = gasto


class GastoAnulado(GastoEnConflicto):
    """Se anuló: responder que se editó haría creer que vuelve a sumar."""

    mensaje = MENSAJE_ANULADO


class GastoYaRegistrado(GastoEnConflicto):
    """La clave ya es de un gasto con otros datos."""

    mensaje = MENSAJE_OTROS_DATOS


@dataclass(frozen=True)
class ListaDeGastos:
    gastos: list[Gasto]
    total: Decimal


def agregar_gasto(
    cuenta: Cuenta,
    evento_id: int,
    clave: UUID,
    concepto: str,
    monto: Decimal,
    ahora: datetime | None = None,
) -> tuple[Gasto, bool]:
    """Agrega el gasto y devuelve si se creó ahora: con una `clave` ya usada en el evento devuelve
    el de entonces, aunque esté anulado.

    Lanza `EventoNoEncontrado`, `GastoInvalido` o `GastoYaRegistrado`."""
    with transaction.atomic():
        evento = evento_bloqueado(cuenta, evento_id)
        concepto = validar_gasto(concepto, monto)
        monto = monto.quantize(_CENTAVO)
        previo = _del_evento(cuenta, evento).filter(clave_intento=clave).first()
        if previo is not None:
            if (previo.concepto, previo.monto) != (concepto, monto):
                raise GastoYaRegistrado(previo)
            return previo, False
        gasto = Gasto.objects.create(
            evento=evento, concepto=concepto, monto=monto, clave_intento=clave
        )
        _anotar(evento, gasto, AccionHistorial.CREADO, ahora, _datos(concepto, monto))
        return gasto, True


def editar_gasto(
    cuenta: Cuenta,
    evento_id: int,
    gasto_id: int,
    cambios: Mapping[str, Any],
    ahora: datetime | None = None,
) -> Gasto:
    """Cambia `concepto` o `monto` (lo demás se ignora). Sin diferencias no escribe nada.

    Lanza `EventoNoEncontrado`, `GastoNoEncontrado`, `GastoAnulado` o `GastoInvalido`."""
    with transaction.atomic():
        evento = evento_bloqueado(cuenta, evento_id)
        gasto = _gasto(cuenta, evento, gasto_id)
        if gasto.anulado:
            raise GastoAnulado(gasto)
        monto: Decimal = cambios.get("monto", gasto.monto)
        concepto = validar_gasto(cambios.get("concepto", gasto.concepto), monto)
        monto = monto.quantize(_CENTAVO)
        nuevos = _datos(concepto, monto)
        anteriores = _datos(gasto.concepto, gasto.monto)
        distintos = [campo for campo, valor in nuevos.items() if valor != anteriores[campo]]
        if distintos:
            gasto.concepto = concepto
            gasto.monto = monto
            gasto.save(update_fields=distintos)
            datos = {
                "anterior": {campo: anteriores[campo] for campo in distintos},
                "nuevo": {campo: nuevos[campo] for campo in distintos},
            }
            _anotar(evento, gasto, AccionHistorial.EDITADO, ahora, datos)
        return gasto


def anular_gasto(
    cuenta: Cuenta, evento_id: int, gasto_id: int, ahora: datetime | None = None
) -> Gasto:
    """Deja de sumar sin borrarse (RN-7, RN-31). Anular un anulado no cambia nada.

    Lanza `EventoNoEncontrado` o `GastoNoEncontrado`."""
    with transaction.atomic():
        evento = evento_bloqueado(cuenta, evento_id)
        gasto = _gasto(cuenta, evento, gasto_id)
        if not gasto.anulado:
            gasto.anulado = True
            gasto.save(update_fields=["anulado"])
            datos = _datos(gasto.concepto, gasto.monto)
            _anotar(evento, gasto, AccionHistorial.ANULADO, ahora, datos)
        return gasto


def listar_gastos(cuenta: Cuenta, evento_id: int) -> ListaDeGastos:
    """Los vigentes, el más reciente primero, y su suma. Consultas fijas (RNF-7)."""
    evento = obtener_evento(cuenta, evento_id)
    gastos = list(_del_evento(cuenta, evento).vigentes().order_by("-id"))
    return ListaDeGastos(gastos, total_de_gastos(x.monto for x in gastos))


def copiar_gastos(cuenta: Cuenta, origen: Evento, destino: Evento, ahora: datetime) -> None:
    """RN-6, RN-7: los gastos vigentes de `origen`, en filas nuevas de `destino` y sin clave de
    intento. Cada copia queda en el historial de `destino` como `creado` (RN-31). Va dentro de la
    transacción que bloqueó a `origen` (ADR 0004)."""
    copias = Gasto.objects.bulk_create(
        Gasto(evento=destino, concepto=gasto.concepto, monto=gasto.monto)
        for gasto in _del_evento(cuenta, origen).vigentes().order_by("id")
    )
    registrar_en_historial(
        destino,
        [
            Cambio(
                Entidad.GASTO,
                copia.pk,
                AccionHistorial.CREADO,
                Actor.ORGANIZADORA,
                ahora,
                _datos(copia.concepto, copia.monto),
            )
            for copia in copias
        ],
    )


def _del_evento(cuenta: Cuenta, evento: Evento) -> GastoQuerySet:
    return Gasto.objects.de_cuenta(cuenta).filter(evento=evento)


def _gasto(cuenta: Cuenta, evento: Evento, gasto_id: int) -> Gasto:
    gasto = _del_evento(cuenta, evento).filter(pk=gasto_id).first()
    if gasto is None:
        raise GastoNoEncontrado
    return gasto


def _datos(concepto: str, monto: Decimal) -> dict[str, str]:
    """Como van al historial: el monto es texto con dos cifras, nunca un número (RNF-8)."""
    return {"concepto": concepto, "monto": f"{monto:.2f}"}


def _anotar(
    evento: Evento,
    gasto: Gasto,
    accion: AccionHistorial,
    ahora: datetime | None,
    datos: dict[str, Any],
) -> None:
    cuando = ahora or timezone.now()  # tras esperar el turno del evento
    registrar_en_historial(
        evento, [Cambio(Entidad.GASTO, gasto.pk, accion, Actor.ORGANIZADORA, cuando, datos)]
    )
