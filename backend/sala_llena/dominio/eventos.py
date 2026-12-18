"""Configuración de un evento: RN-4, RN-5, RN-12, RN-15, RN-20 y RN-21."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

MAX_POR_APARTADO_DEFECTO = 6  # RN-15
VIGENCIA_DEFECTO = 24  # RN-20
PRORROGA_DEFECTO = 48  # RN-21
HORAS_MAX = 720  # tope de vigencia y prórroga (RN-20, RN-21)
MAX_POR_APARTADO_TOPE = 100  # RN-15


class Estado(StrEnum):
    """RN-4: todo evento nace en `borrador`."""

    BORRADOR = "borrador"
    PUBLICADO = "publicado"
    PAUSADO = "pausado"


@dataclass(frozen=True)
class ConfiguracionEvento:
    inicio: datetime | None
    cierre_apartados: datetime | None
    precio_base: Decimal
    max_por_apartado: int
    vigencia_horas: int
    prorroga_horas: int


class EventoInvalido(Exception):
    """La configuración rompe una regla. `errores` va de campo a mensaje."""

    def __init__(self, errores: dict[str, str]) -> None:
        super().__init__(errores)
        self.errores = errores


def validar(config: ConfiguracionEvento) -> None:
    """Junta todos los errores y lanza `EventoInvalido` si hay alguno.

    - RN-12: el precio base no es negativo.
    - RN-15: el máximo por apartado es un entero de 1 a 100.
    - RN-20 y RN-21: vigencia y prórroga son enteros de 1 a 720 horas.
    - RN-5: el cierre de apartados no es posterior al inicio, y sin inicio no hay cierre.
    """
    errores: dict[str, str] = {}
    if config.precio_base < 0:
        errores["precio_base"] = "El precio no puede ser negativo."
    if not 1 <= config.max_por_apartado <= MAX_POR_APARTADO_TOPE:
        errores["max_por_apartado"] = f"Escribe un número entero, de 1 a {MAX_POR_APARTADO_TOPE}."
    mensaje_horas = f"Escribe un número entero de horas, de 1 a {HORAS_MAX}."
    if not 1 <= config.vigencia_horas <= HORAS_MAX:
        errores["vigencia_horas"] = mensaje_horas
    if not 1 <= config.prorroga_horas <= HORAS_MAX:
        errores["prorroga_horas"] = mensaje_horas
    if config.cierre_apartados is not None:
        if config.inicio is None:
            errores["cierre_apartados"] = "Primero pon la fecha de inicio."
        elif config.cierre_apartados > config.inicio:
            errores["cierre_apartados"] = "El cierre de apartados no puede ser después del inicio."
    if errores:
        raise EventoInvalido(errores)
