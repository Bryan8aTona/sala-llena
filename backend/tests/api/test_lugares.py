"""API de lugares: `GET` y `PUT /api/admin/eventos/{id}/lugares/` (spec 0003; RN-1, RN-8, RN-9,
RN-10, RN-11, RN-12, RNF-10)."""

import json
from collections.abc import Callable
from datetime import datetime
from typing import Any

import pytest
from rest_framework.test import APIClient

from sala_llena.aplicacion import lugares as casos
from sala_llena.aplicacion.eventos import crear_evento
from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento
from sala_llena.datos.lugares import Lugar
from sala_llena.dominio.lugares import Ocupacion

pytestmark = pytest.mark.django_db

MENSAJE_MODALIDAD = "Elige una modalidad: numerada o general."
MENSAJE_FILAS = "Escribe un número entero de filas, de 1 a 50."
MENSAJE_COLUMNAS = "Escribe un número entero de columnas, de 1 a 50."
MENSAJE_CUPO = "Escribe un número entero de lugares, de 1 a 1,000."
MENSAJE_CELDA = "Escribe una fila y una columna válidas."
MENSAJE_ETIQUETA = "Escribe la etiqueta del lugar."
MENSAJE_FALTA_LISTA = "Falta la lista de lugares."
MENSAJE_CSRF = "No pudimos verificar tu petición. Recarga la página e inténtalo de nuevo."

Pedir = Callable[..., Any]


@pytest.fixture
def evento(cuenta_a: Cuenta) -> Evento:
    return crear_evento(cuenta_a, nombre="Función", precio_base=150)  # type: ignore[arg-type]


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
    return f"/api/admin/eventos/{evento.pk}/lugares/"


def celda(columna: Any, etiqueta: Any, **extra: Any) -> dict[str, Any]:
    return {"fila": 0, "columna": columna, "etiqueta": etiqueta, **extra}


def numerada(*lugares: Any, **extra: Any) -> dict[str, Any]:
    return {"modalidad": "numerada", "filas": 2, "columnas": 3, "lugares": [*lugares], **extra}


def rechazo(pedir: Pedir, evento: Evento, cuerpo: Any) -> Any:
    respuesta = pedir("PUT", ruta(evento), cuerpo)
    assert respuesta.status_code == 400, respuesta.content
    assert not Lugar.objects.exists()
    return respuesta.json()


def test_get_de_un_evento_sin_configurar(pedir: Pedir, evento: Evento) -> None:  # RN-8
    respuesta = pedir("GET", ruta(evento))

    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "modalidad": None,
        "modalidad_editable": True,
        "filas": None,
        "columnas": None,
        "cupo": None,
        "ocupados": 0,
        "lugares": [],
    }


def test_put_numerada_devuelve_los_lugares_con_su_id(  # RN-9, RN-12
    pedir: Pedir, evento: Evento
) -> None:
    respuesta = pedir(
        "PUT",
        ruta(evento),
        numerada(celda(2, " A2 ", precio=0), celda(0, "A1"), cupo="se ignora"),
    )

    assert respuesta.status_code == 200, respuesta.content
    cuerpo = respuesta.json()
    ids = {x.etiqueta: x.id for x in Lugar.objects.all()}
    assert cuerpo == {
        "modalidad": "numerada",
        "modalidad_editable": True,
        "filas": 2,
        "columnas": 3,
        "cupo": None,
        "ocupados": 0,
        "lugares": [
            {
                "id": ids["A1"],
                "fila": 0,
                "columna": 0,
                "etiqueta": "A1",
                "precio": None,
                "ocupado": False,
            },
            {
                "id": ids["A2"],
                "fila": 0,
                "columna": 2,
                "etiqueta": "A2",
                "precio": "0.00",
                "ocupado": False,
            },
        ],
    }
    assert pedir("GET", ruta(evento)).json() == cuerpo


def test_put_general_no_muestra_los_lugares_internos(  # RN-10
    pedir: Pedir, evento: Evento
) -> None:
    respuesta = pedir(
        "PUT",
        ruta(evento),
        {"modalidad": "general", "cupo": 80, "filas": "x", "lugares": "se ignoran"},
    )

    assert respuesta.status_code == 200, respuesta.content
    assert respuesta.json() == {
        "modalidad": "general",
        "modalidad_editable": True,
        "filas": None,
        "columnas": None,
        "cupo": 80,
        "ocupados": 0,
        "lugares": [],
    }
    assert Lugar.objects.activos().count() == 80
    assert pedir("GET", f"/api/admin/eventos/{evento.pk}/").json()["modalidad"] == "general"


