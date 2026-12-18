"""Casos de uso de eventos: crear, editar, ver y listar (RN-1, RN-4, RN-5, RN-15, RN-20, RN-21)."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.db import IntegrityError

from sala_llena.aplicacion import eventos as casos
from sala_llena.aplicacion.eventos import (
    EventoNoEncontrado,
    crear_evento,
    editar_evento,
    listar_eventos,
    obtener_evento,
)
from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento
from sala_llena.dominio.eventos import EventoInvalido

pytestmark = pytest.mark.django_db

AHORA = datetime(2027, 3, 1, 12, 0, tzinfo=UTC)
INICIO = datetime(2027, 3, 15, 2, 0, tzinfo=UTC)


def nuevo(cuenta: Cuenta, **cambios: Any) -> Evento:
    datos: dict[str, Any] = {"nombre": "Función de marzo", "precio_base": Decimal("150.00")}
    return crear_evento(cuenta, **{**datos, **cambios})


# --- Crear ------------------------------------------------------------------------------------


def test_un_evento_nuevo_nace_en_borrador(cuenta_a: Cuenta) -> None:  # RN-4
    evento = nuevo(cuenta_a)

    evento.refresh_from_db()
    assert evento.estado == "borrador"
    assert evento.cuenta == cuenta_a


def test_un_evento_nuevo_trae_los_defectos(cuenta_a: Cuenta) -> None:  # RN-15, RN-20, RN-21
    evento = nuevo(cuenta_a)

    assert (evento.max_por_apartado, evento.vigencia_horas, evento.prorroga_horas) == (6, 24, 48)
    assert evento.descripcion == ""
    assert evento.pregunta_nota == ""
    assert evento.inicio is None
    assert evento.cierre_apartados is None


def test_crear_guarda_lo_que_se_pide(cuenta_a: Cuenta) -> None:  # RN-5, RN-15, RN-20, RN-21
    evento = nuevo(
        cuenta_a,
        descripcion="Con cena",
        inicio=INICIO,
        cierre_apartados=INICIO - timedelta(hours=3),
        max_por_apartado=4,
        vigencia_horas=12,
        prorroga_horas=72,
        pregunta_nota="¿Alguna alergia?",
    )

    evento.refresh_from_db()
    assert evento.descripcion == "Con cena"
    assert evento.inicio == INICIO
    assert evento.cierre_apartados == INICIO - timedelta(hours=3)
    assert (evento.max_por_apartado, evento.vigencia_horas, evento.prorroga_horas) == (4, 12, 72)
    assert evento.pregunta_nota == "¿Alguna alergia?"


def test_el_slug_lleva_el_nombre_y_un_codigo(cuenta_a: Cuenta) -> None:
    evento = nuevo(cuenta_a)

    assert evento.slug_publico.startswith("funcion-de-marzo-")
    assert len(evento.slug_publico) == len("funcion-de-marzo-") + 6


def test_dos_eventos_con_el_mismo_nombre_tienen_slugs_distintos(cuenta_a: Cuenta) -> None:
    assert nuevo(cuenta_a).slug_publico != nuevo(cuenta_a).slug_publico


def test_si_el_primer_codigo_choca_se_usa_otro(
    cuenta_a: Cuenta, monkeypatch: pytest.MonkeyPatch
) -> None:
    codigos: Iterator[str] = iter(["K7M2QX", "K7M2QX", "ZZZZZZ"])
    monkeypatch.setattr(casos, "generar_codigo", lambda: next(codigos))
    primero = nuevo(cuenta_a)

    segundo = nuevo(cuenta_a)

    assert primero.slug_publico == "funcion-de-marzo-k7m2qx"
    assert segundo.slug_publico == "funcion-de-marzo-zzzzzz"


def test_tras_cinco_choques_se_lanza_el_error(
    cuenta_a: Cuenta, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(casos, "generar_codigo", lambda: "K7M2QX")
    nuevo(cuenta_a)

    with pytest.raises(IntegrityError):
        nuevo(cuenta_a)

    assert Evento.objects.count() == 1


def test_crear_con_datos_invalidos_no_guarda_nada(cuenta_a: Cuenta) -> None:  # RN-12, RN-5
    with pytest.raises(EventoInvalido) as error:
        nuevo(cuenta_a, precio_base=Decimal("-1"), cierre_apartados=INICIO)

    assert set(error.value.errores) == {"precio_base", "cierre_apartados"}
    assert Evento.objects.count() == 0


# --- Editar -----------------------------------------------------------------------------------


def test_cambiar_el_nombre_no_cambia_el_slug(cuenta_a: Cuenta) -> None:
    evento = nuevo(cuenta_a)
    slug = evento.slug_publico

    editado = editar_evento(cuenta_a, evento.pk, {"nombre": "Otra función"})

    editado.refresh_from_db()
    assert editado.nombre == "Otra función"
    assert editado.slug_publico == slug


def test_editar_cambia_solo_lo_enviado(cuenta_a: Cuenta) -> None:
    evento = nuevo(cuenta_a, inicio=INICIO, descripcion="Con cena")

    editado = editar_evento(cuenta_a, evento.pk, {"max_por_apartado": 2})

    editado.refresh_from_db()
    assert editado.max_por_apartado == 2
    assert editado.inicio == INICIO
    assert editado.descripcion == "Con cena"
    assert editado.precio_base == Decimal("150.00")


def test_editar_nunca_toca_slug_estado_cuenta_ni_creacion(
    cuenta_a: Cuenta, cuenta_b: Cuenta
) -> None:  # RN-4
    evento = nuevo(cuenta_a)
    antes = (evento.slug_publico, evento.estado, evento.cuenta_id, evento.creado_en)

    editado = editar_evento(
        cuenta_a,
        evento.pk,
        {
            "slug_publico": "otro",
            "estado": "publicado",
            "cuenta": cuenta_b,
            "creado_en": AHORA,
            "nombre": "Nuevo",
        },
    )

    editado.refresh_from_db()
    assert (editado.slug_publico, editado.estado, editado.cuenta_id, editado.creado_en) == antes
    assert editado.nombre == "Nuevo"


def test_mover_el_inicio_antes_del_cierre_guardado_no_cambia_nada(cuenta_a: Cuenta) -> None:  # RN-5
    evento = nuevo(cuenta_a, inicio=INICIO, cierre_apartados=INICIO - timedelta(hours=1))

    with pytest.raises(EventoInvalido) as error:
        editar_evento(
            cuenta_a, evento.pk, {"nombre": "Otro", "inicio": INICIO - timedelta(hours=5)}
        )

    assert list(error.value.errores) == ["cierre_apartados"]
    evento.refresh_from_db()
    assert evento.nombre == "Función de marzo"
    assert evento.inicio == INICIO


def test_quitar_el_inicio_con_cierre_guardado_se_rechaza(cuenta_a: Cuenta) -> None:  # RN-5
    evento = nuevo(cuenta_a, inicio=INICIO, cierre_apartados=INICIO)

    with pytest.raises(EventoInvalido) as error:
        editar_evento(cuenta_a, evento.pk, {"inicio": None})

    assert list(error.value.errores) == ["cierre_apartados"]


def test_quitar_el_inicio_sin_cierre_es_valido(cuenta_a: Cuenta) -> None:
    evento = nuevo(cuenta_a, inicio=INICIO)

    editado = editar_evento(cuenta_a, evento.pk, {"inicio": None})

    assert editado.inicio is None


def test_editar_valida_la_configuracion_completa(cuenta_a: Cuenta) -> None:  # RN-20
    evento = nuevo(cuenta_a)

    with pytest.raises(EventoInvalido) as error:
        editar_evento(cuenta_a, evento.pk, {"vigencia_horas": 721})

    assert list(error.value.errores) == ["vigencia_horas"]
    evento.refresh_from_db()
    assert evento.vigencia_horas == 24


# --- RN-1: aislamiento ------------------------------------------------------------------------


def test_obtener_un_evento_ajeno_no_lo_encuentra(
    cuenta_a: Cuenta, cuenta_b: Cuenta
) -> None:  # RN-1
    evento = nuevo(cuenta_a)

    with pytest.raises(EventoNoEncontrado):
        obtener_evento(cuenta_b, evento.pk)


def test_obtener_un_evento_inexistente_no_lo_encuentra(cuenta_a: Cuenta) -> None:
    with pytest.raises(EventoNoEncontrado):
        obtener_evento(cuenta_a, 999_999)


def test_obtener_devuelve_el_evento_propio(cuenta_a: Cuenta) -> None:
    evento = nuevo(cuenta_a)

    assert obtener_evento(cuenta_a, evento.pk) == evento


def test_editar_un_evento_ajeno_no_lo_encuentra_ni_lo_cambia(
    cuenta_a: Cuenta, cuenta_b: Cuenta
) -> None:  # RN-1
    evento = nuevo(cuenta_a)

    with pytest.raises(EventoNoEncontrado):
        editar_evento(cuenta_b, evento.pk, {"nombre": "Robado"})

    evento.refresh_from_db()
    assert evento.nombre == "Función de marzo"


def test_listar_no_incluye_eventos_ajenos(cuenta_a: Cuenta, cuenta_b: Cuenta) -> None:  # RN-1
    propio = nuevo(cuenta_a, nombre="Mío")
    nuevo(cuenta_b, nombre="Ajeno")

    assert listar_eventos(cuenta_a, AHORA) == [propio]


# --- Orden del listado ------------------------------------------------------------------------


def _evento_con(
    cuenta: Cuenta, nombre: str, inicio: datetime | None, creado_en: datetime | None = None
) -> Evento:
    return Evento.objects.create(
        cuenta=cuenta,
        nombre=nombre,
        slug_publico=nombre.lower(),
        precio_base=Decimal("0.00"),
        inicio=inicio,
        creado_en=creado_en or AHORA - timedelta(days=30),
    )


def test_el_listado_va_en_tres_grupos(cuenta_a: Cuenta) -> None:
    dia = timedelta(days=1)
    # Se crean desordenados a propósito.
    _evento_con(cuenta_a, "pasado-viejo", AHORA - 5 * dia)
    _evento_con(cuenta_a, "proximo-lejano", AHORA + 9 * dia)
    _evento_con(cuenta_a, "sin-inicio-viejo", None, AHORA - 10 * dia)
    _evento_con(cuenta_a, "pasado-reciente", AHORA - dia)
    _evento_con(cuenta_a, "proximo-cercano", AHORA + dia)
    _evento_con(cuenta_a, "sin-inicio-nuevo", None, AHORA - dia)
    _evento_con(cuenta_a, "justo-ahora", AHORA)  # `inicio == ahora` cuenta como próximo

    nombres = [e.nombre for e in listar_eventos(cuenta_a, AHORA)]

    assert nombres == [
        "justo-ahora",
        "proximo-cercano",
        "proximo-lejano",
        "sin-inicio-nuevo",
        "sin-inicio-viejo",
        "pasado-reciente",
        "pasado-viejo",
    ]


def test_el_empate_se_resuelve_por_creacion_y_luego_por_id(cuenta_a: Cuenta) -> None:
    fecha = AHORA + timedelta(days=3)
    viejo = _evento_con(cuenta_a, "viejo", fecha, AHORA - timedelta(days=2))
    nuevo_ = _evento_con(cuenta_a, "nuevo", fecha, AHORA - timedelta(days=1))
    mismo_1 = _evento_con(cuenta_a, "mismo-1", fecha, AHORA)
    mismo_2 = _evento_con(cuenta_a, "mismo-2", fecha, AHORA)

    assert listar_eventos(cuenta_a, AHORA) == [mismo_2, mismo_1, nuevo_, viejo]


def test_el_empate_entre_pasados_tambien_va_por_creacion(cuenta_a: Cuenta) -> None:
    fecha = AHORA - timedelta(days=3)
    viejo = _evento_con(cuenta_a, "viejo", fecha, AHORA - timedelta(days=2))
    nuevo_ = _evento_con(cuenta_a, "nuevo", fecha, AHORA - timedelta(days=1))

    assert listar_eventos(cuenta_a, AHORA) == [nuevo_, viejo]


def test_listar_es_una_sola_consulta(cuenta_a: Cuenta, django_assert_num_queries: Any) -> None:
    nuevo(cuenta_a)
    nuevo(cuenta_a, inicio=INICIO)

    with django_assert_num_queries(1):
        listar_eventos(cuenta_a, AHORA)
