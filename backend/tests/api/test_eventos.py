"""API de eventos: listar, crear, ver, editar y cambiar de estado (specs 0002 y 0005; RN-1, RN-3,
RN-4, RN-5, RN-6, RN-9, RN-12, RN-15, RN-20, RN-21, RNF-9, RNF-10)."""

import json
import re
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest
from rest_framework.test import APIClient

from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento

pytestmark = pytest.mark.django_db

RUTA = "/api/admin/eventos/"
MENSAJE_NOMBRE = "Escribe el nombre del evento."
MENSAJE_PRECIO = "Escribe el precio base."
MENSAJE_NULO = "Este campo no puede quedar vacío."
MENSAJE_FECHA = "Escribe una fecha y hora válidas."
MENSAJE_HORAS = "Escribe un número entero de horas, de 1 a 720."
MENSAJE_MAXIMO = "Escribe un número entero, de 1 a 100."
MENSAJE_ILEGIBLE = "No pudimos leer los datos enviados."
MENSAJE_CSRF = "No pudimos verificar tu petición. Recarga la página e inténtalo de nuevo."
CAMPOS = {
    "id",
    "nombre",
    "descripcion",
    "slug_publico",
    "estado",
    "modalidad",
    "inicio",
    "cierre_apartados",
    "precio_base",
    "max_por_apartado",
    "vigencia_horas",
    "prorroga_horas",
    "pregunta_nota",
    "creado_en",
    "apartados_abiertos",
}
FORMATO_SLUG = re.compile(r"^funcion-de-marzo-[2-9a-hjkmnp-z]{6}$")  # alfabeto sin 0, o, 1, i, l

Respuesta = Any  # la respuesta del cliente de pruebas; los stubs no tipan `.json()`


class Sesion:
    """Un cliente con la sesión de una cuenta y su token CSRF, que pide JSON."""

    def __init__(self, cliente: APIClient, token: str) -> None:
        self.cliente = cliente
        self.token = token

    def pedir(
        self, metodo: str, url: str, cuerpo: Any = None, *, crudo: str | None = None
    ) -> Respuesta:
        datos = crudo if crudo is not None else (json.dumps(cuerpo) if cuerpo is not None else "")
        return self.cliente.generic(
            metodo, url, datos, content_type="application/json", HTTP_X_CSRFTOKEN=self.token
        )

    def get(self, url: str) -> Respuesta:
        return self.pedir("GET", url)

    def post(self, url: str, cuerpo: Any) -> Respuesta:
        return self.pedir("POST", url, cuerpo)

    def patch(self, url: str, cuerpo: Any) -> Respuesta:
        return self.pedir("PATCH", url, cuerpo)


SesionDe = Callable[[Cuenta], Sesion]


@pytest.fixture
def sesion_de(
    cliente_de: Callable[[Cuenta], APIClient], token_csrf: Callable[[APIClient], str]
) -> SesionDe:
    def crear(cuenta: Cuenta) -> Sesion:
        cliente = cliente_de(cuenta)
        return Sesion(cliente, token_csrf(cliente))

    return crear


@pytest.fixture
def ana(cuenta_a: Cuenta, sesion_de: SesionDe) -> Sesion:
    return sesion_de(cuenta_a)


@pytest.fixture
def beto(cuenta_b: Cuenta, sesion_de: SesionDe) -> Sesion:
    return sesion_de(cuenta_b)


def minimo(**extra: Any) -> dict[str, Any]:
    return {"nombre": "Función de marzo", "precio_base": "150", **extra}


def crear(sesion: Sesion, **extra: Any) -> dict[str, Any]:
    respuesta = sesion.post(RUTA, minimo(**extra))
    assert respuesta.status_code == 201, respuesta.content
    cuerpo: dict[str, Any] = respuesta.json()
    return cuerpo


def ruta(evento: dict[str, Any]) -> str:
    return f"{RUTA}{evento['id']}/"


# --- Sin sesión, CSRF y métodos ---------------------------------------------------------------


def test_sin_sesion_responde_401() -> None:  # RN-1
    cliente = APIClient(enforce_csrf_checks=True)

    assert cliente.get(RUTA).status_code == 401
    assert cliente.post(RUTA, minimo(), format="json").status_code == 401


def test_post_sin_token_csrf_responde_403(cuenta_a: Cuenta, cliente_de: Any) -> None:
    cliente = cliente_de(cuenta_a)

    respuesta = cliente.post(RUTA, minimo(), format="json")

    assert respuesta.status_code == 403
    assert respuesta.json() == {"detail": MENSAJE_CSRF}


def test_put_y_delete_no_existen(ana: Sesion) -> None:
    evento = crear(ana)

    assert ana.pedir("PUT", ruta(evento), minimo()).status_code == 405
    assert ana.pedir("DELETE", ruta(evento)).status_code == 405
    assert ana.pedir("PUT", RUTA, minimo()).status_code == 405
    assert ana.pedir("DELETE", RUTA).status_code == 405
    assert ana.pedir("POST", ruta(evento), minimo()).status_code == 405
    assert ana.pedir("PATCH", RUTA, {}).status_code == 405


