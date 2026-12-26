"""API de ventas manuales: `GET` y `POST /api/admin/eventos/{id}/ventas/` y `anular` (spec 0006;
RN-1, RN-14, RN-16, RN-26, RNF-8, RNF-10)."""

import json
from collections.abc import Callable
from datetime import datetime
from decimal import Decimal
from typing import Any

import pytest
from rest_framework.test import APIClient

from sala_llena.aplicacion import ventas as casos
from sala_llena.aplicacion.eventos import crear_evento
from sala_llena.datos.apartados import Apartado
from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento
from sala_llena.datos.lugares import Lugar
from sala_llena.dominio.lugares import Ocupacion

pytestmark = pytest.mark.django_db

CLAVE = "11111111-1111-4111-8111-111111111111"
OTRA_CLAVE = "22222222-2222-4222-8222-222222222222"
MENSAJE_CLAVE = "No pudimos identificar esta venta. Recarga la página."
MENSAJE_TIPO = "Elige el tipo de venta: efectivo o cortesía."
MENSAJE_NOMBRE = "Escribe el nombre de la persona."
MENSAJE_NOMBRE_LARGO = "El nombre puede tener hasta 120 caracteres."
MENSAJE_TELEFONO = "Escribe un teléfono de 10 dígitos."
MENSAJE_ELIGE = "Elige al menos un lugar."
MENSAJE_REPETIDO = "Elegiste el mismo lugar dos veces."
MENSAJE_NO_EXISTE = "Un lugar que elegiste ya no existe. Recarga la página."
MENSAJE_CANTIDAD = "Escribe una cantidad de lugares, de 1 a 1,000."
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


def ruta(evento: Evento) -> str:
    return f"/api/admin/eventos/{evento.pk}/ventas/"


def ruta_anular(evento: Evento, venta_id: int) -> str:
    return f"{ruta(evento)}{venta_id}/anular/"


@pytest.fixture
def numerada(pedir: Pedir, evento: Evento) -> dict[str, int]:
    """A1 ($150), A2 ($200) y A3 ($150). Devuelve sus `id` por etiqueta."""
    lugares = [
        {"fila": 0, "columna": 0, "etiqueta": "A1"},
        {"fila": 0, "columna": 1, "etiqueta": "A2", "precio": "200"},
        {"fila": 0, "columna": 2, "etiqueta": "A3"},
    ]
    respuesta = pedir(
        "PUT",
        f"/api/admin/eventos/{evento.pk}/lugares/",
        {"modalidad": "numerada", "filas": 1, "columnas": 3, "lugares": lugares},
    )
    assert respuesta.status_code == 200, respuesta.content
    return {x["etiqueta"]: x["id"] for x in respuesta.json()["lugares"]}


@pytest.fixture
def general(pedir: Pedir, evento: Evento) -> None:
    respuesta = pedir(
        "PUT", f"/api/admin/eventos/{evento.pk}/lugares/", {"modalidad": "general", "cupo": 3}
    )
    assert respuesta.status_code == 200, respuesta.content


def venta(**cambios: Any) -> dict[str, Any]:
    cuerpo = {"clave": CLAVE, "tipo": "efectivo", "nombre": "Luz Peña", "cantidad": 1}
    return {**cuerpo, **cambios}


def rechazo(pedir: Pedir, evento: Evento, cuerpo: Any) -> Any:
    respuesta = pedir("POST", ruta(evento), cuerpo)
    assert respuesta.status_code == 400, respuesta.content
    assert not Apartado.objects.exists()
    return respuesta.json()


