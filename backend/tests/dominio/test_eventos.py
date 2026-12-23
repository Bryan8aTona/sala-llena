"""Reglas de la configuración y del estado de un evento: RN-3, RN-4, RN-5, RN-9, RN-12, RN-15,
RN-20 y RN-21. Sin base."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest

from sala_llena.dominio.eventos import (
    HORAS_MAX,
    MAX_POR_APARTADO_DEFECTO,
    MAX_POR_APARTADO_TOPE,
    PRORROGA_DEFECTO,
    VIGENCIA_DEFECTO,
    Accion,
    ConfiguracionEvento,
    Estado,
    EventoInvalido,
    TransicionInvalida,
    apartados_abiertos,
    cierre_al_cerrar,
    requisitos_para_publicar,
    transicion,
    validar,
    visible_al_publico,
)
from sala_llena.dominio.lugares import Modalidad

INICIO = datetime(2027, 3, 15, 2, 0, tzinfo=UTC)
MENSAJE_HORAS = "Escribe un número entero de horas, de 1 a 720."
MENSAJE_MAXIMO = "Escribe un número entero, de 1 a 100."


def configuracion(**cambios: Any) -> ConfiguracionEvento:
    base = ConfiguracionEvento(
        inicio=None,
        cierre_apartados=None,
        precio_base=Decimal("150.00"),
        max_por_apartado=MAX_POR_APARTADO_DEFECTO,
        vigencia_horas=VIGENCIA_DEFECTO,
        prorroga_horas=PRORROGA_DEFECTO,
    )
    return replace(base, **cambios)


def errores_de(config: ConfiguracionEvento) -> dict[str, str]:
    with pytest.raises(EventoInvalido) as error:
        validar(config)
    return error.value.errores


def test_los_defectos_son_6_24_y_48() -> None:  # RN-15, RN-20, RN-21
    assert (MAX_POR_APARTADO_DEFECTO, VIGENCIA_DEFECTO, PRORROGA_DEFECTO) == (6, 24, 48)


def test_el_estado_tiene_tres_valores() -> None:  # RN-4
    assert [e.value for e in Estado] == ["borrador", "publicado", "pausado"]


def test_una_configuracion_con_defectos_es_valida() -> None:
    validar(configuracion())


# --- RN-12: precio ---------------------------------------------------------------------------


def test_precio_cero_es_valido() -> None:  # RN-12
    validar(configuracion(precio_base=Decimal("0.00")))


def test_precio_negativo_se_rechaza() -> None:  # RN-12
    errores = errores_de(configuracion(precio_base=Decimal("-0.01")))

    assert errores == {"precio_base": "El precio no puede ser negativo."}


# --- RN-15, RN-20, RN-21: enteros con tope ---------------------------------------------------


@pytest.mark.parametrize("valor", [1, 100])
def test_maximo_por_apartado_en_los_limites_es_valido(valor: int) -> None:  # RN-15
    validar(configuracion(max_por_apartado=valor))


@pytest.mark.parametrize("valor", [0, -1, MAX_POR_APARTADO_TOPE + 1, 10**30])
def test_maximo_por_apartado_fuera_de_rango_se_rechaza(valor: int) -> None:  # RN-15
    assert errores_de(configuracion(max_por_apartado=valor)) == {"max_por_apartado": MENSAJE_MAXIMO}


@pytest.mark.parametrize("campo", ["vigencia_horas", "prorroga_horas"])
@pytest.mark.parametrize("valor", [1, HORAS_MAX])
def test_horas_en_los_limites_son_validas(campo: str, valor: int) -> None:  # RN-20, RN-21
    validar(configuracion(**{campo: valor}))


@pytest.mark.parametrize("campo", ["vigencia_horas", "prorroga_horas"])
@pytest.mark.parametrize("valor", [0, -1, HORAS_MAX + 1, 10**30])
def test_horas_fuera_de_rango_se_rechazan(campo: str, valor: int) -> None:  # RN-20, RN-21
    assert errores_de(configuracion(**{campo: valor})) == {campo: MENSAJE_HORAS}


# --- RN-5: cierre de apartados ---------------------------------------------------------------


def test_cierre_igual_al_inicio_es_valido() -> None:  # RN-5
    validar(configuracion(inicio=INICIO, cierre_apartados=INICIO))


def test_cierre_antes_del_inicio_es_valido() -> None:  # RN-5
    validar(configuracion(inicio=INICIO, cierre_apartados=INICIO - timedelta(hours=2)))


def test_cierre_despues_del_inicio_se_rechaza() -> None:  # RN-5
    config = configuracion(inicio=INICIO, cierre_apartados=INICIO + timedelta(seconds=1))

    assert errores_de(config) == {
        "cierre_apartados": "El cierre de apartados no puede ser después del inicio."
    }


def test_cierre_sin_inicio_se_rechaza() -> None:  # RN-5
    config = configuracion(inicio=None, cierre_apartados=INICIO)

    assert errores_de(config) == {"cierre_apartados": "Primero pon la fecha de inicio."}


def test_inicio_sin_cierre_es_valido() -> None:  # RN-5
    validar(configuracion(inicio=INICIO, cierre_apartados=None))


def test_sin_inicio_ni_cierre_es_valido() -> None:  # RN-5
    validar(configuracion(inicio=None, cierre_apartados=None))


# --- Varios errores ---------------------------------------------------------------------------


def test_varios_errores_llegan_juntos() -> None:
    config = configuracion(
        precio_base=Decimal("-1"),
        max_por_apartado=0,
        vigencia_horas=0,
        prorroga_horas=721,
        cierre_apartados=INICIO,
    )

    assert errores_de(config) == {
        "precio_base": "El precio no puede ser negativo.",
        "max_por_apartado": MENSAJE_MAXIMO,
        "vigencia_horas": MENSAJE_HORAS,
        "prorroga_horas": MENSAJE_HORAS,
        "cierre_apartados": "Primero pon la fecha de inicio.",
    }


# --- Estado distinto de borrador exige inicio (RN-4) -------------------------------------------


@pytest.mark.parametrize("estado", [Estado.PUBLICADO, Estado.PAUSADO])
def test_publicado_o_pausado_sin_inicio_es_invalido(estado: Estado) -> None:  # RN-4
    with pytest.raises(EventoInvalido) as error:
        validar(configuracion(inicio=None), estado)

    assert error.value.errores == {"inicio": "Un evento publicado necesita fecha de inicio."}


@pytest.mark.parametrize("estado", [Estado.PUBLICADO, Estado.PAUSADO])
def test_publicado_o_pausado_con_inicio_es_valido(estado: Estado) -> None:  # RN-4
    validar(configuracion(inicio=INICIO), estado)


def test_borrador_sin_inicio_es_valido() -> None:  # RN-4
    validar(configuracion(inicio=None), Estado.BORRADOR)


def test_sin_inicio_y_con_cierre_salen_los_dos_errores_juntos() -> None:  # RN-4, RN-5
    with pytest.raises(EventoInvalido) as error:
        validar(configuracion(inicio=None, cierre_apartados=INICIO), Estado.PUBLICADO)

    assert error.value.errores == {
        "inicio": "Un evento publicado necesita fecha de inicio.",
        "cierre_apartados": "Primero pon la fecha de inicio.",
    }


# --- Requisitos para publicar (RN-3, RN-4, RN-9) ------------------------------------------------

M_INICIO = "Pon la fecha de inicio."
M_SIN_MODALIDAD = "Configura los lugares del evento."
M_SIN_LUGARES = "La cuadrícula no tiene lugares."
M_SIN_COBRO = "Agrega tus datos de cobro."


def test_con_todo_se_puede_publicar() -> None:  # RN-4
    for modalidad in Modalidad:
        assert requisitos_para_publicar(INICIO, modalidad, 3, True) == {}


def test_sin_inicio_no_se_puede_publicar() -> None:  # RN-4
    assert requisitos_para_publicar(None, Modalidad.GENERAL, 3, True) == {"inicio": M_INICIO}


def test_sin_modalidad_no_se_puede_publicar() -> None:  # RN-4
    assert requisitos_para_publicar(INICIO, None, 0, True) == {"lugares": M_SIN_MODALIDAD}


def test_numerada_sin_lugares_no_se_puede_publicar() -> None:  # RN-9
    assert requisitos_para_publicar(INICIO, Modalidad.NUMERADA, 0, True) == {
        "lugares": M_SIN_LUGARES
    }


def test_general_sin_lugares_activos_tambien_se_rechaza() -> None:  # RN-4
    assert requisitos_para_publicar(INICIO, Modalidad.GENERAL, 0, True) == {
        "lugares": M_SIN_LUGARES
    }


def test_sin_datos_de_cobro_no_se_puede_publicar() -> None:  # RN-3
    assert requisitos_para_publicar(INICIO, Modalidad.GENERAL, 3, False) == {
        "datos_cobro": M_SIN_COBRO
    }


def test_las_faltas_salen_todas_juntas() -> None:  # RN-3, RN-4
    assert requisitos_para_publicar(None, None, 0, False) == {
        "inicio": M_INICIO,
        "lugares": M_SIN_MODALIDAD,
        "datos_cobro": M_SIN_COBRO,
    }


# --- Transiciones (RN-4) -------------------------------------------------------------------------

PUBLICO = Estado.PUBLICADO
PAUSA = Estado.PAUSADO
BORRADOR = Estado.BORRADOR


@pytest.mark.parametrize(
    ("estado", "accion", "esperado"),
    [
        (BORRADOR, Accion.PUBLICAR, PUBLICO),
        (PUBLICO, Accion.PUBLICAR, PUBLICO),
        (PUBLICO, Accion.PAUSAR, PAUSA),
        (PAUSA, Accion.PAUSAR, PAUSA),
        (PAUSA, Accion.REANUDAR, PUBLICO),
        (PUBLICO, Accion.REANUDAR, PUBLICO),
    ],
)
def test_transiciones_permitidas_o_repetidas(
    estado: Estado, accion: Accion, esperado: Estado
) -> None:  # RN-4
    assert transicion(estado, accion) == esperado


@pytest.mark.parametrize(
    ("estado", "accion", "mensaje"),
    [
        (BORRADOR, Accion.PAUSAR, "Publica el evento primero."),
        (BORRADOR, Accion.REANUDAR, "Publica el evento primero."),
        (
            PAUSA,
            Accion.PUBLICAR,
            "El evento está en pausa. Reanúdalo para abrir los apartados.",
        ),
    ],
)
def test_transiciones_invalidas(estado: Estado, accion: Accion, mensaje: str) -> None:  # RN-4
    with pytest.raises(TransicionInvalida) as error:
        transicion(estado, accion)

    assert error.value.mensaje == mensaje


# --- Cerrar apartados (RN-5) ---------------------------------------------------------------------

AHORA = datetime(2027, 3, 1, 12, 0, tzinfo=UTC)
FUTURO = AHORA + timedelta(days=5)
PASADO = AHORA - timedelta(days=5)


def test_cerrar_un_borrador_lanza() -> None:  # RN-5
    with pytest.raises(TransicionInvalida) as error:
        cierre_al_cerrar(BORRADOR, FUTURO, None, AHORA)

    assert error.value.mensaje == "Publica el evento primero."


@pytest.mark.parametrize("estado", [PUBLICO, PAUSA])
def test_sin_cierre_e_inicio_futuro_cierra_ahora(estado: Estado) -> None:  # RN-5
    assert cierre_al_cerrar(estado, FUTURO, None, AHORA) == AHORA


def test_con_cierre_futuro_cierra_ahora() -> None:  # RN-5
    cierre = AHORA + timedelta(days=2)

    assert cierre_al_cerrar(PUBLICO, FUTURO, cierre, AHORA) == AHORA


def test_con_cierre_pasado_no_cambia_nada() -> None:  # RN-5
    assert cierre_al_cerrar(PUBLICO, FUTURO, PASADO, AHORA) is None


def test_con_inicio_pasado_y_sin_cierre_no_cambia_nada() -> None:  # RN-5
    assert cierre_al_cerrar(PUBLICO, PASADO, None, AHORA) is None


def test_con_el_limite_igual_a_ahora_no_cambia_nada() -> None:  # RN-5
    assert cierre_al_cerrar(PUBLICO, AHORA, None, AHORA) is None
    assert cierre_al_cerrar(PUBLICO, FUTURO, AHORA, AHORA) is None


def test_cerrar_sin_inicio_no_cambia_nada() -> None:  # RN-5
    assert cierre_al_cerrar(PUBLICO, None, None, AHORA) is None


# --- Apartados abiertos (RN-4, RN-5) -------------------------------------------------------------


def test_publicado_antes_del_inicio_esta_abierto() -> None:  # RN-4
    assert apartados_abiertos(PUBLICO, FUTURO, None, AHORA) is True


@pytest.mark.parametrize("estado", [BORRADOR, PAUSA])
def test_borrador_y_pausa_no_estan_abiertos_aunque_las_fechas_sean_futuras(
    estado: Estado,
) -> None:  # RN-4
    assert apartados_abiertos(estado, FUTURO, None, AHORA) is False


def test_abierto_antes_del_cierre() -> None:  # RN-5
    cierre = AHORA + timedelta(days=1)

    assert apartados_abiertos(PUBLICO, FUTURO, cierre, AHORA) is True


def test_cerrado_en_el_instante_del_cierre_y_despues() -> None:  # RN-5
    assert apartados_abiertos(PUBLICO, FUTURO, AHORA, AHORA) is False
    assert apartados_abiertos(PUBLICO, FUTURO, PASADO, AHORA) is False


def test_sin_cierre_usa_el_inicio() -> None:  # RN-5
    assert apartados_abiertos(PUBLICO, AHORA, None, AHORA) is False
    assert apartados_abiertos(PUBLICO, PASADO, None, AHORA) is False


def test_sin_inicio_no_hay_apartados_abiertos() -> None:  # RN-4
    assert apartados_abiertos(PUBLICO, None, None, AHORA) is False


# --- Visibilidad pública (RN-4) ------------------------------------------------------------------


@pytest.mark.parametrize(("estado", "visible"), [(BORRADOR, False), (PUBLICO, True), (PAUSA, True)])
def test_solo_el_borrador_no_es_visible_al_publico(estado: Estado, visible: bool) -> None:  # RN-4
    assert visible_al_publico(estado) is visible