def test_un_cuerpo_que_no_es_json_responde_400_en_espanol(ana: Sesion) -> None:
    evento = crear(ana)

    for metodo, url in (("POST", RUTA), ("PATCH", ruta(evento))):
        respuesta = ana.pedir(metodo, url, crudo="{nombre: sin comillas")

        assert respuesta.status_code == 400
        assert respuesta.json() == {"detail": MENSAJE_ILEGIBLE}


@pytest.mark.parametrize("cuerpo", [[], [1, 2], "texto", 7, None])
def test_un_cuerpo_json_que_no_es_un_objeto_responde_400_en_espanol(
    ana: Sesion, cuerpo: Any
) -> None:
    respuesta = ana.pedir("POST", RUTA, crudo=json.dumps(cuerpo))

    assert respuesta.status_code == 400
    assert respuesta.json() == {"detail": MENSAJE_ILEGIBLE}


# --- Crear ------------------------------------------------------------------------------------


def test_crear_con_lo_minimo_trae_los_defectos(
    ana: Sesion, cuenta_a: Cuenta
) -> None:  # RN-4, RN-15, RN-20, RN-21
    respuesta = ana.post(RUTA, {"nombre": "Función de marzo", "precio_base": "150"})

    assert respuesta.status_code == 201
    cuerpo = respuesta.json()
    assert set(cuerpo) == CAMPOS
    assert cuerpo["nombre"] == "Función de marzo"
    assert cuerpo["estado"] == "borrador"
    assert FORMATO_SLUG.match(cuerpo["slug_publico"])
    assert cuerpo["precio_base"] == "150.00"
    assert (cuerpo["max_por_apartado"], cuerpo["vigencia_horas"], cuerpo["prorroga_horas"]) == (
        6,
        24,
        48,
    )
    assert cuerpo["descripcion"] == ""
    assert cuerpo["pregunta_nota"] == ""
    assert cuerpo["inicio"] is None
    assert cuerpo["cierre_apartados"] is None
    assert cuerpo["creado_en"].endswith("-06:00")
    assert Evento.objects.get(pk=cuerpo["id"]).cuenta == cuenta_a


def test_crear_con_todos_los_campos(ana: Sesion) -> None:  # RN-5, RN-15, RN-20, RN-21
    cuerpo = crear(
        ana,
        descripcion="Con cena",
        inicio="2027-03-14T20:00",
        cierre_apartados="2027-03-14T18:00",
        max_por_apartado=4,
        vigencia_horas=12,
        prorroga_horas=72,
        pregunta_nota="¿Alguna alergia?",
    )

    assert cuerpo["descripcion"] == "Con cena"
    assert cuerpo["inicio"] == "2027-03-14T20:00:00-06:00"
    assert cuerpo["cierre_apartados"] == "2027-03-14T18:00:00-06:00"
    assert (cuerpo["max_por_apartado"], cuerpo["vigencia_horas"], cuerpo["prorroga_horas"]) == (
        4,
        12,
        72,
    )
    assert cuerpo["pregunta_nota"] == "¿Alguna alergia?"


def test_crear_sin_campos_pide_nombre_y_precio(ana: Sesion) -> None:  # RNF-10
    respuesta = ana.post(RUTA, {})

    assert respuesta.status_code == 400
    assert respuesta.json() == {"nombre": [MENSAJE_NOMBRE], "precio_base": [MENSAJE_PRECIO]}
    assert Evento.objects.count() == 0


@pytest.mark.parametrize("nombre", ["", "   ", "\t\n"])
def test_un_nombre_vacio_o_de_espacios_se_rechaza(ana: Sesion, nombre: str) -> None:
    respuesta = ana.post(RUTA, minimo(nombre=nombre))

    assert respuesta.status_code == 400
    assert respuesta.json() == {"nombre": [MENSAJE_NOMBRE]}


def test_el_nombre_se_guarda_sin_espacios_alrededor(ana: Sesion) -> None:
    assert crear(ana, nombre="  Función de marzo  ")["nombre"] == "Función de marzo"


def test_el_nombre_conserva_acentos_enes_y_emojis(ana: Sesion) -> None:
    cuerpo = crear(ana, nombre="¡Ñandú & Café! 🎬")

    assert cuerpo["nombre"] == "¡Ñandú & Café! 🎬"
    assert cuerpo["slug_publico"].startswith("nandu-cafe-")


def test_un_nombre_sin_caracteres_utiles_da_un_slug_de_solo_codigo(ana: Sesion) -> None:
    slug = crear(ana, nombre="🎬")["slug_publico"]

    assert re.fullmatch(r"[2-9a-hjkmnp-z]{6}", slug)


