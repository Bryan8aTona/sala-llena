"""Reglas de lugares, sin base de datos: RN-8, RN-9, RN-10, RN-11 y RN-12."""

from collections.abc import Sequence
from decimal import Decimal
from typing import Any

import pytest

from sala_llena.dominio.lugares import (
    CUPO_MAX,
    DIMENSION_MAX,
    ETIQUETA_MAX,
    LugaresInvalidos,
    LugarGuardado,
    LugarNuevo,
    LugarPedido,
    Modalidad,
    Ocupacion,
    Plan,
    normalizar_etiqueta,
    planear_general,
    planear_numerada,
)

LIBRE = Ocupacion(ocupados=frozenset(), tiene_apartados=False)
REPETIDA = ["Esta etiqueta se repite."]
VACIA = ["Escribe la etiqueta del lugar."]
FUERA = ["Este lugar queda fuera de la cuadrícula."]
OTRO_EN_CELDA = ["Hay otro lugar en esta celda."]
NEGATIVO = ["El precio no puede ser negativo."]
NO_EXISTE = ["Este lugar ya no existe. Recarga la página."]
MODALIDAD_FIJA = [
    "Ya no puedes cambiar la modalidad: el evento tiene apartados o ventas.",
]
FILAS = ["Escribe un número entero de filas, de 1 a 50."]
COLUMNAS = ["Escribe un número entero de columnas, de 1 a 50."]
CUPO = ["Escribe un número entero de lugares, de 1 a 1,000."]


def ocupados(*ids: int) -> Ocupacion:
    return Ocupacion(ocupados=frozenset(ids), tiene_apartados=True)


def guardado(
    id: int, columna: int, etiqueta: str, *, fila: int = 0, precio: str | None = None
) -> LugarGuardado:
    return LugarGuardado(id, fila, columna, etiqueta, None if precio is None else Decimal(precio))


def pedido(
    columna: int,
    etiqueta: str,
    *,
    id: int | None = None,
    fila: int = 0,
    precio: str | None = None,
) -> LugarPedido:
    return LugarPedido(id, fila, columna, etiqueta, None if precio is None else Decimal(precio))


def numerada(
    pedidos: Sequence[LugarPedido],
    *,
    actual: Modalidad | None = None,
    guardados: Sequence[LugarGuardado] = (),
    filas: int = 5,
    columnas: int = 5,
    ocupacion: Ocupacion = LIBRE,
) -> Plan:
    return planear_numerada(actual, guardados, filas, columnas, pedidos, ocupacion)


def general(
    cupo: int,
    *,
    actual: Modalidad | None = None,
    guardados: Sequence[LugarGuardado] = (),
    ocupacion: Ocupacion = LIBRE,
) -> Plan:
    return planear_general(actual, guardados, cupo, ocupacion)


def internos(*numeros: int) -> list[LugarGuardado]:
    """Lugares de entrada general; el `id` es 100 + número para no confundirlos."""
    return [LugarGuardado(100 + n, None, None, str(n), None) for n in numeros]


def errores_de(funcion: Any, *args: Any, **kwargs: Any) -> dict[str, Any]:
    with pytest.raises(LugaresInvalidos) as excinfo:
        funcion(*args, **kwargs)
    return excinfo.value.errores


# --- RN-8: modalidad única y fija ----------------------------------------------------------------


def test_configurar_desde_nulo_con_apartados_se_permite() -> None:  # RN-8
    plan = numerada([pedido(0, "A1")], ocupacion=Ocupacion(frozenset(), True))

    assert plan.crear == [LugarNuevo(0, 0, "A1", None)]


def test_mandar_la_misma_modalidad_con_apartados_no_es_un_cambio() -> None:  # RN-8
    plan = numerada(
        [pedido(0, "A1", id=1)],
        actual=Modalidad.NUMERADA,
        guardados=[guardado(1, 0, "A1")],
        ocupacion=ocupados(1),
    )

    assert plan == Plan(crear=[], actualizar=[], desactivar=[])


def test_de_numerada_a_general_con_apartados_se_rechaza() -> None:  # RN-8
    errores = errores_de(
        general,
        10,
        actual=Modalidad.NUMERADA,
        guardados=[guardado(1, 0, "A1")],
        ocupacion=Ocupacion(frozenset(), True),
    )

    assert errores == {"modalidad": MODALIDAD_FIJA}


def test_de_general_a_numerada_con_apartados_se_rechaza() -> None:  # RN-8
    errores = errores_de(
        numerada,
        [pedido(0, "A1")],
        actual=Modalidad.GENERAL,
        guardados=internos(1, 2),
        ocupacion=ocupados(101),
    )

    # Solo el motivo: no se añade «no puedes quitar lugares ocupados».
    assert errores == {"modalidad": MODALIDAD_FIJA}


