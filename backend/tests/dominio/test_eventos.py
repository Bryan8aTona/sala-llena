"""Reglas de la configuración de un evento: RN-5, RN-12, RN-15, RN-20 y RN-21. Sin base."""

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
    ConfiguracionEvento,
    Estado,
    EventoInvalido,
    validar,
)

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