@pytest.mark.parametrize(
    ("campo", "valor", "mensaje"),
    [
        ("nombre", "x" * 121, "El nombre puede tener hasta 120 caracteres."),
        ("descripcion", "x" * 1001, "La descripción puede tener hasta 1000 caracteres."),
        ("pregunta_nota", "x" * 201, "La pregunta puede tener hasta 200 caracteres."),
    ],
)
def test_textos_demasiado_largos_se_rechazan(
    ana: Sesion, campo: str, valor: str, mensaje: str
) -> None:
    respuesta = ana.post(RUTA, minimo(**{campo: valor}))

    assert respuesta.status_code == 400
    assert respuesta.json() == {campo: [mensaje]}


def test_los_textos_en_su_maximo_se_aceptan(ana: Sesion) -> None:
    crear(ana, nombre="x" * 120, descripcion="x" * 1000, pregunta_nota="x" * 200)


def test_descripcion_y_pregunta_pueden_quedar_vacias(ana: Sesion) -> None:
    cuerpo = crear(ana, descripcion="", pregunta_nota="")

    assert (cuerpo["descripcion"], cuerpo["pregunta_nota"]) == ("", "")


@pytest.mark.parametrize("campo", ["estado", "slug_publico", "creado_en", "id", "cuenta"])
def test_los_campos_de_solo_lectura_se_ignoran(
    ana: Sesion, cuenta_b: Cuenta, campo: str
) -> None:  # RN-4
    valores = {
        "estado": "publicado",
        "slug_publico": "elegido-por-mi",
        "creado_en": "2020-01-01T00:00:00Z",
        "id": 424242,
        "cuenta": cuenta_b.pk,
    }

    cuerpo = crear(ana, **{campo: valores[campo]})

    assert cuerpo["estado"] == "borrador"
    assert cuerpo["slug_publico"] != "elegido-por-mi"
    assert not cuerpo["creado_en"].startswith("2020")
    assert cuerpo["id"] != 424242
    assert Evento.objects.get(pk=cuerpo["id"]).cuenta != cuenta_b


# --- Precio -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("enviado", "esperado"),
    [
        (150.5, "150.50"),
        ("150.50", "150.50"),
        ("150", "150.00"),
        (0, "0.00"),
        ("99999999.99", "99999999.99"),
    ],
)
def test_el_precio_acepta_numero_o_texto_y_responde_texto(
    ana: Sesion, enviado: Any, esperado: str
) -> None:  # RN-12
    assert crear(ana, precio_base=enviado)["precio_base"] == esperado


@pytest.mark.parametrize(
    ("enviado", "mensaje"),
    [
        ("abc", "Escribe un precio válido, por ejemplo 150.00."),
        ("", "Escribe un precio válido, por ejemplo 150.00."),
        ("NaN", "Escribe un precio válido, por ejemplo 150.00."),
        ("Infinity", "Escribe un precio válido, por ejemplo 150.00."),
        (True, "Escribe un precio válido, por ejemplo 150.00."),
        (["1"], "Escribe un precio válido, por ejemplo 150.00."),
        ("1.234", "Usa como máximo dos decimales."),
        (1.005, "Usa como máximo dos decimales."),
        ("0.00000000001", "Usa como máximo dos decimales."),
        ("100000000", "El precio es demasiado alto."),
        ("123456789.12", "El precio es demasiado alto."),
        ("1e30", "El precio es demasiado alto."),
        ("-1", "El precio no puede ser negativo."),  # RN-12
        ("-0.01", "El precio no puede ser negativo."),  # RN-12
        (None, MENSAJE_NULO),
    ],
)
def test_precios_invalidos_se_rechazan_con_su_mensaje(
    ana: Sesion, enviado: Any, mensaje: str
) -> None:
    respuesta = ana.post(RUTA, minimo(precio_base=enviado))

    assert respuesta.status_code == 400, respuesta.content
    assert respuesta.json() == {"precio_base": [mensaje]}


# --- Fechas (RNF-9) ---------------------------------------------------------------------------


def test_una_fecha_sin_zona_se_toma_como_hora_de_mexico_y_se_guarda_en_utc(ana: Sesion) -> None:
    cuerpo = crear(ana, inicio="2027-03-14T20:00")

    assert cuerpo["inicio"] == "2027-03-14T20:00:00-06:00"
    assert Evento.objects.get(pk=cuerpo["id"]).inicio == datetime(2027, 3, 15, 2, 0, tzinfo=UTC)


def test_una_fecha_con_zona_se_respeta_y_se_responde_en_hora_de_mexico(ana: Sesion) -> None:
    cuerpo = crear(ana, inicio="2027-03-15T02:00:00Z")

    assert cuerpo["inicio"] == "2027-03-14T20:00:00-06:00"
    assert Evento.objects.get(pk=cuerpo["id"]).inicio == datetime(2027, 3, 15, 2, 0, tzinfo=UTC)


def test_un_inicio_en_el_pasado_se_acepta(ana: Sesion) -> None:
    assert crear(ana, inicio="2020-01-01T10:00")["inicio"] == "2020-01-01T10:00:00-06:00"