def test_cambiar_de_modalidad_sin_apartados_quita_todos_los_guardados() -> None:  # RN-8
    a_general = general(
        2, actual=Modalidad.NUMERADA, guardados=[guardado(1, 0, "A1"), guardado(2, 1, "A2")]
    )
    a_numerada = numerada([pedido(0, "1")], actual=Modalidad.GENERAL, guardados=internos(1, 2))

    assert a_general.desactivar == [1, 2]
    assert a_general.crear == [LugarNuevo(None, None, "1", None), LugarNuevo(None, None, "2", None)]
    assert a_numerada.desactivar == [101, 102]
    assert a_numerada.crear == [LugarNuevo(0, 0, "1", None)]


def test_al_cambiar_de_modalidad_un_pedido_con_id_se_rechaza() -> None:  # RN-8
    errores = errores_de(
        numerada, [pedido(0, "1", id=101)], actual=Modalidad.GENERAL, guardados=internos(1)
    )

    assert errores == {"lugares": [{"id": NO_EXISTE}]}


# --- RN-9: cuadrícula y etiquetas ----------------------------------------------------------------


@pytest.mark.parametrize(("etiqueta", "normalizada"), [(" A1 ", "a1"), ("A 1", "a 1"), ("ß", "ss")])
def test_normalizar_etiqueta(etiqueta: str, normalizada: str) -> None:  # RN-9
    assert normalizar_etiqueta(etiqueta) == normalizada


def test_repetidas_sin_distinguir_mayusculas_ni_espacios_se_marcan_todas() -> None:  # RN-9
    errores = errores_de(
        numerada, [pedido(0, "A1"), pedido(1, " a1 "), pedido(2, "B1"), pedido(3, "A1 ")]
    )

    assert errores == {
        "lugares": [{"etiqueta": REPETIDA}, {"etiqueta": REPETIDA}, {}, {"etiqueta": REPETIDA}]
    }


def test_los_espacios_internos_cuentan() -> None:  # RN-9
    plan = numerada([pedido(0, "A 1"), pedido(1, " A1 ")])

    assert [nuevo.etiqueta for nuevo in plan.crear] == ["A 1", "A1"]


@pytest.mark.parametrize("etiqueta", ["", "   "])
def test_etiqueta_vacia_se_rechaza(etiqueta: str) -> None:  # RN-9
    errores = errores_de(numerada, [pedido(0, etiqueta), pedido(1, etiqueta)])

    assert errores == {"lugares": [{"etiqueta": VACIA}, {"etiqueta": VACIA}]}


def test_etiqueta_de_mas_de_20_caracteres_se_rechaza() -> None:  # RN-9
    justa = "x" * ETIQUETA_MAX

    assert numerada([pedido(0, f"  {justa}  ")]).crear[0].etiqueta == justa
    errores = errores_de(numerada, [pedido(0, justa + "x")])
    assert errores == {"lugares": [{"etiqueta": ["La etiqueta puede tener hasta 20 caracteres."]}]}


def test_dos_lugares_en_la_misma_celda_se_rechazan() -> None:  # RN-9
    errores = errores_de(numerada, [pedido(0, "A1"), pedido(0, "A2")])

    assert errores == {"lugares": [{"celda": OTRO_EN_CELDA}, {"celda": OTRO_EN_CELDA}]}


@pytest.mark.parametrize(("fila", "columna"), [(DIMENSION_MAX, 0), (0, DIMENSION_MAX)])
def test_un_lugar_fuera_de_la_cuadricula_se_rechaza(fila: int, columna: int) -> None:  # RN-9
    errores = errores_de(
        numerada,
        [pedido(columna, "A1", fila=fila)],
        filas=DIMENSION_MAX,
        columnas=DIMENSION_MAX,
    )

    assert errores == {"lugares": [{"celda": FUERA}]}


@pytest.mark.parametrize("dimension", [0, DIMENSION_MAX + 1])
def test_dimensiones_fuera_de_rango_se_rechazan(dimension: int) -> None:  # RN-9
    assert errores_de(numerada, [pedido(0, "A1")], filas=dimension) == {"filas": FILAS}
    assert errores_de(numerada, [pedido(0, "A1")], columnas=dimension) == {"columnas": COLUMNAS}


