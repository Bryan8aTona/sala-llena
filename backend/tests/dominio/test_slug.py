"""Slug público (modelo de datos, «Slug público») y código aleatorio. Dominio puro, sin base."""

import pytest

from sala_llena.dominio.codigos import ALFABETO, generar_codigo
from sala_llena.dominio.slug import generar_slug, recortar, slugificar


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Función de marzo", "funcion-de-marzo"),
        ("¡Ñandú & Café!", "nandu-cafe"),
        ("mi_evento", "mi-evento"),
        ("  Cine   --  de   verano  ", "cine-de-verano"),
        ("Noche 2: el regreso", "noche-2-el-regreso"),
        ("Hola 🎬 mundo", "hola-mundo"),
        ("🎬", ""),
        ("---", ""),
        ("", ""),
    ],
)
def test_slugificar(texto: str, esperado: str) -> None:
    assert slugificar(texto) == esperado


def test_recortar_deja_igual_lo_que_cabe() -> None:
    base = "a" * 20 + "-" + "b" * 19  # exactamente 40

    assert recortar(base) == base


def test_recortar_corta_en_el_ultimo_guion_completo() -> None:
    base = "a" * 30 + "-" + "b" * 30

    assert recortar(base) == "a" * 30


def test_recortar_conserva_la_palabra_que_termina_justo_en_40() -> None:
    base = "a" * 20 + "-" + "b" * 19 + "-cccc"  # el guion queda en la posición 40

    assert recortar(base) == "a" * 20 + "-" + "b" * 19


def test_recortar_una_palabra_larga_corta_en_40() -> None:
    assert recortar("x" * 50) == "x" * 40


def test_generar_slug_une_nombre_y_codigo_en_minusculas() -> None:
    assert generar_slug("Función de marzo", "K7M2QX") == "funcion-de-marzo-k7m2qx"


def test_generar_slug_sin_caracteres_utiles_es_solo_el_codigo() -> None:
    assert generar_slug("🎬", "K7M2QX") == "k7m2qx"
    assert generar_slug("---", "K7M2QX") == "k7m2qx"


@pytest.mark.parametrize("nombre", ["x" * 120, "palabra " * 30, "ñ" * 5 + "-" * 40 + "z" * 80])
def test_el_slug_nunca_pasa_de_47(nombre: str) -> None:
    assert len(generar_slug(nombre, "K7M2QX")) <= 47


def test_el_codigo_usa_solo_el_alfabeto_y_tiene_seis_caracteres() -> None:
    for _ in range(200):
        codigo = generar_codigo()

        assert len(codigo) == 6
        assert set(codigo) <= set(ALFABETO)


def test_el_alfabeto_no_tiene_caracteres_ambiguos() -> None:
    assert set("01OIL").isdisjoint(ALFABETO)


def test_generar_codigo_respeta_el_largo_pedido() -> None:
    assert len(generar_codigo(10)) == 10
