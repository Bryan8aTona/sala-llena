"""Apartados en línea y ventas manuales: una sola entidad (ADR 0006; RN-22, RN-26)."""

from enum import StrEnum


class Tipo(StrEnum):
    """`transferencia` es el apartado en línea; las otras dos son ventas manuales (RN-26)."""

    TRANSFERENCIA = "transferencia"
    EFECTIVO = "efectivo"
    CORTESIA = "cortesia"


class EstadoApartado(StrEnum):
    """Estados del glosario de requerimientos. Una venta manual nace `pagado` y anularla la pasa
    a `cancelado` (RN-26)."""

    PENDIENTE = "pendiente"
    AVISADO = "avisado"
    PAGADO = "pagado"
    VENCIDO = "vencido"
    CANCELADO = "cancelado"


class CanceladoPor(StrEnum):
    ORGANIZADORA = "organizadora"
    COMPRADOR = "comprador"


TIPOS_DE_VENTA = (Tipo.EFECTIVO, Tipo.CORTESIA)
# Los únicos estados que vencen (RN-20, RN-21).
SIN_PAGAR = (EstadoApartado.PENDIENTE, EstadoApartado.AVISADO)
