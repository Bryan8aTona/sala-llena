"""API de gastos: `GET` y `POST /api/admin/eventos/{id}/gastos/`, `PATCH .../{gasto_id}/` y
`anular` (spec 0007; RN-1, RN-7, RNF-8, RNF-10)."""

import json
from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest
from rest_framework.test import APIClient

from sala_llena.aplicacion.eventos import crear_evento
from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento
from sala_llena.datos.gastos import Gasto

pytestmark = pytest.mark.django_db

CLAVE = "11111111-1111-4111-8111-111111111111"
OTRA_CLAVE = "22222222-2222-4222-8222-222222222222"
MENSAJE_CLAVE = "No pudimos identificar este gasto. Recarga la página."
MENSAJE_CONCEPTO = "Escribe el concepto del gasto."
MENSAJE_CONCEPTO_LARGO = "El concepto puede tener hasta 120 caracteres."
MENSAJE_MONTO = "Escribe un monto válido, por ejemplo 1500.00."
MENSAJE_CERO = "El monto debe ser mayor que cero."
MENSAJE_DECIMALES = "Usa como máximo dos decimales."
MENSAJE_ALTO = "El monto es demasiado alto."
MENSAJE_ANULADO = "Este gasto está anulado y ya no se puede editar."
MENSAJE_OTROS_DATOS = "Este gasto ya se registró con otros datos."
MENSAJE_CSRF = "No pudimos verificar tu petición. Recarga la página e inténtalo de nuevo."

Pedir = Callable[..., Any]


@pytest.fixture
def evento(cuenta_a: Cuenta) -> Evento:
    return crear_evento(cuenta_a, nombre="Función", precio_base=Decimal("150.00"))


@pytest.fixture
def pedir(
    cuenta_a: Cuenta,
    cliente_de: Callable[[Cuenta], APIClient],
    token_csrf: Callable[[APIClient], str],
) -> Pedir:
    cliente = cliente_de(cuenta_a)
    token = token_csrf(cliente)

    def hacer(metodo: str, url: str, cuerpo: Any = None) -> Any:
        datos = "" if cuerpo is None else json.dumps(cuerpo)
        return cliente.generic(
            metodo, url, datos, content_type="application/json", HTTP_X_CSRFTOKEN=token
        )

    return hacer


def ruta(evento: Evento, gasto_id: int | None = None) -> str:
    base = f"/api/admin/eventos/{evento.pk}/gastos/"
    return base if gasto_id is None else f"{base}{gasto_id}/"


def ruta_anular(evento: Evento, gasto_id: int) -> str:
    return f"{ruta(evento, gasto_id)}anular/"


def gasto(**cambios: Any) -> dict[str, Any]:
    return {"clave": CLAVE, "concepto": "Renta", "monto": "5000", **cambios}


def agregado(pedir: Pedir, evento: Evento, **cambios: Any) -> int:
    respuesta = pedir("POST", ruta(evento), gasto(**cambios))
    assert respuesta.status_code == 201, respuesta.content
    return int(respuesta.json()["id"])


def test_agregar_listar_editar_y_anular(pedir: Pedir, evento: Evento) -> None:  # RN-7, RNF-8
    assert pedir("GET", ruta(evento)).json() == {"gastos": [], "total": "0.00"}

    creado = pedir("POST", ruta(evento), gasto(concepto="  Renta "))

    assert creado.status_code == 201, creado.content
    renta = creado.json()["id"]
    esperado = {"id": renta, "concepto": "Renta", "monto": "5000.00", "anulado": False}
    assert creado.json() == esperado
    repetido = pedir("POST", ruta(evento), gasto())
    assert (repetido.status_code, repetido.json()) == (200, esperado)

    # El monto también llega como número.
    sonido = agregado(pedir, evento, clave=OTRA_CLAVE, concepto="Sonido", monto=0.1)
    listado = pedir("GET", ruta(evento))
    assert listado.status_code == 200
    assert [x["id"] for x in listado.json()["gastos"]] == [sonido, renta]
    assert listado.json()["total"] == "5000.10"

    editado = pedir("PATCH", ruta(evento, renta), {"monto": "5500.55"})
    assert editado.status_code == 200, editado.content
    assert editado.json() == {**esperado, "monto": "5500.55"}

    for _ in range(2):
        anulado = pedir("POST", ruta_anular(evento, sonido))
        assert anulado.status_code == 200, anulado.content
        assert anulado.json()["anulado"] is True
    assert pedir("GET", ruta(evento)).json() == {
        "gastos": [{**esperado, "monto": "5500.55"}],
        "total": "5500.55",
    }


@pytest.mark.parametrize("cuerpo", [{}, None])
def test_editar_sin_campos_no_cambia_nada(  # RN-7
    pedir: Pedir, evento: Evento, cuerpo: Any
) -> None:
    renta = agregado(pedir, evento)

    respuesta = pedir("PATCH", ruta(evento, renta), cuerpo)

    assert respuesta.status_code == 200, respuesta.content
    assert respuesta.json()["monto"] == "5000.00"