def test_registrar_listar_y_anular(  # RN-26, RNF-8
    pedir: Pedir, evento: Evento, numerada: dict[str, int]
) -> None:
    cuerpo = venta(
        nombre="  Luz Peña ",
        telefono="+52 1 55 1234 5678",
        lugares=[numerada["A2"], numerada["A1"]],
        cantidad="se ignora",
    )

    creada = pedir("POST", ruta(evento), cuerpo)

    assert creada.status_code == 201, creada.content
    apartado = Apartado.objects.get()
    esperada = {
        "id": apartado.pk,
        "tipo": "efectivo",
        "estado": "pagado",
        "referencia": apartado.referencia,
        "nombre": "Luz Peña",
        "telefono": "5512345678",
        "cantidad": 2,
        "lugares": [
            {"id": numerada["A1"], "etiqueta": "A1", "precio": "150.00"},
            {"id": numerada["A2"], "etiqueta": "A2", "precio": "200.00"},
        ],
        "total": "350.00",
        "creado_en": creada.json()["creado_en"],
    }
    assert creada.json() == esperada

    repetida = pedir("POST", ruta(evento), cuerpo)
    assert (repetida.status_code, repetida.json()) == (200, esperada)
    assert pedir("GET", ruta(evento)).json() == [esperada]

    for _ in range(2):  # anular dos veces responde igual
        anulada = pedir("POST", ruta_anular(evento, apartado.pk))
        assert (anulada.status_code, anulada.json()) == (200, {**esperada, "estado": "cancelado"})
    assert pedir("GET", ruta(evento)).json() == []


def test_venta_de_entrada_general(pedir: Pedir, evento: Evento, general: None) -> None:  # RN-26
    cuerpo = venta(tipo="cortesia", telefono=None, cantidad=2, lugares="se ignora")

    respuesta = pedir("POST", ruta(evento), cuerpo)

    assert respuesta.status_code == 201, respuesta.content
    datos = respuesta.json()
    assert (datos["cantidad"], datos["lugares"], datos["total"], datos["telefono"]) == (
        2,
        [],
        "0.00",
        None,
    )


def test_un_total_que_no_cabe_en_un_precio_se_responde_completo(  # RNF-8
    pedir: Pedir, evento: Evento, general: None
) -> None:
    pedir("PATCH", f"/api/admin/eventos/{evento.pk}/", {"precio_base": "99999999.99"})

    respuesta = pedir("POST", ruta(evento), venta(cantidad=3))

    assert respuesta.status_code == 201, respuesta.content
    assert respuesta.json()["total"] == "299999999.97"
    assert pedir("GET", ruta(evento)).json()[0]["total"] == "299999999.97"


@pytest.mark.parametrize(
    ("cambios", "errores"),
    [
        ({"clave": None}, {"clave": [MENSAJE_CLAVE]}),
        ({"clave": ""}, {"clave": [MENSAJE_CLAVE]}),
        ({"clave": "no-es-uuid"}, {"clave": [MENSAJE_CLAVE]}),
        ({"clave": 7}, {"clave": [MENSAJE_CLAVE]}),
        ({"clave": True}, {"clave": [MENSAJE_CLAVE]}),
        ({"clave": ["x"]}, {"clave": [MENSAJE_CLAVE]}),
        ({"tipo": None}, {"tipo": [MENSAJE_TIPO]}),
        ({"tipo": ""}, {"tipo": [MENSAJE_TIPO]}),
        ({"tipo": "transferencia"}, {"tipo": [MENSAJE_TIPO]}),
        ({"nombre": None}, {"nombre": [MENSAJE_NOMBRE]}),
        ({"nombre": "   "}, {"nombre": [MENSAJE_NOMBRE]}),
        ({"nombre": ["Luz"]}, {"nombre": [MENSAJE_NOMBRE]}),
        ({"nombre": "a" * 121}, {"nombre": [MENSAJE_NOMBRE_LARGO]}),
        ({"telefono": "123"}, {"telefono": [MENSAJE_TELEFONO]}),
        ({"telefono": ["5512345678"]}, {"telefono": [MENSAJE_TELEFONO]}),
    ],
)
def test_mensajes_de_los_datos_de_la_persona(  # RN-16, RN-26, RNF-10
    pedir: Pedir,
    evento: Evento,
    general: None,
    cambios: dict[str, Any],
    errores: dict[str, Any],
) -> None:
    assert rechazo(pedir, evento, venta(**cambios)) == errores