def test_400_con_un_error_por_posicion(pedir: Pedir, evento: Evento) -> None:  # RN-9, RN-12
    errores = rechazo(
        pedir,
        evento,
        numerada(celda(0, "A1"), celda(1, " a1 "), celda(5, "A3", precio="-1")),
    )

    repetida = {"etiqueta": ["Esta etiqueta se repite."]}
    assert errores == {
        "lugares": [
            repetida,
            repetida,
            {
                "celda": ["Este lugar queda fuera de la cuadrícula."],
                "precio": ["El precio no puede ser negativo."],
            },
        ]
    }


@pytest.mark.parametrize("modalidad", [None, "", "otra", 3])
def test_modalidad_que_no_vale(pedir: Pedir, evento: Evento, modalidad: Any) -> None:  # RN-8
    assert rechazo(pedir, evento, {"modalidad": modalidad, "cupo": 5}) == {
        "modalidad": [MENSAJE_MODALIDAD]
    }


def test_sin_modalidad(pedir: Pedir, evento: Evento) -> None:  # RN-8
    assert rechazo(pedir, evento, {}) == {"modalidad": [MENSAJE_MODALIDAD]}


@pytest.mark.parametrize(
    ("cuerpo", "errores"),
    [
        (
            {"modalidad": "numerada"},
            {
                "filas": [MENSAJE_FILAS],
                "columnas": [MENSAJE_COLUMNAS],
                "lugares": [MENSAJE_FALTA_LISTA],
            },
        ),
        (numerada(filas="dos"), {"filas": [MENSAJE_FILAS]}),
        (numerada(columnas=None), {"columnas": [MENSAJE_COLUMNAS]}),
        (numerada(filas=51), {"filas": [MENSAJE_FILAS]}),
        (numerada(lugares="A1"), {"lugares": [MENSAJE_FALTA_LISTA]}),
        (numerada(lugares=None), {"lugares": [MENSAJE_FALTA_LISTA]}),
        ({"modalidad": "general"}, {"cupo": [MENSAJE_CUPO]}),
        ({"modalidad": "general", "cupo": None}, {"cupo": [MENSAJE_CUPO]}),
        ({"modalidad": "general", "cupo": 2.5}, {"cupo": [MENSAJE_CUPO]}),
        ({"modalidad": "general", "cupo": 0}, {"cupo": [MENSAJE_CUPO]}),
    ],
)
def test_mensajes_de_forma(  # RNF-10
    pedir: Pedir, evento: Evento, cuerpo: dict[str, Any], errores: dict[str, Any]
) -> None:
    assert rechazo(pedir, evento, cuerpo) == errores


def test_mas_de_2500_lugares(pedir: Pedir, evento: Evento) -> None:  # RN-9
    errores = rechazo(pedir, evento, numerada(*[celda(0, "A1")] * 2501))

    assert errores == {"lugares": ["La cuadrícula puede tener hasta 2,500 lugares."]}


@pytest.mark.parametrize(
    ("lugar", "errores"),
    [
        ({"etiqueta": "A1"}, {"fila": [MENSAJE_CELDA], "columna": [MENSAJE_CELDA]}),
        (celda(-1, "A1"), {"columna": [MENSAJE_CELDA]}),
        (celda("x", "A1", fila=None), {"fila": [MENSAJE_CELDA], "columna": [MENSAJE_CELDA]}),
        ({"fila": 0, "columna": 0}, {"etiqueta": [MENSAJE_ETIQUETA]}),
        (celda(0, None), {"etiqueta": [MENSAJE_ETIQUETA]}),
        (celda(0, "  "), {"etiqueta": [MENSAJE_ETIQUETA]}),
        (celda(0, "A1", precio="1.005"), {"precio": ["Usa como máximo dos decimales."]}),
        (
            celda(0, "A1", precio="gratis"),
            {"precio": ["Escribe un precio válido, por ejemplo 150.00."]},
        ),
        (celda(0, "A1", precio="100000000"), {"precio": ["El precio es demasiado alto."]}),
        (celda(0, "A1", id="x"), {"id": ["Este lugar ya no existe. Recarga la página."]}),
        ("A1", {"non_field_errors": ["Escribe los datos de cada lugar."]}),
        (None, {"non_field_errors": ["Escribe los datos de cada lugar."]}),
    ],
)
def test_mensajes_de_forma_de_cada_lugar(  # RNF-10
    pedir: Pedir, evento: Evento, lugar: Any, errores: dict[str, Any]
) -> None:
    assert rechazo(pedir, evento, numerada(celda(1, "B1"), lugar)) == {"lugares": [{}, errores]}


