"""RN-29: texto normalizado para buscar por nombre sin distinguir mayúsculas ni acentos."""

import pytest

from sala_llena.dominio.texto import normalizar_texto


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Luz Peña", "luz pena"),
        ("LUZ PEÑA", "luz pena"),
        ("José Ángel Güemes", "jose angel guemes"),
        ("  Ana \t  María \n", "ana maria"),
        ("Jose\u0301", "jose"),  # acento ya separado
        ("Straße", "strasse"),
        ("", ""),
    ],
)
def test_normalizar_texto(texto: str, esperado: str) -> None:  # RN-29
    assert normalizar_texto(texto) == esperado


@pytest.mark.parametrize("caracter", ["ß", "ﬃ", "한", "ǰ", "İ"])
def test_nunca_crece_a_mas_del_triple(caracter: str) -> None:  # RN-29
    """La columna `nombre_normalizado` mide 360: el triple de un nombre de 120."""
    assert len(normalizar_texto(caracter * 120)) <= 360