def test_sin_ningun_dato_se_juntan_los_errores(pedir: Pedir, evento: Evento) -> None:  # RNF-10
    assert rechazo(pedir, evento, {}) == {
        "clave": [MENSAJE_CLAVE],
        "tipo": [MENSAJE_TIPO],
        "nombre": [MENSAJE_NOMBRE],
    }


@pytest.mark.parametrize("telefono", ["", "   ", None])
def test_el_telefono_vacio_es_sin_telefono(  # RN-16
    pedir: Pedir, evento: Evento, general: None, telefono: str | None
) -> None:
    respuesta = pedir("POST", ruta(evento), venta(telefono=telefono))

    assert respuesta.status_code == 201, respuesta.content
    assert respuesta.json()["telefono"] is None


@pytest.mark.parametrize(
    ("lugares", "mensaje"),
    [
        (None, MENSAJE_ELIGE),
        ([], MENSAJE_ELIGE),
        ("A1", MENSAJE_NO_EXISTE),
        (7, MENSAJE_NO_EXISTE),
        (["1"], MENSAJE_NO_EXISTE),
        ([1.5], MENSAJE_NO_EXISTE),
        ([True], MENSAJE_NO_EXISTE),
        ([None], MENSAJE_NO_EXISTE),
        ([10**30], MENSAJE_NO_EXISTE),
        (list(range(1, 2502)), MENSAJE_NO_EXISTE),
        (["A1", "A1"], MENSAJE_NO_EXISTE),
        ("repetido", MENSAJE_REPETIDO),
    ],
)
def test_mensajes_de_los_lugares(  # RN-26, RNF-10
    pedir: Pedir, evento: Evento, numerada: dict[str, int], lugares: Any, mensaje: str
) -> None:
    if lugares == "repetido":
        lugares = [numerada["A1"], numerada["A1"]]

    assert rechazo(pedir, evento, venta(lugares=lugares)) == {"lugares": [mensaje]}


def test_sin_lugares_en_numerada(pedir: Pedir, evento: Evento, numerada: dict[str, int]) -> None:
    assert rechazo(pedir, evento, venta()) == {"lugares": [MENSAJE_ELIGE]}  # RN-26


@pytest.mark.parametrize("cantidad", [None, 0, -1, 1001, 2.5, "dos", True, [1]])
def test_mensaje_de_la_cantidad(  # RN-10, RNF-10
    pedir: Pedir, evento: Evento, general: None, cantidad: Any
) -> None:
    assert rechazo(pedir, evento, venta(cantidad=cantidad)) == {"cantidad": [MENSAJE_CANTIDAD]}


def conflicto(pedir: Pedir, evento: Evento, cuerpo: Any) -> Any:
    antes = Apartado.objects.count()
    respuesta = pedir("POST", ruta(evento), cuerpo)
    assert respuesta.status_code == 409, respuesta.content
    assert Apartado.objects.count() == antes
    return respuesta.json()


def test_409_sin_lugares_configurados(pedir: Pedir, evento: Evento) -> None:  # RN-26
    assert conflicto(pedir, evento, venta()) == {
        "detail": "Configura los lugares del evento.",
        "lugares": [],
        "venta": None,
    }


def test_409_con_los_lugares_ocupados(  # RN-14
    pedir: Pedir, evento: Evento, numerada: dict[str, int]
) -> None:
    ocupados = [numerada["A1"], numerada["A2"]]
    assert pedir("POST", ruta(evento), venta(lugares=ocupados)).status_code == 201

    respuesta = conflicto(
        pedir, evento, venta(clave=OTRA_CLAVE, lugares=[numerada["A3"], *ocupados])
    )

    assert respuesta == {
        "detail": "Ya están ocupados: A1 y A2.",
        "lugares": ocupados,
        "venta": None,
    }


