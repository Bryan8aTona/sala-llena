"""Ventas manuales: qué lugares entran y cuánto cuesta cada uno (RN-12, RN-14, RN-26).

La venta se crea completa o no se crea. No aplican el máximo por apartado ni los límites por
teléfono (RN-15, RN-17, RN-18).
"""

from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from sala_llena.dominio.apartados import Tipo
from sala_llena.dominio.lugares import CUPO_MAX, LugarGuardado, enumerar

MENSAJE_TIPO = "Elige el tipo de venta: efectivo o cortesía."
MENSAJE_ELIGE_LUGAR = "Elige al menos un lugar."
MENSAJE_LUGAR_REPETIDO = "Elegiste el mismo lugar dos veces."
MENSAJE_LUGAR_NO_EXISTE = "Un lugar que elegiste ya no existe. Recarga la página."
MENSAJE_CANTIDAD = f"Escribe una cantidad de lugares, de 1 a {CUPO_MAX:,}."
MENSAJE_SIN_LUGARES = "Configura los lugares del evento."
MENSAJE_OTROS_DATOS = "Esta venta ya se registró con otros datos. Revisa la lista de ventas."
MENSAJE_YA_NO_LIBRE = "Un lugar que elegiste ya no está libre. Recarga la página."

_SIN_PRECIO = Decimal("0.00")


class VentaInvalida(Exception):
    """Lo pedido no es válido. `errores` tiene la forma del 400: campo → mensajes."""

    def __init__(self, errores: dict[str, Any]) -> None:
        super().__init__(errores)
        self.errores = errores


class VentaEnConflicto(Exception):
    """Lo pedido está bien, pero choca con el estado actual. `lugares` son los `id` ocupados
    (vacía cuando no aplica)."""

    def __init__(self, mensaje: str, lugares: Sequence[int] = ()) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.lugares = list(lugares)


def elegir_numerados(
    pedidos: Sequence[int] | None, activos: Sequence[LugarGuardado], ocupados: frozenset[int]
) -> list[LugarGuardado]:
    """Los lugares pedidos, por fila y columna. Si alguno está ocupado, falla completa y dice
    cuáles (RN-14)."""
    if not pedidos:
        raise VentaInvalida({"lugares": [MENSAJE_ELIGE_LUGAR]})
    if len(set(pedidos)) != len(pedidos):
        raise VentaInvalida({"lugares": [MENSAJE_LUGAR_REPETIDO]})
    por_id = {lugar.id: lugar for lugar in activos}
    if any(id_ not in por_id for id_ in pedidos):
        raise VentaInvalida({"lugares": [MENSAJE_LUGAR_NO_EXISTE]})
    elegidos = sorted(
        (por_id[id_] for id_ in pedidos), key=lambda x: (x.fila or 0, x.columna or 0, x.id)
    )
    tomados = [lugar for lugar in elegidos if lugar.id in ocupados]
    if tomados:
        cuales = enumerar([lugar.etiqueta for lugar in tomados])
        verbo = "Ya está ocupado" if len(tomados) == 1 else "Ya están ocupados"
        raise VentaEnConflicto(f"{verbo}: {cuales}.", [lugar.id for lugar in tomados])
    return elegidos


def elegir_generales(
    cantidad: int | None, activos: Sequence[LugarGuardado], ocupados: frozenset[int]
) -> list[LugarGuardado]:
    """En entrada general el sistema asigna: los libres de número más bajo (RN-10, RN-26)."""
    if cantidad is None or not 1 <= cantidad <= CUPO_MAX:
        raise VentaInvalida({"cantidad": [MENSAJE_CANTIDAD]})
    libres = sorted(
        (lugar for lugar in activos if lugar.id not in ocupados), key=lambda x: int(x.etiqueta)
    )
    if cantidad > len(libres):
        if not libres:
            raise VentaEnConflicto("Ya no quedan lugares libres.")
        if len(libres) == 1:
            raise VentaEnConflicto("Solo queda 1 lugar libre.")
        raise VentaEnConflicto(f"Solo quedan {len(libres)} lugares libres.")
    return libres[:cantidad]


def precio_de_venta(tipo: Tipo, propio: Decimal | None, base: Decimal) -> Decimal:
    """Efectivo cobra el precio vigente del lugar (el propio o el base); cortesía, $0 (RN-12,
    RN-26)."""
    if tipo == Tipo.CORTESIA:
        return _SIN_PRECIO
    return base if propio is None else propio