@pytest.mark.parametrize("dimension", [1, DIMENSION_MAX])
def test_dimensiones_en_los_extremos_se_aceptan(dimension: int) -> None:  # RN-9
    assert numerada([], filas=dimension, columnas=dimension) == Plan([], [], [])


# --- RN-10: cupo de entrada general ---------------------------------------------------------------


@pytest.mark.parametrize("cupo", [0, CUPO_MAX + 1])
def test_cupo_fuera_de_rango_se_rechaza(cupo: int) -> None:  # RN-10
    assert errores_de(general, cupo) == {"cupo": CUPO}


@pytest.mark.parametrize("cupo", [1, CUPO_MAX])
def test_cupo_en_los_extremos_crea_esos_lugares(cupo: int) -> None:  # RN-10
    plan = general(cupo)

    assert [nuevo.etiqueta for nuevo in plan.crear] == [str(n) for n in range(1, cupo + 1)]
    assert {(n.fila, n.columna, n.precio) for n in plan.crear} == {(None, None, None)}


def test_subir_el_cupo_crea_los_numeros_libres_mas_bajos() -> None:  # RN-10
    plan = general(8, actual=Modalidad.GENERAL, guardados=internos(1, 2, 3, 4, 5))

    assert [nuevo.etiqueta for nuevo in plan.crear] == ["6", "7", "8"]
    assert plan.desactivar == []


def test_subir_de_nuevo_reutiliza_los_huecos() -> None:  # RN-10
    plan = general(6, actual=Modalidad.GENERAL, guardados=internos(1, 3, 6))

    assert [nuevo.etiqueta for nuevo in plan.crear] == ["2", "4", "5"]


def test_bajar_el_cupo_quita_los_libres_de_numero_mas_alto() -> None:  # RN-10, RN-11
    plan = general(
        8,
        actual=Modalidad.GENERAL,
        guardados=internos(*range(1, 11)),
        ocupacion=ocupados(109, 110),
    )

    assert plan.desactivar == [108, 107]
    assert plan.crear == []


# --- RN-11: editar con ocupación -----------------------------------------------------------------


def editar(pedidos: Sequence[LugarPedido], guardados: Sequence[LugarGuardado], **kw: Any) -> Plan:
    return numerada(pedidos, actual=Modalidad.NUMERADA, guardados=guardados, **kw)


def test_el_precio_de_un_ocupado_si_cambia() -> None:  # RN-11
    plan = editar(
        [pedido(0, " A1 ", id=1, precio="200")], [guardado(1, 0, "A1")], ocupacion=ocupados(1)
    )

    assert plan == Plan([], [pedido(0, "A1", id=1, precio="200")], [])


def test_un_ocupado_no_se_renombra_ni_con_mayusculas() -> None:  # RN-11
    errores = errores_de(
        editar, [pedido(0, "a1", id=1)], [guardado(1, 0, "A1")], ocupacion=ocupados(1)
    )

    assert errores == {
        "lugares": [{"etiqueta": ["No puedes cambiar la etiqueta de un lugar ocupado."]}]
    }


def test_un_ocupado_no_se_mueve() -> None:  # RN-11
    errores = errores_de(
        editar, [pedido(1, "A1", id=1)], [guardado(1, 0, "A1")], ocupacion=ocupados(1)
    )

    assert errores == {"lugares": [{"celda": ["No puedes mover un lugar ocupado."]}]}


@pytest.mark.parametrize(
    ("quitados", "lista"), [([3], "B4"), ([1, 3], "A3 y B4"), ([1, 2, 3], "A3, A4 y B4")]
)
def test_no_se_quitan_ocupados(quitados: list[int], lista: str) -> None:  # RN-11
    guardados = [
        guardado(3, 3, "B4", fila=1),  # desordenados: el mensaje va por fila y columna
        guardado(2, 3, "A4"),
        guardado(1, 2, "A3"),
    ]
    quedan = [
        pedido(g.columna or 0, g.etiqueta, id=g.id, fila=g.fila or 0)
        for g in guardados
        if g.id not in quitados
    ]

    errores = errores_de(editar, quedan, guardados, ocupacion=ocupados(1, 2, 3))

    assert errores == {"lugares_quitados": [f"No puedes quitar lugares ocupados: {lista}."]}


def test_un_libre_se_mueve_se_renombra_y_se_quita() -> None:  # RN-11
    plan = editar(
        [pedido(2, "Z9", id=1), pedido(1, "A2", id=2)],
        [guardado(1, 0, "A1"), guardado(2, 1, "A2"), guardado(3, 3, "A4")],
        ocupacion=ocupados(2),
    )

    assert plan == Plan([], [pedido(2, "Z9", id=1)], [3])


