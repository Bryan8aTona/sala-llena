"""Django descubre los modelos aquí; la definición vive en `datos/`."""

from .datos.apartados import Apartado, Asignacion
from .datos.cobro import DatosCobro
from .datos.cuentas import Cuenta
from .datos.eventos import Evento
from .datos.gastos import Gasto
from .datos.historial import RegistroHistorial
from .datos.lugares import Lugar

__all__ = [
    "Apartado",
    "Asignacion",
    "Cuenta",
    "DatosCobro",
    "Evento",
    "Gasto",
    "Lugar",
    "RegistroHistorial",
]