@pytest.mark.parametrize("campo", ["inicio", "cierre_apartados"])
@pytest.mark.parametrize(
    "valor",
    ["mañana", "2027-13-45T20:00", 12345, True, "", "9999-12-31T23:59:59-06:00"],
)
def test_una_fecha_invalida_se_rechaza(ana: Sesion, campo: str, valor: Any) -> None:
    respuesta = ana.post(RUTA, minimo(**{"inicio": "2027-03-14T20:00", campo: valor}))

    assert respuesta.status_code == 400, respuesta.content
    assert respuesta.json() == {campo: [MENSAJE_FECHA]}


def test_inicio_y_cierre_pueden_ser_nulos(ana: Sesion) -> None:
    cuerpo = crear(ana, inicio=None, cierre_apartados=None)

    assert (cuerpo["inicio"], cuerpo["cierre_apartados"]) == (None, None)


def test_cierre_igual_al_inicio_se_acepta(ana: Sesion) -> None:  # RN-5
    crear(ana, inicio="2027-03-14T20:00", cierre_apartados="2027-03-14T20:00")


def test_cierre_despues_del_inicio_se_rechaza(ana: Sesion) -> None:  # RN-5
    respuesta = ana.post(
        RUTA, minimo(inicio="2027-03-14T20:00", cierre_apartados="2027-03-15T20:00")
    )

    assert respuesta.status_code == 400
    assert respuesta.json() == {
        "cierre_apartados": ["El cierre de apartados no puede ser después del inicio."]
    }


def test_cierre_sin_inicio_se_rechaza(ana: Sesion) -> None:  # RN-5
    respuesta = ana.post(RUTA, minimo(cierre_apartados="2027-03-14T20:00"))

    assert respuesta.status_code == 400
    assert respuesta.json() == {"cierre_apartados": ["Primero pon la fecha de inicio."]}


# --- Enteros (RN-15, RN-20, RN-21) ------------------------------------------------------------


@pytest.mark.parametrize(
    ("campo", "mensaje", "tope"),
    [
        ("max_por_apartado", MENSAJE_MAXIMO, 100),
        ("vigencia_horas", MENSAJE_HORAS, 720),
        ("prorroga_horas", MENSAJE_HORAS, 720),
    ],
)
class TestEnteros:
    def test_los_limites_se_aceptan(self, ana: Sesion, campo: str, mensaje: str, tope: int) -> None:
        assert crear(ana, **{campo: 1})[campo] == 1
        assert crear(ana, **{campo: tope})[campo] == tope

    def test_fuera_de_rango_se_rechaza(
        self, ana: Sesion, campo: str, mensaje: str, tope: int
    ) -> None:
        for valor in (0, -1, tope + 1, 10**30):
            respuesta = ana.post(RUTA, minimo(**{campo: valor}))

            assert respuesta.status_code == 400, f"{campo}={valor}: {respuesta.content!r}"
            assert respuesta.json() == {campo: [mensaje]}

    def test_lo_que_no_es_entero_se_rechaza(
        self, ana: Sesion, campo: str, mensaje: str, tope: int
    ) -> None:
        for valor in (24.5, "24.5", "abc", "", True, [1], {"a": 1}, "1e3", "9" * 1000):
            respuesta = ana.post(RUTA, minimo(**{campo: valor}))

            assert respuesta.status_code == 400, f"{campo}={valor!r}: {respuesta.content!r}"
            assert respuesta.json() == {campo: [mensaje]}

    def test_null_se_rechaza(self, ana: Sesion, campo: str, mensaje: str, tope: int) -> None:
        respuesta = ana.post(RUTA, minimo(**{campo: None}))

        assert respuesta.status_code == 400
        assert respuesta.json() == {campo: [MENSAJE_NULO]}


def test_varios_errores_llegan_juntos(ana: Sesion) -> None:
    respuesta = ana.post(
        RUTA,
        minimo(
            precio_base="-1",
            max_por_apartado=0,
            vigencia_horas=721,
            cierre_apartados="2027-03-14T20:00",
        ),
    )

    assert respuesta.status_code == 400
    assert respuesta.json() == {
        "precio_base": ["El precio no puede ser negativo."],
        "max_por_apartado": [MENSAJE_MAXIMO],
        "vigencia_horas": [MENSAJE_HORAS],
        "cierre_apartados": ["Primero pon la fecha de inicio."],
    }


# --- Ver y listar -----------------------------------------------------------------------------


def test_ver_un_evento_propio(ana: Sesion) -> None:
    evento = crear(ana, inicio="2027-03-14T20:00")

    respuesta = ana.get(ruta(evento))

    assert respuesta.status_code == 200
    assert respuesta.json() == evento


def test_el_listado_solo_trae_eventos_de_la_cuenta(ana: Sesion, beto: Sesion) -> None:  # RN-1
    propio = crear(ana, nombre="Mío")
    crear(beto, nombre="Ajeno")

    respuesta = ana.get(RUTA)

    assert respuesta.status_code == 200
    assert respuesta.json() == [propio]
    assert "Ajeno" not in respuesta.content.decode()


def test_el_listado_sin_eventos_es_una_lista_vacia(ana: Sesion) -> None:
    respuesta = ana.get(RUTA)

    assert respuesta.status_code == 200
    assert respuesta.json() == []


