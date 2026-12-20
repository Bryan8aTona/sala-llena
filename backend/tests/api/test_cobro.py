"""API de datos de cobro: `GET` y `PUT /api/admin/datos-cobro/` (spec 0004; RN-1, RN-3, RNF-10)."""

import json
from collections.abc import Callable
from typing import Any

import pytest
from rest_framework.test import APIClient

from sala_llena.aplicacion.cobro import guardar_datos_cobro
from sala_llena.datos.cobro import DatosCobro
from sala_llena.datos.cuentas import Cuenta

pytestmark = pytest.mark.django_db

RUTA = "/api/admin/datos-cobro/"
CLABE = "032180000118359719"
MENSAJE_NULO = "Este campo no puede quedar vacío."
MENSAJE_SIN_DATOS = "Aún no tienes datos de cobro."
MENSAJE_ILEGIBLE = "No pudimos leer los datos enviados."
MENSAJE_CSRF = "No pudimos verificar tu petición. Recarga la página e inténtalo de nuevo."
CAMPOS = {"banco", "titular", "cuenta_o_clabe", "instrucciones"}

Pedir = Callable[..., Any]


@pytest.fixture
def pedir(
    cuenta_a: Cuenta,
    cliente_de: Callable[[Cuenta], APIClient],
    token_csrf: Callable[[APIClient], str],
) -> Pedir:
    cliente = cliente_de(cuenta_a)
    token = token_csrf(cliente)

    def hacer(metodo: str, cuerpo: Any = None) -> Any:
        datos = "" if cuerpo is None else json.dumps(cuerpo)
        return cliente.generic(
            metodo, RUTA, datos, content_type="application/json", HTTP_X_CSRFTOKEN=token
        )

    return hacer


def valido(**cambios: Any) -> dict[str, Any]:
    datos = {"banco": "BBVA", "titular": "Ana López", "cuenta_o_clabe": CLABE}
    return {**datos, **cambios}


def errores(pedir: Pedir, cuerpo: Any) -> dict[str, Any]:
    respuesta = pedir("PUT", cuerpo)
    assert respuesta.status_code == 400, respuesta.content
    assert not DatosCobro.objects.exists()
    resultado: dict[str, Any] = respuesta.json()
    return resultado


# --- Ver y guardar -------------------------------------------------------------------------------


def test_get_sin_datos_da_404_con_su_mensaje(pedir: Pedir) -> None:  # RN-3
    respuesta = pedir("GET")

    assert respuesta.status_code == 404
    assert respuesta.json() == {"detail": MENSAJE_SIN_DATOS}


def test_put_y_luego_get_dan_los_datos_normalizados(pedir: Pedir) -> None:  # RN-3
    cuerpo = valido(cuenta_o_clabe="0321 8000-0118 3597 19", instrucciones="Usa tu referencia.")

    guardado = pedir("PUT", cuerpo)
    leido = pedir("GET")

    esperado = {
        "banco": "BBVA",
        "titular": "Ana López",
        "cuenta_o_clabe": CLABE,
        "instrucciones": "Usa tu referencia.",
    }
    assert guardado.status_code == 200
    assert guardado.json() == esperado
    assert leido.status_code == 200
    assert leido.json() == esperado


def test_la_respuesta_solo_tiene_los_cuatro_campos(pedir: Pedir) -> None:  # RN-1
    assert set(pedir("PUT", valido()).json()) == CAMPOS


def test_put_sin_instrucciones_las_deja_vacias(pedir: Pedir) -> None:  # RN-3
    pedir("PUT", valido(instrucciones="Anteriores."))

    respuesta = pedir("PUT", valido())

    assert respuesta.status_code == 200
    assert respuesta.json()["instrucciones"] == ""
    assert DatosCobro.objects.get().instrucciones == ""


def test_put_reemplaza_la_misma_fila(pedir: Pedir) -> None:  # RN-3
    pedir("PUT", valido())

    respuesta = pedir("PUT", valido(banco="Banorte", cuenta_o_clabe="4111 1111 1111 1111"))

    assert respuesta.status_code == 200
    assert DatosCobro.objects.count() == 1
    assert respuesta.json()["cuenta_o_clabe"] == "4111111111111111"


def test_mandar_los_mismos_datos_otra_vez_da_200(pedir: Pedir) -> None:  # RN-3
    primera = pedir("PUT", valido())
    segunda = pedir("PUT", valido())

    assert (primera.status_code, segunda.status_code) == (200, 200)
    assert primera.json() == segunda.json()
    assert DatosCobro.objects.count() == 1


def test_los_espacios_alrededor_se_quitan_y_los_saltos_internos_se_conservan(
    pedir: Pedir,
) -> None:  # RN-3
    cuerpo = valido(
        banco="  BBVA  ", titular="\tAna López\n", instrucciones="  Línea 1\nLínea 2\n\n  "
    )

    respuesta = pedir("PUT", cuerpo)

    assert respuesta.status_code == 200
    assert respuesta.json()["banco"] == "BBVA"
    assert respuesta.json()["titular"] == "Ana López"
    assert respuesta.json()["instrucciones"] == "Línea 1\nLínea 2"


