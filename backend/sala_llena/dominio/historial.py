"""Historial de cambios: qué cambió, qué pasó y quién lo hizo (RN-31, ADR 0009)."""

from enum import StrEnum


class Entidad(StrEnum):
    APARTADO = "apartado"
    ASIGNACION = "asignacion"
    GASTO = "gasto"


class AccionHistorial(StrEnum):
    CREADO = "creado"
    AVISADO = "avisado"
    PAGADO = "pagado"
    VENCIDO = "vencido"
    CANCELADO = "cancelado"
    REACTIVADO = "reactivado"
    EDITADO = "editado"
    ANULADO = "anulado"
    LLEGADA_REGISTRADA = "llegada_registrada"
    LLEGADA_DESHECHA = "llegada_deshecha"


class Actor(StrEnum):
    ORGANIZADORA = "organizadora"
    COMPRADOR = "comprador"
    SISTEMA = "sistema"
