"""Gastos de un evento: concepto, monto y total (RN-7, RNF-8)."""

from collections.abc import Iterable
from decimal import Decimal

CONCEPTO_MAX = 120
_MONTO_MAX = Decimal("99999999.99")
_CERO = Decimal("0.00")

MENSAJE_CONCEPTO = "Escribe el concepto del gasto."
MENSAJE_CONCEPTO_LARGO = f"El concepto puede tener hasta {CONCEPTO_MAX} caracteres."
MENSAJE_MONTO = "Escribe un monto válido, por ejemplo 1500.00."
MENSAJE_MONTO_CERO = "El monto debe ser mayor que cero."
MENSAJE_DECIMALES = "Usa como máximo dos decimales."
MENSAJE_MONTO_ALTO = "El monto es demasiado alto."


class GastoInvalido(Exception):
    """El gasto rompe una regla. `errores` tiene la forma del 400: campo → mensajes."""

    def __init__(self, errores: dict[str, list[str]]) -> None:
        super().__init__(errores)
        self.errores = errores


def error_de_monto(monto: Decimal) -> str | None:
    """RN-7: mayor que cero, hasta 99,999,999.99 y con dos decimales como máximo; no se
    redondea (RNF-8)."""
    exponente = monto.as_tuple().exponent
    if not isinstance(exponente, int):  # NaN e infinito
        return MENSAJE_MONTO
    if monto <= 0:
        return MENSAJE_MONTO_CERO
    if exponente < -2:
        return MENSAJE_DECIMALES
    if monto > _MONTO_MAX:
        return MENSAJE_MONTO_ALTO
    return None


def validar_gasto(concepto: str, monto: Decimal) -> str:
    """El concepto sin espacios alrededor, o `GastoInvalido` con todos los errores (RN-7)."""
    concepto = concepto.strip()
    errores: dict[str, list[str]] = {}
    if not concepto:
        errores["concepto"] = [MENSAJE_CONCEPTO]
    elif len(concepto) > CONCEPTO_MAX:
        errores["concepto"] = [MENSAJE_CONCEPTO_LARGO]
    mensaje = error_de_monto(monto)
    if mensaje:
        errores["monto"] = [mensaje]
    if errores:
        raise GastoInvalido(errores)
    return concepto


def total_de_gastos(montos: Iterable[Decimal]) -> Decimal:
    """La suma exacta de los gastos que se le pasen, los vigentes (RN-7)."""
    return sum(montos, _CERO)