@pytest.mark.parametrize(
    ("vendidos", "mensaje"),
    [
        (0, "Solo quedan 3 lugares libres."),
        (2, "Solo queda 1 lugar libre."),
        (3, "Ya no quedan lugares libres."),
    ],
)
def test_409_sin_lugares_suficientes(  # RN-14
    pedir: Pedir, evento: Evento, general: None, vendidos: int, mensaje: str
) -> None:
    if vendidos:
        assert pedir("POST", ruta(evento), venta(cantidad=vendidos)).status_code == 201

    assert conflicto(pedir, evento, venta(clave=OTRA_CLAVE, cantidad=4)) == {
        "detail": mensaje,
        "lugares": [],
        "venta": None,
    }


def test_409_si_el_indice_unico_rechaza_el_lugar(  # RN-14, ADR 0004
    pedir: Pedir, evento: Evento, numerada: dict[str, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    assert pedir("POST", ruta(evento), venta(lugares=[numerada["A1"]])).status_code == 201

    def nada_ocupado(evento: Evento, ahora: datetime) -> Ocupacion:
        return Ocupacion(frozenset(), tiene_apartados=False)

    monkeypatch.setattr(casos, "ocupacion_de", nada_ocupado)

    assert conflicto(pedir, evento, venta(clave=OTRA_CLAVE, lugares=[numerada["A1"]])) == {
        "detail": "Un lugar que elegiste ya no está libre. Recarga la página.",
        "lugares": [],
        "venta": None,
    }


def test_409_con_la_misma_clave_y_otros_datos(  # RN-26
    pedir: Pedir, evento: Evento, general: None
) -> None:
    original = pedir("POST", ruta(evento), venta())
    assert original.status_code == 201

    assert conflicto(pedir, evento, venta(nombre="Otra persona")) == {
        "detail": "Esta venta ya se registró con otros datos. Revisa la lista de ventas.",
        "lugares": [],
        "venta": original.json(),
    }


@pytest.mark.parametrize("metodo", ["PUT", "PATCH", "DELETE"])
def test_otros_metodos_no_existen(pedir: Pedir, evento: Evento, metodo: str) -> None:
    assert pedir(metodo, ruta(evento), {}).status_code == 405


@pytest.mark.parametrize("metodo", ["GET", "PUT", "PATCH", "DELETE"])
def test_anular_solo_acepta_post(pedir: Pedir, evento: Evento, metodo: str) -> None:
    assert pedir(metodo, ruta_anular(evento, 1), {}).status_code == 405


def test_un_cuerpo_que_no_es_objeto_es_ilegible(pedir: Pedir, evento: Evento) -> None:  # RNF-10
    respuesta = pedir("POST", ruta(evento), [1])

    assert respuesta.status_code == 400
    assert respuesta.json() == {"detail": "No pudimos leer los datos enviados."}


def test_lo_que_no_existe_responde_404(pedir: Pedir, evento: Evento) -> None:  # RN-1
    inexistente = "/api/admin/eventos/999999999/ventas/"
    respuestas = [
        pedir("GET", inexistente),
        pedir("POST", inexistente, venta()),
        pedir("POST", f"{inexistente}1/anular/"),
        pedir("POST", ruta_anular(evento, 999_999_999)),
        pedir("POST", ruta_anular(evento, 10**30)),
    ]

    assert [(r.status_code, r.json()) for r in respuestas] == [
        (404, {"detail": "No encontrado."})
    ] * 5


def test_sin_sesion_responde_401(evento: Evento) -> None:  # RN-1
    cliente = APIClient(enforce_csrf_checks=True)

    assert cliente.get(ruta(evento)).status_code == 401
    assert cliente.post(ruta(evento), venta(), format="json").status_code == 401
    assert cliente.post(ruta_anular(evento, 1)).status_code == 401


def test_sin_token_csrf_responde_403(
    cuenta_a: Cuenta, evento: Evento, general: None, cliente_de: Any
) -> None:
    cliente = cliente_de(cuenta_a)

    for url in (ruta(evento), ruta_anular(evento, 1)):
        respuesta = cliente.post(url, venta(), format="json")
        assert (respuesta.status_code, respuesta.json()) == (403, {"detail": MENSAJE_CSRF})
    assert not Apartado.objects.exists()
    assert Lugar.objects.activos().count() == 3
