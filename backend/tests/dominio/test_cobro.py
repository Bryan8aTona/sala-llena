"""Validación del número de cobro: normalización, largos, CLABE y Luhn (RN-3). Sin base."""

import pytest

from sala_llena.dominio.cobro import (
    DatosCobroInvalidos,
    clabe_valida,
    luhn_valido,
    normalizar_cuenta,
    validar_cuenta,
)

CLABE = "032180000118359719"
OTRA_CLABE = "002180012345678906"
TARJETA = "4111111111111111"
MENSAJE_VACIO = "Escribe la cuenta, tarjeta o CLABE."
MENSAJE_SOLO_NUMEROS = "Usa solo números; puedes separarlos con espacios o guiones."


def errores_de(texto: str) -> dict[str, str]:
    with pytest.raises(DatosCobroInvalidos) as error:
        validar_cuenta(texto)
    return error.value.errores


# --- Normalización -------------------------------------------------------------------------------


def test_normalizar_quita_espacios_y_guiones() -> None:  # RN-3
    assert normalizar_cuenta("032 180-000118 359719") == CLABE


def test_normalizar_quita_tabuladores_y_saltos_de_linea() -> None:  # RN-3
    assert normalizar_cuenta("0321\t8000\n0118\r\n359719 ") == CLABE


def test_normalizar_no_toca_lo_que_no_es_separador() -> None:  # RN-3
    assert normalizar_cuenta("12.34+ab") == "12.34+ab"


# --- Largos --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "numero",
    [
        "1234567890",  # cuenta de 10
        "12345678901",  # cuenta de 11
        TARJETA,  # tarjeta de 16 con Luhn válido
        CLABE,  # CLABE de 18
    ],
)
def test_los_largos_validos_se_aceptan(numero: str) -> None:  # RN-3
    assert validar_cuenta(numero) == numero


@pytest.mark.parametrize("largo", [9, 12, 15, 17, 19])
def test_los_demas_largos_se_rechazan_con_el_numero_de_digitos(largo: int) -> None:  # RN-3
    assert errores_de("1" * largo) == {
        "cuenta_o_clabe": (
            f"Debe tener 10 u 11 dígitos (cuenta), 16 (tarjeta) o 18 (CLABE); tiene {largo}."
        )
    }


def test_validar_devuelve_los_digitos_normalizados() -> None:  # RN-3
    assert validar_cuenta("0321 8000 0118 3597 19") == CLABE
    assert validar_cuenta("032-180-000118359719") == CLABE


# --- CLABE ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("clabe", [CLABE, OTRA_CLABE])
def test_clabes_conocidas_son_validas(clabe: str) -> None:  # RN-3
    assert clabe_valida(clabe)
    assert validar_cuenta(clabe) == clabe


@pytest.mark.parametrize("clabe", [CLABE, OTRA_CLABE])
@pytest.mark.parametrize("posicion", range(18))
def test_cambiar_cualquier_digito_invalida_la_clabe(clabe: str, posicion: int) -> None:  # RN-3
    for otro in "0123456789":
        if otro == clabe[posicion]:
            continue
        cambiada = clabe[:posicion] + otro + clabe[posicion + 1 :]
        assert not clabe_valida(cambiada), cambiada


def test_intercambiar_dos_digitos_vecinos_distintos_invalida_la_clabe() -> None:  # RN-3
    # Los dígitos 4 y 5 de la primera CLABE son «18»: se intercambian por «81».
    assert not clabe_valida(CLABE[:3] + "81" + CLABE[5:])
    assert errores_de(CLABE[:3] + "81" + CLABE[5:]) == {
        "cuenta_o_clabe": "Revisa la CLABE: no es válida."
    }


def test_una_clabe_invalida_se_rechaza_con_su_mensaje() -> None:  # RN-3
    assert errores_de("032180000118359718") == {"cuenta_o_clabe": "Revisa la CLABE: no es válida."}


# --- Tarjeta -------------------------------------------------------------------------------------


def test_luhn_acepta_una_tarjeta_valida() -> None:  # RN-3
    assert luhn_valido(TARJETA)


def test_luhn_rechaza_una_tarjeta_con_un_digito_cambiado() -> None:  # RN-3
    assert not luhn_valido("4111111111111112")


def test_una_tarjeta_que_no_pasa_luhn_se_rechaza_con_su_mensaje() -> None:  # RN-3
    assert errores_de("4111111111111112") == {
        "cuenta_o_clabe": "Revisa el número de tarjeta: no es válido."
    }


def test_una_tarjeta_con_separadores_se_acepta_y_se_guarda_sin_ellos() -> None:  # RN-3
    assert validar_cuenta("4111 1111-1111 1111") == TARJETA


# --- Cuenta de 10 u 11 dígitos: sin dígito verificador ------------------------------------------


def test_una_cuenta_de_10_u_11_digitos_no_lleva_dig_verificador() -> None:  # RN-3
    assert validar_cuenta("0000000000") == "0000000000"
    assert validar_cuenta("99999999999") == "99999999999"


# --- Caracteres no permitidos y vacío -------------------------------------------------------------


@pytest.mark.parametrize(
    "texto",
    [
        "12345abcde",
        "+521234567890",
        "1234.567890",
        "١٢٣٤٥٦٧٨٩٠",
        "1234567890x",
        "1234567890\u00ad1",
    ],
)
def test_lo_que_no_es_digito_ascii_se_rechaza(texto: str) -> None:  # RN-3
    assert errores_de(texto) == {"cuenta_o_clabe": MENSAJE_SOLO_NUMEROS}


@pytest.mark.parametrize("texto", ["", "   ", " - - ", "\t\n", "---"])
def test_vacio_o_solo_separadores_pide_escribir_el_numero(texto: str) -> None:  # RN-3
    assert errores_de(texto) == {"cuenta_o_clabe": MENSAJE_VACIO}


def test_el_error_lleva_solo_el_campo_de_la_cuenta() -> None:  # RN-3
    error = DatosCobroInvalidos({"cuenta_o_clabe": "x"})

    assert error.errores == {"cuenta_o_clabe": "x"}