def test_el_listado_va_en_el_orden_de_la_spec(ana: Sesion) -> None:
    pasado = crear(ana, nombre="Pasado", inicio="2020-01-01T10:00")
    sin_fecha = crear(ana, nombre="Sin fecha")
    lejano = crear(ana, nombre="Lejano", inicio="2099-01-01T10:00")
    cercano = crear(ana, nombre="Cercano", inicio="2098-01-01T10:00")

    nombres = [e["nombre"] for e in ana.get(RUTA).json()]

    assert nombres == [cercano["nombre"], lejano["nombre"], sin_fecha["nombre"], pasado["nombre"]]


def test_ver_un_evento_ajeno_da_el_mismo_404_que_uno_inexistente(
    ana: Sesion, beto: Sesion
) -> None:  # RN-1
    evento = crear(ana)

    ajeno = beto.get(ruta(evento))
    inexistente = beto.get(f"{RUTA}999999/")

    assert ajeno.status_code == inexistente.status_code == 404
    assert ajeno.content == inexistente.content
    assert ajeno.json() == {"detail": "No encontrado."}


def test_editar_un_evento_ajeno_da_el_mismo_404_y_no_lo_cambia(
    ana: Sesion, beto: Sesion
) -> None:  # RN-1
    evento = crear(ana)

    ajeno = beto.patch(ruta(evento), {"nombre": "Robado"})
    inexistente = beto.patch(f"{RUTA}999999/", {"nombre": "Robado"})

    assert ajeno.status_code == inexistente.status_code == 404
    assert ajeno.content == inexistente.content
    assert ana.get(ruta(evento)).json()["nombre"] == "Función de marzo"


# --- Editar -----------------------------------------------------------------------------------


def test_editar_cambia_solo_lo_enviado(ana: Sesion) -> None:
    evento = crear(ana, inicio="2027-03-14T20:00", descripcion="Con cena")

    respuesta = ana.patch(ruta(evento), {"max_por_apartado": 3})

    assert respuesta.status_code == 200
    assert respuesta.json() == {**evento, "max_por_apartado": 3}
    assert ana.get(ruta(evento)).json() == {**evento, "max_por_apartado": 3}


def test_editar_el_nombre_conserva_el_slug(ana: Sesion) -> None:
    evento = crear(ana)

    respuesta = ana.patch(ruta(evento), {"nombre": "  Otra función  "})

    assert respuesta.status_code == 200
    assert respuesta.json()["nombre"] == "Otra función"
    assert respuesta.json()["slug_publico"] == evento["slug_publico"]


def test_un_patch_vacio_no_cambia_nada(ana: Sesion) -> None:
    evento = crear(ana)

    respuesta = ana.patch(ruta(evento), {})

    assert respuesta.status_code == 200
    assert respuesta.json() == evento


@pytest.mark.parametrize("campo", ["estado", "slug_publico", "creado_en", "id", "cuenta"])
def test_editar_ignora_los_campos_de_solo_lectura(
    ana: Sesion, cuenta_b: Cuenta, campo: str
) -> None:  # RN-4
    evento = crear(ana)
    valores = {
        "estado": "publicado",
        "slug_publico": "elegido-por-mi",
        "creado_en": "2020-01-01T00:00:00Z",
        "id": 424242,
        "cuenta": cuenta_b.pk,
    }

    respuesta = ana.patch(ruta(evento), {campo: valores[campo]})

    assert respuesta.status_code == 200
    assert respuesta.json() == evento
    assert Evento.objects.get(pk=evento["id"]).cuenta != cuenta_b


def test_editar_el_precio(ana: Sesion) -> None:  # RN-12
    evento = crear(ana)

    assert ana.patch(ruta(evento), {"precio_base": 0}).json()["precio_base"] == "0.00"
    respuesta = ana.patch(ruta(evento), {"precio_base": "-5"})
    assert respuesta.status_code == 400
    assert respuesta.json() == {"precio_base": ["El precio no puede ser negativo."]}
    assert ana.get(ruta(evento)).json()["precio_base"] == "0.00"


@pytest.mark.parametrize(
    "campo",
    [
        "nombre",
        "precio_base",
        "max_por_apartado",
        "vigencia_horas",
        "prorroga_horas",
        "descripcion",
        "pregunta_nota",
    ],
)
def test_null_en_un_campo_que_no_es_nulo_da_400(ana: Sesion, campo: str) -> None:
    evento = crear(ana)

    respuesta = ana.patch(ruta(evento), {campo: None})

    assert respuesta.status_code == 400
    assert respuesta.json() == {campo: [MENSAJE_NULO]}


def test_un_patch_con_nombre_vacio_se_rechaza(ana: Sesion) -> None:
    evento = crear(ana)

    respuesta = ana.patch(ruta(evento), {"nombre": "   "})

    assert respuesta.status_code == 400
    assert respuesta.json() == {"nombre": [MENSAJE_NOMBRE]}