def test_el_cupo_no_baja_de_los_ocupados() -> None:  # RN-11
    errores = errores_de(
        general,
        2,
        actual=Modalidad.GENERAL,
        guardados=internos(1, 2, 3, 4, 5),
        ocupacion=ocupados(101, 102, 103),
    )

    assert errores == {"cupo": ["El cupo no puede ser menor que los 3 lugares ocupados."]}


def test_el_mensaje_del_cupo_con_un_solo_ocupado_va_en_singular() -> None:  # RN-11, RNF-10
    errores = errores_de(
        general,
        1,
        actual=Modalidad.GENERAL,
        guardados=internos(1, 2),
        ocupacion=ocupados(101, 102),
    )
    assert errores == {"cupo": ["El cupo no puede ser menor que los 2 lugares ocupados."]}

    errores = errores_de(
        general, 0, actual=Modalidad.GENERAL, guardados=internos(1), ocupacion=ocupados(101)
    )
    assert errores == {"cupo": CUPO}  # primero el rango


def test_el_cupo_puede_bajar_exactamente_a_los_ocupados() -> None:  # RN-11
    plan = general(
        3,
        actual=Modalidad.GENERAL,
        guardados=internos(1, 2, 3, 4, 5),
        ocupacion=ocupados(101, 103, 105),
    )

    assert plan.desactivar == [104, 102]


# --- RN-12: precios ------------------------------------------------------------------------------


@pytest.mark.parametrize("precio", [None, "0", "0.00", "150.50"])
def test_precio_cero_o_nulo_se_acepta(precio: str | None) -> None:  # RN-12
    plan = numerada([pedido(0, "A1", precio=precio)])

    assert plan.crear[0].precio == (None if precio is None else Decimal(precio))


def test_precio_negativo_se_rechaza() -> None:  # RN-12
    errores = errores_de(numerada, [pedido(0, "A1", precio="-0.01")])

    assert errores == {"lugares": [{"precio": NEGATIVO}]}


# --- Identidad y errores juntos ------------------------------------------------------------------


@pytest.mark.parametrize(
    "guardados",
    [[guardado(1, 0, "A1"), guardado(2, 1, "A2")]],
)
def test_intercambiar_etiquetas_o_celdas_entre_libres_es_valido(
    guardados: list[LugarGuardado],
) -> None:  # RN-9, RN-11
    etiquetas = editar([pedido(0, "A2", id=1), pedido(1, "A1", id=2)], guardados)
    celdas = editar([pedido(1, "A1", id=1), pedido(0, "A2", id=2)], guardados)

    assert etiquetas.actualizar == [pedido(0, "A2", id=1), pedido(1, "A1", id=2)]
    assert celdas.actualizar == [pedido(1, "A1", id=1), pedido(0, "A2", id=2)]
    assert etiquetas.desactivar == celdas.desactivar == []


def test_id_desconocido_o_repetido_se_rechaza() -> None:  # RN-1, RN-11
    errores = errores_de(
        editar,
        [pedido(0, "A1", id=1), pedido(1, "A2", id=1), pedido(2, "A3", id=99)],
        [guardado(1, 0, "A1")],
    )

    assert errores == {"lugares": [{"id": NO_EXISTE}, {"id": NO_EXISTE}, {"id": NO_EXISTE}]}


def test_los_errores_llegan_juntos_cada_uno_en_su_posicion() -> None:  # RN-9, RN-12, RNF-10
    errores = errores_de(
        numerada,
        [pedido(0, "A1"), pedido(1, " a1 "), pedido(2, "C1"), pedido(5, "A3", precio="-1")],
        columnas=3,
        filas=0,
    )

    assert errores == {
        "filas": FILAS,
        "lugares": [
            {"etiqueta": REPETIDA},
            {"etiqueta": REPETIDA},
            {},
            {"celda": FUERA, "precio": NEGATIVO},
        ],
    }


def test_un_lugar_puede_tener_errores_en_varios_campos() -> None:  # RN-9, RN-12
    errores = errores_de(numerada, [pedido(9, "", precio="-1", id=7)])

    assert errores == {
        "lugares": [{"id": NO_EXISTE, "etiqueta": VACIA, "celda": FUERA, "precio": NEGATIVO}]
    }


def test_el_mismo_estado_no_cambia_nada() -> None:  # RN-11
    guardados = [guardado(1, 0, "A1", precio="200.00"), guardado(2, 1, "A2")]

    plan = editar([pedido(0, "A1", id=1, precio="200"), pedido(1, "A2", id=2)], guardados)

    assert plan == Plan([], [], [])
