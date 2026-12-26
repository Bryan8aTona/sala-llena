"""RN-16: el teléfono se normaliza a 10 dígitos."""

import pytest

from sala_llena.dominio.telefono import TelefonoInvalido, normalizar_telefono


@pytest.mark.parametrize(
    "texto",
    [
        "55 1234 5678",
        "+52 5512345678",
        "(55)1234-5678",
        "+52 1 55 1234 5678",
        "5215512345678",
        "525512345678",
        "+52 (55) 1234-5678",
        "\u00a055\u00a01234\t5678\n",  # espacios de no separación y de otros tipos
        "\u202a+52 55 1234 5678\u202c",  # copiado de contactos: marcas de dirección invisibles
        "\u200e55\u20111234\u20135678",  # guion de no separación y guion corto tipográfico
    ],
)
def test_formas_de_escribir_el_mismo_telefono(texto: str) -> None:  # RN-16
    assert normalizar_telefono(texto) == "5512345678"


def test_un_numero_de_diez_digitos_que_empieza_con_52_no_se_toca() -> None:  # RN-16
    assert normalizar_telefono("5212345678") == "5212345678"


def test_tras_mas_52_un_numero_de_diez_digitos_que_empieza_con_1_no_se_recorta() -> None:  # RN-16
    assert normalizar_telefono("+52 1234567890") == "1234567890"


@pytest.mark.parametrize(
    "texto",
    [
        "",
        "   ",
        "551234567",  # 9 dígitos
        "55123456789",  # 11 dígitos
        "+52 55 1234 567",
        "55 1234 567a",
        "+1 555 123 4567",
        "55.1234.5678",
        "٥٥١٢٣٤٥٦٧٨",  # dígitos de otro alfabeto
        "５５１２３４５６７８",  # dígitos de ancho completo
    ],
)
def test_lo_que_no_queda_en_diez_digitos_se_rechaza(texto: str) -> None:  # RN-16
    with pytest.raises(TelefonoInvalido):
        normalizar_telefono(texto)