def test_un_patch_con_un_valor_fuera_de_rango_no_cambia_nada(ana: Sesion) -> None:  # RN-20
    evento = crear(ana)

    respuesta = ana.patch(ruta(evento), {"nombre": "Otro", "vigencia_horas": 10**30})

    assert respuesta.status_code == 400
    assert respuesta.json() == {"vigencia_horas": [MENSAJE_HORAS]}
    assert ana.get(ruta(evento)).json() == evento


def test_mover_el_inicio_antes_del_cierre_guardado_da_400_y_no_cambia_nada(
    ana: Sesion,
) -> None:  # RN-5
    evento = crear(ana, inicio="2027-03-14T20:00", cierre_apartados="2027-03-14T19:00")

    respuesta = ana.patch(ruta(evento), {"nombre": "Otro", "inicio": "2027-03-14T10:00"})

    assert respuesta.status_code == 400
    assert respuesta.json() == {
        "cierre_apartados": ["El cierre de apartados no puede ser después del inicio."]
    }
    assert ana.get(ruta(evento)).json() == evento


def test_quitar_el_inicio_con_cierre_guardado_da_400(ana: Sesion) -> None:  # RN-5
    evento = crear(ana, inicio="2027-03-14T20:00", cierre_apartados="2027-03-14T19:00")

    respuesta = ana.patch(ruta(evento), {"inicio": None})

    assert respuesta.status_code == 400
    assert respuesta.json() == {"cierre_apartados": ["Primero pon la fecha de inicio."]}
    assert ana.get(ruta(evento)).json() == evento


def test_se_pueden_mover_inicio_y_cierre_en_la_misma_peticion(ana: Sesion) -> None:  # RN-5
    evento = crear(ana, inicio="2027-03-14T20:00", cierre_apartados="2027-03-14T19:00")

    respuesta = ana.patch(
        ruta(evento), {"inicio": "2027-03-10T20:00", "cierre_apartados": "2027-03-10T18:00"}
    )

    assert respuesta.status_code == 200
    assert respuesta.json()["inicio"] == "2027-03-10T20:00:00-06:00"
    assert respuesta.json()["cierre_apartados"] == "2027-03-10T18:00:00-06:00"


def test_quitar_el_cierre_deja_que_cierre_al_inicio(ana: Sesion) -> None:  # RN-5
    evento = crear(ana, inicio="2027-03-14T20:00", cierre_apartados="2027-03-14T19:00")

    respuesta = ana.patch(ruta(evento), {"cierre_apartados": None})

    assert respuesta.status_code == 200
    assert respuesta.json()["cierre_apartados"] is None


def test_quitar_el_inicio_sin_cierre_es_valido(ana: Sesion) -> None:
    evento = crear(ana, inicio="2027-03-14T20:00")

    respuesta = ana.patch(ruta(evento), {"inicio": None})

    assert respuesta.status_code == 200
    assert respuesta.json()["inicio"] is None


def test_el_precio_en_la_base_es_un_decimal(ana: Sesion) -> None:  # RNF-8
    evento = crear(ana, precio_base="150.5")

    assert Evento.objects.get(pk=evento["id"]).precio_base == Decimal("150.50")


# --- Publicar, pausar, reanudar y cerrar (spec 0005) ---------------------------------------------

FUTURO = "2099-03-15T20:00"
COBRO = {
    "banco": "BBVA",
    "titular": "Ana",
    "cuenta_o_clabe": "032180000118359719",
    "instrucciones": "",
}
ACCIONES = ("publicar", "pausar", "reanudar", "cerrar")
# Todo `POST` sin cuerpo sobre un evento comparte sesión, CSRF, 404 y 405.
POST_SIN_CUERPO = (*ACCIONES, "duplicar")
M_PUBLICA_PRIMERO = "Publica el evento primero."
M_EN_PAUSA = "El evento está en pausa. Reanúdalo para abrir los apartados."


def accion(sesion: Sesion, evento: dict[str, Any], nombre: str) -> Respuesta:
    return sesion.post(f"{ruta(evento)}{nombre}/", None)


def completo(sesion: Sesion) -> dict[str, Any]:
    """Un evento en borrador listo para publicar: inicio, lugares y datos de cobro."""
    evento = crear(sesion, inicio=FUTURO)
    lugares = sesion.pedir("PUT", f"{ruta(evento)}lugares/", {"modalidad": "general", "cupo": 80})
    assert lugares.status_code == 200, lugares.content
    assert sesion.pedir("PUT", "/api/admin/datos-cobro/", COBRO).status_code == 200
    return evento


def publicado(sesion: Sesion) -> dict[str, Any]:
    evento = completo(sesion)
    assert accion(sesion, evento, "publicar").status_code == 200
    return evento


@pytest.mark.parametrize("nombre", POST_SIN_CUERPO)
def test_las_acciones_sin_sesion_responden_401(nombre: str) -> None:  # RN-1
    respuesta = APIClient(enforce_csrf_checks=True).post(f"{RUTA}1/{nombre}/")

    assert respuesta.status_code == 401


