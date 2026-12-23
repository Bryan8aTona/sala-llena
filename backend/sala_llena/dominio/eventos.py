"""Configuración y estado de un evento: RN-3, RN-4, RN-5, RN-9, RN-12, RN-15, RN-20 y RN-21."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sala_llena.dominio.lugares import Modalidad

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


class Accion(StrEnum):
    """Lo que la persona organizadora puede hacer con el estado (RN-4)."""

    PUBLICAR = "publicar"
    PAUSAR = "pausar"
    REANUDAR = "reanudar"


MENSAJE_PUBLICA_PRIMERO = "Publica el evento primero."
MENSAJE_EN_PAUSA = "El evento está en pausa. Reanúdalo para abrir los apartados."
MENSAJE_FALTA_INICIO = "Pon la fecha de inicio."
MENSAJE_SIN_MODALIDAD = "Configura los lugares del evento."
MENSAJE_SIN_LUGARES = "La cuadrícula no tiene lugares."
MENSAJE_SIN_COBRO = "Agrega tus datos de cobro."
MENSAJE_PUBLICADO_SIN_INICIO = "Un evento publicado necesita fecha de inicio."
MENSAJE_PUBLICADO_SIN_LUGARES = "Un evento publicado necesita al menos un lugar."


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


class TransicionInvalida(Exception):
    """La acción no aplica al estado actual (409). `mensaje` dice qué hacer."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje


class NoSePuedePublicar(Exception):
    """Falta algo para publicar. `errores` va de requisito (`inicio`, `lugares`, `datos_cobro`)
    a mensaje."""

    def __init__(self, errores: dict[str, str]) -> None:
        super().__init__(errores)
        self.errores = errores


def exige_requisitos(estado: Estado) -> bool:
    """RN-4: un evento publicado o pausado siempre cumple los requisitos para publicar."""
    return estado != Estado.BORRADOR


def validar(config: ConfiguracionEvento, estado: Estado = Estado.BORRADOR) -> None:
    """Junta todos los errores y lanza `EventoInvalido` si hay alguno.

    - RN-12: el precio base no es negativo.
    - RN-15: el máximo por apartado es un entero de 1 a 100.
    - RN-20 y RN-21: vigencia y prórroga son enteros de 1 a 720 horas.
    - RN-5: el cierre de apartados no es posterior al inicio, y sin inicio no hay cierre.
    - RN-4: publicado o pausado no puede quedarse sin fecha de inicio.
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
    if exige_requisitos(estado) and config.inicio is None:
        errores["inicio"] = MENSAJE_PUBLICADO_SIN_INICIO
    if errores:
        raise EventoInvalido(errores)


def requisitos_para_publicar(
    inicio: datetime | None,
    modalidad: Modalidad | None,
    lugares_activos: int,
    tiene_datos_cobro: bool,
) -> dict[str, str]:
    """Lo que falta para publicar, por clave; vacío si se puede (RN-3, RN-4, RN-9).

    - `inicio`: sin fecha de inicio.
    - `lugares`: sin modalidad configurada, o sin lugares activos (en numerada, RN-9).
    - `datos_cobro`: la cuenta no los tiene (RN-3).
    """
    faltas: dict[str, str] = {}
    if inicio is None:
        faltas["inicio"] = MENSAJE_FALTA_INICIO
    if modalidad is None:
        faltas["lugares"] = MENSAJE_SIN_MODALIDAD
    elif lugares_activos < 1:
        faltas["lugares"] = MENSAJE_SIN_LUGARES
    if not tiene_datos_cobro:
        faltas["datos_cobro"] = MENSAJE_SIN_COBRO
    return faltas


def transicion(estado: Estado, accion: Accion) -> Estado:
    """El estado que resulta de la acción (RN-4). Repetir una acción deja el estado igual; la que
    no aplica lanza `TransicionInvalida`."""
    if accion == Accion.PUBLICAR:
        if estado == Estado.PAUSADO:
            raise TransicionInvalida(MENSAJE_EN_PAUSA)
        return Estado.PUBLICADO
    if estado == Estado.BORRADOR:
        raise TransicionInvalida(MENSAJE_PUBLICA_PRIMERO)
    return Estado.PAUSADO if accion == Accion.PAUSAR else Estado.PUBLICADO


def _limite_de_apartados(inicio: datetime | None, cierre: datetime | None) -> datetime | None:
    return cierre if cierre is not None else inicio


def cierre_al_cerrar(
    estado: Estado, inicio: datetime | None, cierre: datetime | None, ahora: datetime
) -> datetime | None:
    """El cierre nuevo al pulsar «cerrar apartados», o `None` si no cambia nada (RN-5).

    Solo con el evento publicado o en pausa. Si el límite (el cierre o, sin él, el inicio) ya
    pasó, los apartados ya están cerrados. Si no, el cierre queda en `ahora`, que es menor que el
    límite y por eso no pasa del inicio.
    """
    if estado == Estado.BORRADOR:
        raise TransicionInvalida(MENSAJE_PUBLICA_PRIMERO)
    limite = _limite_de_apartados(inicio, cierre)
    if limite is None or limite <= ahora:
        return None
    return ahora


def apartados_abiertos(
    estado: Estado, inicio: datetime | None, cierre: datetime | None, ahora: datetime
) -> bool:
    """RN-4, RN-5: se puede apartar si está publicado y todavía no llega el cierre (o el inicio).
    En el instante exacto del límite ya están cerrados, como un apartado que vence (RN-20)."""
    limite = _limite_de_apartados(inicio, cierre)
    return (
        estado == Estado.PUBLICADO and inicio is not None and limite is not None and ahora < limite
    )


def visible_al_publico(estado: Estado) -> bool:
    """RN-4: el enlace público no existe mientras el evento es borrador; en pausa se ve, con los
    apartados cerrados."""
    return estado != Estado.BORRADOR
