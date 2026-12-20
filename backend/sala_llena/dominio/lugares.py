"""Lugares de un evento: RN-8, RN-9, RN-10, RN-11 y RN-12.

Los `planear_*` comparan lo guardado con lo pedido y devuelven qué crear, actualizar y desactivar,
o lanzan `LugaresInvalidos` con todos los errores juntos.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Any

DIMENSION_MAX = 50  # RN-9: filas y columnas
CUPO_MAX = 1000  # RN-10
ETIQUETA_MAX = 20  # RN-9
LUGARES_MAX = DIMENSION_MAX**2

MENSAJE_MODALIDAD_FIJA = "Ya no puedes cambiar la modalidad: el evento tiene apartados o ventas."
MENSAJE_FILAS = f"Escribe un número entero de filas, de 1 a {DIMENSION_MAX}."
MENSAJE_COLUMNAS = f"Escribe un número entero de columnas, de 1 a {DIMENSION_MAX}."
MENSAJE_CUPO = f"Escribe un número entero de lugares, de 1 a {CUPO_MAX:,}."
MENSAJE_ETIQUETA_VACIA = "Escribe la etiqueta del lugar."
MENSAJE_ETIQUETA_LARGA = f"La etiqueta puede tener hasta {ETIQUETA_MAX} caracteres."
MENSAJE_ETIQUETA_REPETIDA = "Esta etiqueta se repite."
MENSAJE_ETIQUETA_OCUPADO = "No puedes cambiar la etiqueta de un lugar ocupado."
MENSAJE_FUERA = "Este lugar queda fuera de la cuadrícula."
MENSAJE_CELDA_REPETIDA = "Hay otro lugar en esta celda."
MENSAJE_MOVER_OCUPADO = "No puedes mover un lugar ocupado."
MENSAJE_PRECIO_NEGATIVO = "El precio no puede ser negativo."
MENSAJE_NO_EXISTE = "Este lugar ya no existe. Recarga la página."


class Modalidad(StrEnum):
    """RN-8: cada evento usa una sola."""

    NUMERADA = "numerada"
    GENERAL = "general"


@dataclass(frozen=True)
class Ocupacion:
    """Qué está ocupado (RN-11) y si hay apartados o ventas, en cualquier estado (RN-8)."""

    ocupados: frozenset[int]
    tiene_apartados: bool


@dataclass(frozen=True)
class LugarGuardado:
    """Un lugar activo. En entrada general no tiene celda y su etiqueta es un número."""

    id: int
    fila: int | None
    columna: int | None
    etiqueta: str
    precio: Decimal | None


@dataclass(frozen=True)
class LugarPedido:
    """Un lugar numerado tal como se pide; sin `id` es nuevo."""

    id: int | None
    fila: int
    columna: int
    etiqueta: str
    precio: Decimal | None


@dataclass(frozen=True)
class LugarNuevo:
    fila: int | None
    columna: int | None
    etiqueta: str
    precio: Decimal | None


@dataclass(frozen=True)
class Plan:
    crear: list[LugarNuevo]
    actualizar: list[LugarPedido]
    desactivar: list[int]


class LugaresInvalidos(Exception):
    """La configuración rompe una regla. `errores` tiene la forma del 400: campo → mensajes, y
    `lugares` es una lista paralela a la pedida (`{}` si ese lugar está bien)."""

    def __init__(self, errores: dict[str, Any]) -> None:
        super().__init__(errores)
        self.errores = errores


def normalizar_etiqueta(etiqueta: str) -> str:
    """RN-9: sin distinguir mayúsculas ni espacios al inicio o al final."""
    return etiqueta.strip().casefold()


def planear_numerada(
    modalidad_actual: Modalidad | None,
    guardados: Sequence[LugarGuardado],
    filas: int,
    columnas: int,
    pedidos: Sequence[LugarPedido],
    ocupacion: Ocupacion,
) -> Plan:
    """RN-8, RN-9, RN-11 y RN-12 para una cuadrícula."""
    errores: dict[str, Any] = {}
    cambia = modalidad_actual is not None and modalidad_actual != Modalidad.NUMERADA
    if cambia and ocupacion.tiene_apartados:
        errores["modalidad"] = [MENSAJE_MODALIDAD_FIJA]
    filas_validas = 1 <= filas <= DIMENSION_MAX
    columnas_validas = 1 <= columnas <= DIMENSION_MAX
    if not filas_validas:
        errores["filas"] = [MENSAJE_FILAS]
    if not columnas_validas:
        errores["columnas"] = [MENSAJE_COLUMNAS]

    # Al cambiar de modalidad no se conserva ningún lugar, así que ningún `id` vale.
    conocidos = {} if cambia else {lugar.id: lugar for lugar in guardados}
    veces_id = Counter(p.id for p in pedidos if p.id is not None)
    veces_etiqueta = Counter(normalizar_etiqueta(p.etiqueta) for p in pedidos)
    veces_celda = Counter((p.fila, p.columna) for p in pedidos)

    por_lugar: list[dict[str, list[str]]] = []
    for pedido in pedidos:
        fallas: dict[str, list[str]] = {}
        previo = None
        if pedido.id is not None:
            previo = conocidos.get(pedido.id)
            if previo is None or veces_id[pedido.id] > 1:
                fallas["id"] = [MENSAJE_NO_EXISTE]
        ocupado = previo is not None and previo.id in ocupacion.ocupados

        etiqueta = pedido.etiqueta.strip()
        if not etiqueta:
            fallas["etiqueta"] = [MENSAJE_ETIQUETA_VACIA]
        elif previo is not None and ocupado and etiqueta != previo.etiqueta:
            fallas["etiqueta"] = [MENSAJE_ETIQUETA_OCUPADO]
        elif len(etiqueta) > ETIQUETA_MAX:
            fallas["etiqueta"] = [MENSAJE_ETIQUETA_LARGA]
        elif veces_etiqueta[normalizar_etiqueta(etiqueta)] > 1:
            fallas["etiqueta"] = [MENSAJE_ETIQUETA_REPETIDA]

        # Con filas o columnas inválidas no tiene sentido marcar cada lugar como «fuera».
        fuera = (filas_validas and not 0 <= pedido.fila < filas) or (
            columnas_validas and not 0 <= pedido.columna < columnas
        )
        if fuera:
            fallas["celda"] = [MENSAJE_FUERA]
        elif (
            previo is not None
            and ocupado
            and (pedido.fila, pedido.columna) != (previo.fila, previo.columna)
        ):
            fallas["celda"] = [MENSAJE_MOVER_OCUPADO]
        elif veces_celda[(pedido.fila, pedido.columna)] > 1:
            fallas["celda"] = [MENSAJE_CELDA_REPETIDA]

        if pedido.precio is not None and pedido.precio < 0:  # RN-12
            fallas["precio"] = [MENSAJE_PRECIO_NEGATIVO]
        por_lugar.append(fallas)
    if any(por_lugar):
        errores["lugares"] = por_lugar

    conservados = {p.id for p in pedidos}
    quitados = [lugar for lugar in guardados if lugar.id not in conservados]
    if not cambia:
        perdidos = sorted(
            (lugar for lugar in quitados if lugar.id in ocupacion.ocupados),
            key=lambda lugar: (lugar.fila or 0, lugar.columna or 0),
        )
        if perdidos:
            lista = _enumerar([lugar.etiqueta for lugar in perdidos])
            errores["lugares_quitados"] = [f"No puedes quitar lugares ocupados: {lista}."]

    if errores:
        raise LugaresInvalidos(errores)

    crear: list[LugarNuevo] = []
    actualizar: list[LugarPedido] = []
    for pedido in pedidos:
        etiqueta = pedido.etiqueta.strip()
        if pedido.id is None:
            crear.append(LugarNuevo(pedido.fila, pedido.columna, etiqueta, pedido.precio))
            continue
        previo = conocidos[pedido.id]
        antes = (previo.fila, previo.columna, previo.etiqueta, previo.precio)
        if (pedido.fila, pedido.columna, etiqueta, pedido.precio) != antes:
            actualizar.append(
                LugarPedido(pedido.id, pedido.fila, pedido.columna, etiqueta, pedido.precio)
            )
    desactivar = [lugar.id for lugar in (guardados if cambia else quitados)]
    return Plan(crear, actualizar, desactivar)


def planear_general(
    modalidad_actual: Modalidad | None,
    guardados: Sequence[LugarGuardado],
    cupo: int,
    ocupacion: Ocupacion,
) -> Plan:
    """RN-8, RN-10 y RN-11 para entrada general: `cupo` lugares con etiquetas internas «1…N»."""
    errores: dict[str, Any] = {}
    cambia = modalidad_actual is not None and modalidad_actual != Modalidad.GENERAL
    if cambia and ocupacion.tiene_apartados:
        errores["modalidad"] = [MENSAJE_MODALIDAD_FIJA]
    # Si cambia la modalidad, lo guardado son lugares numerados: no cuentan para el cupo.
    actuales = [] if cambia else list(guardados)
    ocupados = sum(1 for lugar in actuales if lugar.id in ocupacion.ocupados)
    if not 1 <= cupo <= CUPO_MAX:
        errores["cupo"] = [MENSAJE_CUPO]
    elif cupo < ocupados:
        cuantos = "el lugar ocupado" if ocupados == 1 else f"los {ocupados} lugares ocupados"
        errores["cupo"] = [f"El cupo no puede ser menor que {cuantos}."]
    if errores:
        raise LugaresInvalidos(errores)

    usados = {int(lugar.etiqueta) for lugar in actuales}
    crear: list[LugarNuevo] = []
    numero = 1
    while len(actuales) + len(crear) < cupo:
        if numero not in usados:
            crear.append(LugarNuevo(None, None, str(numero), None))
        numero += 1
    desactivar = [lugar.id for lugar in guardados] if cambia else []
    sobran = len(actuales) - cupo
    if sobran > 0:
        libres = [lugar for lugar in actuales if lugar.id not in ocupacion.ocupados]
        libres.sort(key=lambda lugar: int(lugar.etiqueta), reverse=True)
        desactivar = [lugar.id for lugar in libres[:sobran]]
    return Plan(crear, [], desactivar)


def _enumerar(textos: list[str]) -> str:
    """«A3», «A3 y B4», «A3, A4 y B4»."""
    if len(textos) == 1:
        return textos[0]
    return f"{', '.join(textos[:-1])} y {textos[-1]}"