@pytest.mark.parametrize("nombre", POST_SIN_CUERPO)
def test_las_acciones_sin_token_csrf_responden_403(
    ana: Sesion, cuenta_a: Cuenta, cliente_de: Any, nombre: str
) -> None:
    evento = crear(ana)
    cliente = cliente_de(cuenta_a)

    respuesta = cliente.post(f"{ruta(evento)}{nombre}/")

    assert respuesta.status_code == 403
    assert respuesta.json() == {"detail": MENSAJE_CSRF}


@pytest.mark.parametrize("nombre", POST_SIN_CUERPO)
def test_las_acciones_con_un_id_inexistente_responden_404(ana: Sesion, nombre: str) -> None:
    assert ana.post(f"{RUTA}999999999/{nombre}/", None).status_code == 404


@pytest.mark.parametrize("nombre", POST_SIN_CUERPO)
@pytest.mark.parametrize("metodo", ["GET", "PUT", "PATCH", "DELETE"])
def test_las_acciones_solo_aceptan_post(ana: Sesion, nombre: str, metodo: str) -> None:
    evento = crear(ana)

    assert ana.pedir(metodo, f"{ruta(evento)}{nombre}/", {}).status_code == 405


def test_publicar_un_evento_completo_responde_el_evento(ana: Sesion) -> None:  # RN-4
    evento = completo(ana)

    respuesta = accion(ana, evento, "publicar")

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert set(cuerpo) == CAMPOS
    assert (cuerpo["id"], cuerpo["estado"], cuerpo["apartados_abiertos"]) == (
        evento["id"],
        "publicado",
        True,
    )


def test_publicar_ignora_el_cuerpo(ana: Sesion) -> None:  # RN-4
    evento = completo(ana)

    respuesta = ana.post(f"{ruta(evento)}publicar/", {"estado": "pausado", "x": 1})

    assert respuesta.status_code == 200
    assert respuesta.json()["estado"] == "publicado"


def test_publicar_incompleto_dice_todo_lo_que_falta(ana: Sesion) -> None:  # RN-3, RN-4
    evento = crear(ana)

    respuesta = accion(ana, evento, "publicar")

    assert respuesta.status_code == 400
    assert respuesta.json() == {
        "inicio": ["Pon la fecha de inicio."],
        "lugares": ["Configura los lugares del evento."],
        "datos_cobro": ["Agrega tus datos de cobro."],
    }
    assert ana.get(ruta(evento)).json()["estado"] == "borrador"


def test_publicar_sin_datos_de_cobro_dice_solo_eso(ana: Sesion) -> None:  # RN-3
    evento = crear(ana, inicio=FUTURO)
    ana.pedir("PUT", f"{ruta(evento)}lugares/", {"modalidad": "general", "cupo": 5})

    respuesta = accion(ana, evento, "publicar")

    assert respuesta.status_code == 400
    assert respuesta.json() == {"datos_cobro": ["Agrega tus datos de cobro."]}


def test_publicar_numerada_sin_lugares_lo_dice(ana: Sesion) -> None:  # RN-9
    evento = crear(ana, inicio=FUTURO)
    ana.pedir(
        "PUT",
        f"{ruta(evento)}lugares/",
        {"modalidad": "numerada", "filas": 2, "columnas": 2, "lugares": []},
    )
    ana.pedir("PUT", "/api/admin/datos-cobro/", COBRO)

    respuesta = accion(ana, evento, "publicar")

    assert respuesta.status_code == 400
    assert respuesta.json() == {"lugares": ["La cuadrícula no tiene lugares."]}


def test_repetir_publicar_responde_200_igual(ana: Sesion) -> None:  # RN-4
    evento = publicado(ana)
    antes = ana.get(ruta(evento)).json()

    respuesta = accion(ana, evento, "publicar")

    assert respuesta.status_code == 200
    assert respuesta.json() == antes


def test_pausar_y_reanudar(ana: Sesion) -> None:  # RN-4
    evento = publicado(ana)

    pausado = accion(ana, evento, "pausar").json()
    assert (pausado["estado"], pausado["apartados_abiertos"]) == ("pausado", False)

    reanudado = accion(ana, evento, "reanudar").json()
    assert (reanudado["estado"], reanudado["apartados_abiertos"]) == ("publicado", True)


def test_repetir_pausar_y_reanudar_responde_200(ana: Sesion) -> None:  # RN-4
    evento = publicado(ana)

    assert accion(ana, evento, "reanudar").json()["estado"] == "publicado"
    accion(ana, evento, "pausar")
    assert accion(ana, evento, "pausar").json()["estado"] == "pausado"


@pytest.mark.parametrize("nombre", ["pausar", "reanudar", "cerrar"])
def test_pausar_reanudar_o_cerrar_un_borrador_responde_409(
    ana: Sesion, nombre: str
) -> None:  # RN-4
    evento = completo(ana)

    respuesta = accion(ana, evento, nombre)

    assert respuesta.status_code == 409
    assert respuesta.json() == {"detail": M_PUBLICA_PRIMERO}