def test_los_campos_desconocidos_se_ignoran(pedir: Pedir) -> None:  # RN-1
    cuerpo = valido(cuenta=999, id=7, otra_cosa="x")

    respuesta = pedir("PUT", cuerpo)

    assert respuesta.status_code == 200
    assert set(respuesta.json()) == CAMPOS


def test_los_limites_de_largo_se_aceptan(pedir: Pedir) -> None:  # RN-3
    cuerpo = valido(banco="B" * 80, titular="T" * 120, instrucciones="i" * 500)

    assert pedir("PUT", cuerpo).status_code == 200


# --- Mensajes de error ---------------------------------------------------------------------------


@pytest.mark.parametrize("valor", ["", "   ", "\n\t"])
def test_banco_vacio_o_solo_espacios(pedir: Pedir, valor: str) -> None:  # RN-3, RNF-10
    assert errores(pedir, valido(banco=valor)) == {"banco": ["Escribe el nombre del banco."]}


def test_banco_ausente(pedir: Pedir) -> None:  # RN-3, RNF-10
    cuerpo = valido()
    del cuerpo["banco"]

    assert errores(pedir, cuerpo) == {"banco": ["Escribe el nombre del banco."]}


def test_banco_de_mas_de_80(pedir: Pedir) -> None:  # RN-3, RNF-10
    assert errores(pedir, valido(banco="B" * 81)) == {
        "banco": ["El banco puede tener hasta 80 caracteres."]
    }


@pytest.mark.parametrize("valor", ["", "   "])
def test_titular_vacio_o_solo_espacios(pedir: Pedir, valor: str) -> None:  # RN-3, RNF-10
    assert errores(pedir, valido(titular=valor)) == {
        "titular": ["Escribe el nombre del titular de la cuenta."]
    }


def test_titular_ausente(pedir: Pedir) -> None:  # RN-3, RNF-10
    cuerpo = valido()
    del cuerpo["titular"]

    assert errores(pedir, cuerpo) == {"titular": ["Escribe el nombre del titular de la cuenta."]}


def test_titular_de_mas_de_120(pedir: Pedir) -> None:  # RN-3, RNF-10
    assert errores(pedir, valido(titular="T" * 121)) == {
        "titular": ["El nombre del titular puede tener hasta 120 caracteres."]
    }


@pytest.mark.parametrize("valor", ["", "   ", " - - ", "---"])
def test_cuenta_vacia_o_solo_espacios_y_guiones(pedir: Pedir, valor: str) -> None:  # RN-3, RNF-10
    assert errores(pedir, valido(cuenta_o_clabe=valor)) == {
        "cuenta_o_clabe": ["Escribe la cuenta, tarjeta o CLABE."]
    }


def test_cuenta_ausente(pedir: Pedir) -> None:  # RN-3, RNF-10
    cuerpo = valido()
    del cuerpo["cuenta_o_clabe"]

    assert errores(pedir, cuerpo) == {"cuenta_o_clabe": ["Escribe la cuenta, tarjeta o CLABE."]}


@pytest.mark.parametrize("valor", ["1234abcd56", "+525512345678", "1" * 51, "١٢٣٤٥٦٧٨٩٠"])
def test_cuenta_con_algo_que_no_es_digito_o_demasiado_larga(
    pedir: Pedir, valor: str
) -> None:  # RN-3, RNF-10
    assert errores(pedir, valido(cuenta_o_clabe=valor)) == {
        "cuenta_o_clabe": ["Usa solo números; puedes separarlos con espacios o guiones."]
    }


def test_cuenta_de_largo_invalido(pedir: Pedir) -> None:  # RN-3, RNF-10
    assert errores(pedir, valido(cuenta_o_clabe="1234 5678 9012")) == {
        "cuenta_o_clabe": [
            "Debe tener 10 u 11 dígitos (cuenta), 16 (tarjeta) o 18 (CLABE); tiene 12."
        ]
    }


def test_clabe_con_digito_verificador_invalido(pedir: Pedir) -> None:  # RN-3, RNF-10
    assert errores(pedir, valido(cuenta_o_clabe="032180000118359718")) == {
        "cuenta_o_clabe": ["Revisa la CLABE: no es válida."]
    }


def test_tarjeta_que_no_pasa_luhn(pedir: Pedir) -> None:  # RN-3, RNF-10
    assert errores(pedir, valido(cuenta_o_clabe="4111 1111 1111 1112")) == {
        "cuenta_o_clabe": ["Revisa el número de tarjeta: no es válido."]
    }


def test_instrucciones_de_mas_de_500(pedir: Pedir) -> None:  # RN-3, RNF-10
    assert errores(pedir, valido(instrucciones="i" * 501)) == {
        "instrucciones": ["Las instrucciones pueden tener hasta 500 caracteres."]
    }


