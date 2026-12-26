"""RN-14 y RN-26: qué lugares entran en una venta manual y cuánto cuesta cada uno."""

from decimal import Decimal

import pytest
from sala_llena.dominio.apartados import Tipo
from sala_llena.dominio.ventas import (
    VentaEnConflicto,
    VentaInvalida,
    elegir_generales,
    elegir_numerados,
    precio_de_venta,
)

from sala_llena.dominio.lugares import LugarGuardado

NO_EXISTE = "Un lugar que elegiste ya no existe. Recarga la página."
CANTIDAD = "Escribe una cantidad de lugares, de 1 a 1,000."


def numerado(id: int, fila: int, columna: int, etiqueta: str) -> LugarGuardado:
    return LugarGuardado(id, fila, columna, etiqueta, None)


# Los `id` no siguen el orden de la cuadrícula: los nombres salen por fila y columna.
CUADRICULA = [
    numerado(30, 0, 0, "A1"),
    numerado(20, 0, 1, "A2"),
    numerado(10, 1, 0, "B1"),
]


def generales(*numeros: int) -> list[LugarGuardado]:
    return [LugarGuardado(100 + n, None, None, str(n), None) for n in numeros]


def test_los_numerados_pedidos_salen_por_fila_y_columna() -> None:  # RN-26
    elegidos = elegir_numerados([10, 30], CUADRICULA, frozenset())

    assert [lugar.etiqueta for lugar in elegidos] == ["A1", "B1"]


def test_un_ocupado_rechaza_todo_y_nombra_solo_ese() -> None:  # RN-14
    with pytest.raises(VentaEnConflicto) as excinfo:
        elegir_numerados([30, 20, 10], CUADRICULA, frozenset({20}))

    assert excinfo.value.mensaje == "Ya está ocupado: A2."
    assert excinfo.value.lugares == [20]


@pytest.mark.parametrize(
    ("ocupados", "mensaje", "ids"),
    [
        ({10, 30}, "Ya están ocupados: A1 y B1.", [30, 10]),
        ({10, 20, 30}, "Ya están ocupados: A1, A2 y B1.", [30, 20, 10]),
    ],
)
def test_varios_ocupados_salen_por_fila_y_columna(  # RN-14
    ocupados: set[int], mensaje: str, ids: list[int]
) -> None:
    with pytest.raises(VentaEnConflicto) as excinfo:
        elegir_numerados([10, 20, 30], CUADRICULA, frozenset(ocupados))

    assert (excinfo.value.mensaje, excinfo.value.lugares) == (mensaje, ids)


@pytest.mark.parametrize(
    ("pedidos", "mensaje"),
    [
        (None, "Elige al menos un lugar."),
        ([], "Elige al menos un lugar."),
        ([30, 30], "Elegiste el mismo lugar dos veces."),
        ([99], NO_EXISTE),
        ([30, 99], NO_EXISTE),
        ([0], NO_EXISTE),
        ([20, 99], NO_EXISTE),  # con uno inexistente y otro ocupado, gana el inexistente
    ],
)
def test_un_pedido_numerado_invalido(pedidos: list[int] | None, mensaje: str) -> None:  # RN-26
    with pytest.raises(VentaInvalida) as excinfo:
        elegir_numerados(pedidos, CUADRICULA, frozenset({20}))

    assert excinfo.value.errores == {"lugares": [mensaje]}


def test_en_una_cuadricula_vacia_ningun_lugar_existe() -> None:  # RN-26
    with pytest.raises(VentaInvalida) as excinfo:
        elegir_numerados([30], [], frozenset())

    assert excinfo.value.errores == {"lugares": [NO_EXISTE]}


def test_en_general_se_toman_los_libres_de_menor_numero() -> None:  # RN-10, RN-26
    # El orden es numérico: «10» va después de «9».
    activos = generales(10, 2, 9, 1, 3)

    elegidos = elegir_generales(3, activos, frozenset({102}))

    assert [lugar.etiqueta for lugar in elegidos] == ["1", "3", "9"]


def test_en_general_se_pueden_pedir_justo_los_libres() -> None:  # RN-14
    elegidos = elegir_generales(2, generales(1, 2, 3), frozenset({101}))

    assert [lugar.etiqueta for lugar in elegidos] == ["2", "3"]


@pytest.mark.parametrize(
    ("ocupados", "cantidad", "mensaje"),
    [
        (set(), 4, "Solo quedan 3 lugares libres."),
        ({101}, 3, "Solo quedan 2 lugares libres."),
        ({101, 102}, 2, "Solo queda 1 lugar libre."),
        ({101, 102, 103}, 1, "Ya no quedan lugares libres."),
    ],
)
def test_en_general_pedir_mas_que_los_libres_falla_entero(  # RN-14
    ocupados: set[int], cantidad: int, mensaje: str
) -> None:
    with pytest.raises(VentaEnConflicto) as excinfo:
        elegir_generales(cantidad, generales(1, 2, 3), frozenset(ocupados))

    assert (excinfo.value.mensaje, excinfo.value.lugares) == (mensaje, [])


@pytest.mark.parametrize("cantidad", [None, 0, -1, 1001])
def test_en_general_la_cantidad_va_de_1_a_1000(cantidad: int | None) -> None:  # RN-10
    with pytest.raises(VentaInvalida) as excinfo:
        elegir_generales(cantidad, generales(1), frozenset())

    assert excinfo.value.errores == {"cantidad": [CANTIDAD]}


@pytest.mark.parametrize(
    ("tipo", "propio", "base", "esperado"),
    [
        (Tipo.EFECTIVO, "200.00", "150.00", "200.00"),
        (Tipo.EFECTIVO, None, "150.00", "150.00"),
        (Tipo.EFECTIVO, "0.00", "150.00", "0.00"),  # precio propio de cero, no el base
        (Tipo.CORTESIA, "200.00", "150.00", "0.00"),
        (Tipo.CORTESIA, None, "150.00", "0.00"),
    ],
)
def test_precio_de_venta(  # RN-12, RN-26
    tipo: Tipo, propio: str | None, base: str, esperado: str
) -> None:
    precio = precio_de_venta(tipo, None if propio is None else Decimal(propio), Decimal(base))

    assert str(precio) == esperado