@pytest.mark.parametrize(
    ("cambios", "campo", "mensaje"),
    [
        ({"clave": None}, "clave", MENSAJE_CLAVE),
        ({"clave": "no-es-uuid"}, "clave", MENSAJE_CLAVE),
        ({"clave": 7}, "clave", MENSAJE_CLAVE),
        ({"concepto": None}, "concepto", MENSAJE_CONCEPTO),
        ({"concepto": ""}, "concepto", MENSAJE_CONCEPTO),
        ({"concepto": "   "}, "concepto", MENSAJE_CONCEPTO),
        ({"concepto": ["Renta"]}, "concepto", MENSAJE_CONCEPTO),
        ({"concepto": "x" * 121}, "concepto", MENSAJE_CONCEPTO_LARGO),
        ({"monto": None}, "monto", MENSAJE_MONTO),
        ({"monto": ""}, "monto", MENSAJE_MONTO),
        ({"monto": "1,500"}, "monto", MENSAJE_MONTO),
        ({"monto": "$1500"}, "monto", MENSAJE_MONTO),
        ({"monto": True}, "monto", MENSAJE_MONTO),
        ({"monto": "NaN"}, "monto", MENSAJE_MONTO),
        ({"monto": "9" * 2000}, "monto", MENSAJE_MONTO),
        ({"monto": "0"}, "monto", MENSAJE_CERO),
        ({"monto": -5}, "monto", MENSAJE_CERO),
        ({"monto": "1500.555"}, "monto", MENSAJE_DECIMALES),
        ({"monto": "0.00000000001"}, "monto", MENSAJE_DECIMALES),
        ({"monto": "100000000"}, "monto", MENSAJE_ALTO),
        ({"monto": "1e20"}, "monto", MENSAJE_ALTO),
    ],
)
def test_cada_400_al_agregar_dice_que_corregir(  # RN-7, RNF-8, RNF-10
    pedir: Pedir, evento: Evento, cambios: dict[str, Any], campo: str, mensaje: str
) -> None:
    respuesta = pedir("POST", ruta(evento), gasto(**cambios))

    assert respuesta.status_code == 400, respuesta.content
    assert respuesta.json() == {campo: [mensaje]}
    assert not Gasto.objects.exists()


def test_los_errores_de_todos_los_campos_salen_juntos(  # RN-7, RNF-10
    pedir: Pedir, evento: Evento
) -> None:
    respuesta = pedir("POST", ruta(evento), {"monto": "0", "concepto": " "})

    assert respuesta.json() == {
        "clave": [MENSAJE_CLAVE],
        "concepto": [MENSAJE_CONCEPTO],
        "monto": [MENSAJE_CERO],
    }


@pytest.mark.parametrize(
    ("cuerpo", "campo", "mensaje"),
    [
        ({"concepto": ""}, "concepto", MENSAJE_CONCEPTO),
        ({"concepto": None}, "concepto", MENSAJE_CONCEPTO),
        ({"monto": None}, "monto", MENSAJE_MONTO),
        ({"monto": "0"}, "monto", MENSAJE_CERO),
        ({"monto": "1.555"}, "monto", MENSAJE_DECIMALES),
    ],
)
def test_cada_400_al_editar_dice_que_corregir(  # RN-7, RNF-10
    pedir: Pedir, evento: Evento, cuerpo: dict[str, Any], campo: str, mensaje: str
) -> None:
    renta = agregado(pedir, evento)

    respuesta = pedir("PATCH", ruta(evento, renta), cuerpo)

    assert respuesta.status_code == 400, respuesta.content
    assert respuesta.json() == {campo: [mensaje]}
    assert Gasto.objects.get().monto == Decimal("5000.00")


def test_la_clave_con_otros_datos_responde_409_con_el_guardado(  # RN-7
    pedir: Pedir, evento: Evento
) -> None:
    renta = agregado(pedir, evento)

    respuesta = pedir("POST", ruta(evento), gasto(monto="5500"))

    assert respuesta.status_code == 409
    assert respuesta.json() == {
        "detail": MENSAJE_OTROS_DATOS,
        "gasto": {"id": renta, "concepto": "Renta", "monto": "5000.00", "anulado": False},
    }


def test_editar_un_anulado_responde_409(pedir: Pedir, evento: Evento) -> None:  # RN-7
    renta = agregado(pedir, evento)
    pedir("POST", ruta_anular(evento, renta))

    respuesta = pedir("PATCH", ruta(evento, renta), {"monto": "1"})

    assert respuesta.status_code == 409
    assert respuesta.json() == {
        "detail": MENSAJE_ANULADO,
        "gasto": {"id": renta, "concepto": "Renta", "monto": "5000.00", "anulado": True},
    }


def test_el_total_puede_pasar_del_monto_maximo(pedir: Pedir, evento: Evento) -> None:  # RNF-8
    for clave in (CLAVE, OTRA_CLAVE):
        agregado(pedir, evento, clave=clave, monto="99999999.99")

    respuesta = pedir("GET", ruta(evento))

    assert respuesta.status_code == 200
    assert respuesta.json()["total"] == "199999999.98"


def test_un_gasto_de_otro_evento_no_se_encuentra(  # RN-1
    pedir: Pedir, evento: Evento, cuenta_a: Cuenta
) -> None:
    renta = agregado(pedir, evento)
    otro = crear_evento(cuenta_a, nombre="Otra", precio_base=Decimal("1"))

    for respuesta in (
        pedir("PATCH", ruta(otro, renta), {"monto": "1"}),
        pedir("POST", ruta_anular(otro, renta)),
    ):
        assert (respuesta.status_code, respuesta.json()) == (404, {"detail": "No encontrado."})


def test_no_se_puede_borrar(pedir: Pedir, evento: Evento) -> None:  # RN-31
    renta = agregado(pedir, evento)

    for url in (ruta(evento), ruta(evento, renta), ruta_anular(evento, renta)):
        assert pedir("DELETE", url).status_code == 405, url
    assert Gasto.objects.count() == 1


def test_sin_token_csrf_no_se_escribe(  # RN-1
    evento: Evento, cuenta_a: Cuenta, cliente_de: Callable[[Cuenta], APIClient]
) -> None:
    respuesta = cliente_de(cuenta_a).post(ruta(evento), gasto(), format="json")

    assert (respuesta.status_code, respuesta.json()) == (403, {"detail": MENSAJE_CSRF})
    assert not Gasto.objects.exists()