@pytest.mark.parametrize("campo", ["banco", "titular", "cuenta_o_clabe", "instrucciones"])
def test_null_en_cualquier_campo(pedir: Pedir, campo: str) -> None:  # RNF-10
    assert errores(pedir, valido(**{campo: None})) == {campo: [MENSAJE_NULO]}


@pytest.mark.parametrize("campo", ["banco", "titular", "cuenta_o_clabe", "instrucciones"])
def test_un_valor_que_no_es_texto_se_rechaza(pedir: Pedir, campo: str) -> None:  # RNF-10
    respuesta = pedir("PUT", valido(**{campo: ["a"]}))

    assert respuesta.status_code == 400
    assert list(respuesta.json()) == [campo]
    assert not DatosCobro.objects.exists()


@pytest.mark.parametrize("campo", ["banco", "titular", "instrucciones"])
def test_un_caracter_nulo_se_rechaza_en_español(pedir: Pedir, campo: str) -> None:  # RNF-10
    respuesta = pedir("PUT", valido(**{campo: "a\x00b"}))

    assert respuesta.status_code == 400
    assert list(respuesta.json()) == [campo]
    assert respuesta.json()[campo] == ["Caracteres nulos no están permitidos."]
    assert not DatosCobro.objects.exists()


def test_varios_errores_salen_juntos(pedir: Pedir) -> None:  # RN-3, RNF-10
    cuerpo = valido(banco=" ", cuenta_o_clabe="032180000118359718", instrucciones="i" * 501)

    assert errores(pedir, cuerpo) == {
        "banco": ["Escribe el nombre del banco."],
        "cuenta_o_clabe": ["Revisa la CLABE: no es válida."],
        "instrucciones": ["Las instrucciones pueden tener hasta 500 caracteres."],
    }


def test_si_el_serializer_rechaza_la_forma_el_dominio_no_corre(pedir: Pedir) -> None:  # RN-3
    # 51 caracteres es un error de forma: sale el de «solo números», no uno del dominio.
    resultado = errores(pedir, valido(cuenta_o_clabe="1" * 51))

    assert resultado == {
        "cuenta_o_clabe": ["Usa solo números; puedes separarlos con espacios o guiones."]
    }


@pytest.mark.parametrize("cuerpo", [[], "texto", 5, None])
def test_un_cuerpo_que_no_es_objeto_da_400(pedir: Pedir, cuerpo: Any) -> None:
    respuesta = pedir("PUT", cuerpo if cuerpo is not None else "null")

    assert respuesta.status_code == 400
    assert respuesta.json() == {"detail": MENSAJE_ILEGIBLE}


def test_un_400_no_cambia_lo_guardado(pedir: Pedir) -> None:  # RN-3
    pedir("PUT", valido())

    respuesta = pedir("PUT", valido(banco="Banorte", cuenta_o_clabe="123"))

    assert respuesta.status_code == 400
    assert DatosCobro.objects.get().banco == "BBVA"


# --- Métodos, sesión y CSRF ----------------------------------------------------------------------


@pytest.mark.parametrize("metodo", ["POST", "PATCH", "DELETE"])
def test_los_demas_metodos_dan_405(pedir: Pedir, metodo: str) -> None:
    pedir("PUT", valido())

    respuesta = pedir(metodo, valido())

    assert respuesta.status_code == 405
    assert DatosCobro.objects.count() == 1


@pytest.mark.parametrize("metodo", ["GET", "PUT"])
def test_sin_sesion_da_401(metodo: str) -> None:  # RN-1
    cliente = APIClient(enforce_csrf_checks=True)

    respuesta = cliente.generic(metodo, RUTA, "", content_type="application/json")

    assert respuesta.status_code == 401


def test_sin_csrf_el_put_da_403(
    cuenta_a: Cuenta, cliente_de: Callable[[Cuenta], APIClient]
) -> None:
    cliente = cliente_de(cuenta_a)

    respuesta = cliente.put(RUTA, valido(), format="json")

    assert respuesta.status_code == 403
    assert respuesta.json() == {"detail": MENSAJE_CSRF}
    assert not DatosCobro.objects.exists()


def test_la_ruta_no_recibe_identificadores(pedir: Pedir, cuenta_b: Cuenta) -> None:  # RN-1
    # Una `cuenta` en el cuerpo no manda: los datos son de la cuenta de la sesión.
    respuesta = pedir("PUT", valido(cuenta=cuenta_b.pk))

    assert respuesta.status_code == 200
    assert not DatosCobro.objects.filter(cuenta=cuenta_b).exists()
    assert DatosCobro.objects.get().cuenta.username == "ana"


def test_get_solo_ve_los_de_la_cuenta_de_la_sesion(pedir: Pedir, cuenta_b: Cuenta) -> None:  # RN-1
    guardar_datos_cobro(
        cuenta_b, banco="Banorte", titular="Beto", cuenta_o_clabe="1234567890", instrucciones=""
    )

    assert pedir("GET").status_code == 404