def test_con_apartados_la_modalidad_no_cambia(  # RN-8
    pedir: Pedir, evento: Evento, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert pedir("PUT", ruta(evento), numerada(celda(0, "A1"))).status_code == 200

    def falsa(evento: Evento, ahora: datetime) -> Ocupacion:
        return Ocupacion(frozenset(), tiene_apartados=True)

    monkeypatch.setattr(casos, "ocupacion_de", falsa)
    respuesta = pedir("PUT", ruta(evento), {"modalidad": "general", "cupo": 5})

    assert respuesta.status_code == 400
    assert respuesta.json() == {
        "modalidad": ["Ya no puedes cambiar la modalidad: el evento tiene apartados o ventas."]
    }
    assert pedir("GET", ruta(evento)).json()["modalidad_editable"] is False


def test_con_ocupados_el_400_de_rn_11(  # RN-11
    pedir: Pedir, evento: Evento, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert pedir("PUT", ruta(evento), numerada(celda(0, "A1"), celda(1, "A2"))).status_code == 200
    ocupado = Lugar.objects.get(etiqueta="A1").pk

    def falsa(evento: Evento, ahora: datetime) -> Ocupacion:
        return Ocupacion(frozenset({ocupado}), tiene_apartados=True)

    monkeypatch.setattr(casos, "ocupacion_de", falsa)

    quitar = pedir(
        "PUT", ruta(evento), numerada(celda(1, "A2", id=Lugar.objects.get(etiqueta="A2").pk))
    )
    mover = pedir("PUT", ruta(evento), numerada(celda(2, "A1", id=ocupado)))

    assert quitar.status_code == 400
    assert quitar.json() == {"lugares_quitados": ["No puedes quitar lugares ocupados: A1."]}
    assert mover.status_code == 400
    assert mover.json() == {"lugares": [{"celda": ["No puedes mover un lugar ocupado."]}]}
    assert Lugar.objects.activos().count() == 2


@pytest.mark.parametrize("metodo", ["PATCH", "POST", "DELETE"])
def test_otros_metodos_no_existen(pedir: Pedir, evento: Evento, metodo: str) -> None:
    assert pedir(metodo, ruta(evento), {}).status_code == 405


def test_un_cuerpo_que_no_es_objeto_es_ilegible(pedir: Pedir, evento: Evento) -> None:
    respuesta = pedir("PUT", ruta(evento), [1])

    assert respuesta.status_code == 400
    assert respuesta.json() == {"detail": "No pudimos leer los datos enviados."}


def test_un_evento_que_no_existe_responde_404(pedir: Pedir) -> None:  # RN-1
    url = "/api/admin/eventos/999999999/lugares/"

    assert pedir("GET", url).status_code == 404
    assert pedir("PUT", url, {"modalidad": "general", "cupo": 5}).status_code == 404


def test_sin_sesion_responde_401(evento: Evento) -> None:  # RN-1
    cliente = APIClient(enforce_csrf_checks=True)

    assert cliente.get(ruta(evento)).status_code == 401
    assert cliente.put(ruta(evento), {}, format="json").status_code == 401


def test_put_sin_token_csrf_responde_403(cuenta_a: Cuenta, evento: Evento, cliente_de: Any) -> None:
    respuesta = cliente_de(cuenta_a).put(
        ruta(evento), {"modalidad": "general", "cupo": 5}, format="json"
    )

    assert respuesta.status_code == 403
    assert respuesta.json() == {"detail": MENSAJE_CSRF}
    assert not Lugar.objects.exists()


def test_numerada_sin_lugares_en_un_evento_publicado_responde_400(
    pedir: Pedir, evento: Evento
) -> None:  # RN-4, RN-9
    pedir("PATCH", f"/api/admin/eventos/{evento.pk}/", {"inicio": "2099-03-15T20:00"})
    assert pedir("PUT", ruta(evento), numerada(celda(0, "A1"))).status_code == 200
    pedir(
        "PUT",
        "/api/admin/datos-cobro/",
        {"banco": "BBVA", "titular": "Ana", "cuenta_o_clabe": "032180000118359719"},
    )
    assert pedir("POST", f"/api/admin/eventos/{evento.pk}/publicar/").status_code == 200

    respuesta = pedir("PUT", ruta(evento), numerada())

    assert respuesta.status_code == 400
    assert respuesta.json() == {"lugares": ["Un evento publicado necesita al menos un lugar."]}
    assert Lugar.objects.filter(evento=evento).activos().count() == 1