def test_publicar_un_evento_en_pausa_responde_409(ana: Sesion) -> None:  # RN-4
    evento = publicado(ana)
    accion(ana, evento, "pausar")

    respuesta = accion(ana, evento, "publicar")

    assert respuesta.status_code == 409
    assert respuesta.json() == {"detail": M_EN_PAUSA}


def test_cerrar_fija_el_cierre_y_cierra_los_apartados(ana: Sesion) -> None:  # RN-5
    evento = publicado(ana)

    cuerpo = accion(ana, evento, "cerrar").json()

    assert cuerpo["cierre_apartados"] is not None
    assert cuerpo["cierre_apartados"].endswith("-06:00")
    assert cuerpo["apartados_abiertos"] is False
    assert cuerpo["estado"] == "publicado"


def test_cerrar_otra_vez_no_mueve_el_cierre(ana: Sesion) -> None:  # RN-5
    evento = publicado(ana)
    primero = accion(ana, evento, "cerrar").json()

    segundo = accion(ana, evento, "cerrar").json()

    assert segundo["cierre_apartados"] == primero["cierre_apartados"]


def test_mover_el_cierre_a_futuro_reabre_los_apartados(ana: Sesion) -> None:  # RN-5
    evento = publicado(ana)
    accion(ana, evento, "cerrar")

    reabierto = ana.patch(ruta(evento), {"cierre_apartados": "2099-03-15T18:00"})

    assert reabierto.status_code == 200
    assert reabierto.json()["apartados_abiertos"] is True


def test_un_cierre_despues_del_inicio_sigue_siendo_400(ana: Sesion) -> None:  # RN-5
    evento = publicado(ana)

    respuesta = ana.patch(ruta(evento), {"cierre_apartados": "2099-03-16T18:00"})

    assert respuesta.status_code == 400
    assert "cierre_apartados" in respuesta.json()


def test_quitar_el_inicio_de_un_evento_publicado_responde_400(ana: Sesion) -> None:  # RN-4
    evento = publicado(ana)

    respuesta = ana.patch(ruta(evento), {"inicio": None})

    assert respuesta.status_code == 400
    assert respuesta.json() == {"inicio": ["Un evento publicado necesita fecha de inicio."]}
    assert ana.get(ruta(evento)).json()["inicio"] is not None


def test_apartados_abiertos_aparece_en_todas_las_respuestas_del_evento(ana: Sesion) -> None:  # RN-4
    creado = ana.post(RUTA, minimo(inicio=FUTURO))
    assert creado.json()["apartados_abiertos"] is False  # en borrador no hay apartados

    evento = creado.json()
    assert ana.get(ruta(evento)).json()["apartados_abiertos"] is False
    assert ana.patch(ruta(evento), {"nombre": "Otro"}).json()["apartados_abiertos"] is False
    assert ana.get(RUTA).json()[0]["apartados_abiertos"] is False


def test_apartados_abiertos_en_el_listado_de_un_evento_publicado(ana: Sesion) -> None:  # RN-4
    evento = publicado(ana)

    listado = ana.get(RUTA).json()

    assert [(e["id"], e["apartados_abiertos"]) for e in listado] == [(evento["id"], True)]


def test_apartados_abiertos_es_de_solo_lectura(ana: Sesion) -> None:  # RN-4
    respuesta = ana.post(RUTA, minimo(apartados_abiertos=True))

    assert respuesta.status_code == 201
    assert respuesta.json()["apartados_abiertos"] is False


# --- Duplicar (spec 0008) ------------------------------------------------------------------------


def test_duplicar_responde_201_con_el_borrador_nuevo(ana: Sesion) -> None:  # RN-6
    original = publicado(ana)

    respuesta = accion(ana, original, "duplicar")

    assert respuesta.status_code == 201
    nuevo = respuesta.json()
    assert set(nuevo) == CAMPOS
    assert nuevo["id"] != original["id"]
    assert nuevo["slug_publico"] != original["slug_publico"]
    assert (nuevo["estado"], nuevo["inicio"], nuevo["cierre_apartados"]) == ("borrador", None, None)
    assert (nuevo["nombre"], nuevo["modalidad"]) == (original["nombre"], "general")
    assert nuevo["apartados_abiertos"] is False
    assert ana.get(ruta(nuevo)).json() == nuevo


def test_duplicar_ignora_el_cuerpo(ana: Sesion) -> None:  # RN-6
    original = crear(ana)
    cuerpo = {"nombre": "Otro", "estado": "publicado", "inicio": FUTURO}

    respuesta = ana.post(f"{ruta(original)}duplicar/", cuerpo)

    assert respuesta.status_code == 201
    nuevo = respuesta.json()
    assert (nuevo["nombre"], nuevo["estado"], nuevo["inicio"]) == (
        "Función de marzo",
        "borrador",
        None,
    )


def test_cada_peticion_de_duplicar_crea_otro(ana: Sesion) -> None:  # RN-6
    original = crear(ana)

    ids = {accion(ana, original, "duplicar").json()["id"] for _ in range(2)}

    assert len(ids) == 2
    assert len(ana.get(RUTA).json()) == 3
