"""Casos de uso de eventos: crear, editar, ver, listar y cambiar de estado (RN-1, RN-3, RN-4, RN-5,
RN-9, RN-15, RN-20, RN-21)."""

from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.db import IntegrityError

from sala_llena.aplicacion import eventos as casos
from sala_llena.aplicacion.cobro import guardar_datos_cobro
from sala_llena.aplicacion.eventos import (
    EventoNoEncontrado,
    apartados_abiertos,
    cerrar_apartados,
    crear_evento,
    editar_evento,
    listar_eventos,
    obtener_evento,
    pausar_evento,
    publicar_evento,
    reanudar_evento,
)
from sala_llena.aplicacion.lugares import PedidoGeneral, PedidoNumerada, configurar_lugares
from sala_llena.datos.cobro import DatosCobro
from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento
from sala_llena.datos.lugares import Lugar
from sala_llena.dominio.eventos import (
    EventoInvalido,
    NoSePuedePublicar,
    TransicionInvalida,
)
from sala_llena.dominio.lugares import LugarPedido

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


# --- Publicar, pausar, reanudar y cerrar (RN-3, RN-4, RN-5, RN-9) --------------------------------


def con_cobro(cuenta: Cuenta) -> None:
    guardar_datos_cobro(
        cuenta,
        banco="BBVA",
        titular="Ana",
        cuenta_o_clabe="032180000118359719",
        instrucciones="",
    )


def completo(cuenta: Cuenta, *, numerada: bool = False, **cambios: Any) -> Evento:
    """Un evento en borrador con inicio, lugares y datos de cobro: listo para publicar."""
    evento = nuevo(cuenta, **{"inicio": INICIO, **cambios})
    if numerada:
        lugares = [LugarPedido(None, 0, 0, "A1", None)]
        pedido: PedidoNumerada | PedidoGeneral = PedidoNumerada(1, 1, lugares)
    else:
        pedido = PedidoGeneral(20)
    configurar_lugares(cuenta, evento.pk, pedido, AHORA)
    con_cobro(cuenta)
    evento.refresh_from_db()
    return evento


def guardado(evento: Evento) -> dict[str, Any]:
    return dict(Evento.objects.filter(pk=evento.pk).values().get())


@pytest.mark.parametrize("numerada", [False, True])
def test_publicar_un_evento_completo_lo_publica(cuenta_a: Cuenta, numerada: bool) -> None:  # RN-4
    evento = completo(cuenta_a, numerada=numerada)

    publicado = publicar_evento(cuenta_a, evento.pk)

    assert publicado.estado == "publicado"
    assert Evento.objects.get(pk=evento.pk).estado == "publicado"


def test_publicar_sin_inicio_se_rechaza_y_sigue_en_borrador(cuenta_a: Cuenta) -> None:  # RN-4
    evento = completo(cuenta_a, inicio=None)

    with pytest.raises(NoSePuedePublicar) as error:
        publicar_evento(cuenta_a, evento.pk)

    assert error.value.errores == {"inicio": "Pon la fecha de inicio."}
    assert Evento.objects.get(pk=evento.pk).estado == "borrador"


def test_publicar_sin_modalidad_se_rechaza(cuenta_a: Cuenta) -> None:  # RN-4
    evento = nuevo(cuenta_a, inicio=INICIO)
    con_cobro(cuenta_a)

    with pytest.raises(NoSePuedePublicar) as error:
        publicar_evento(cuenta_a, evento.pk)

    assert error.value.errores == {"lugares": "Configura los lugares del evento."}


def test_publicar_numerada_sin_lugares_se_rechaza(cuenta_a: Cuenta) -> None:  # RN-9
    evento = nuevo(cuenta_a, inicio=INICIO)
    configurar_lugares(cuenta_a, evento.pk, PedidoNumerada(2, 2, []), AHORA)
    con_cobro(cuenta_a)

    with pytest.raises(NoSePuedePublicar) as error:
        publicar_evento(cuenta_a, evento.pk)

    assert error.value.errores == {"lugares": "La cuadrícula no tiene lugares."}


def test_un_lugar_desactivado_no_cuenta(cuenta_a: Cuenta) -> None:  # RN-9
    evento = completo(cuenta_a, numerada=True)
    Lugar.objects.filter(evento=evento).update(activo=False)

    with pytest.raises(NoSePuedePublicar) as error:
        publicar_evento(cuenta_a, evento.pk)

    assert error.value.errores == {"lugares": "La cuadrícula no tiene lugares."}


def test_publicar_sin_datos_de_cobro_se_rechaza(cuenta_a: Cuenta) -> None:  # RN-3
    evento = completo(cuenta_a)
    DatosCobro.objects.all().delete()

    with pytest.raises(NoSePuedePublicar) as error:
        publicar_evento(cuenta_a, evento.pk)

    assert error.value.errores == {"datos_cobro": "Agrega tus datos de cobro."}


def test_los_datos_de_cobro_de_otra_cuenta_no_cuentan(
    cuenta_a: Cuenta, cuenta_b: Cuenta
) -> None:  # RN-3, RN-1
    evento = completo(cuenta_a)
    DatosCobro.objects.filter(cuenta=cuenta_a).delete()
    con_cobro(cuenta_b)

    with pytest.raises(NoSePuedePublicar) as error:
        publicar_evento(cuenta_a, evento.pk)

    assert set(error.value.errores) == {"datos_cobro"}


def test_publicar_sin_nada_junta_todas_las_faltas(cuenta_a: Cuenta) -> None:  # RN-3, RN-4
    evento = nuevo(cuenta_a)

    with pytest.raises(NoSePuedePublicar) as error:
        publicar_evento(cuenta_a, evento.pk)

    assert set(error.value.errores) == {"inicio", "lugares", "datos_cobro"}


def test_publicar_con_inicio_pasado_deja_los_apartados_cerrados(cuenta_a: Cuenta) -> None:  # RN-4
    evento = completo(cuenta_a, inicio=AHORA - timedelta(days=1))

    publicado = publicar_evento(cuenta_a, evento.pk)

    assert publicado.estado == "publicado"
    assert apartados_abiertos(publicado, AHORA) is False


def test_publicar_con_inicio_futuro_abre_los_apartados(cuenta_a: Cuenta) -> None:  # RN-4
    publicado = publicar_evento(cuenta_a, completo(cuenta_a).pk)

    assert apartados_abiertos(publicado, AHORA) is True


def test_repetir_publicar_no_cambia_nada_ni_revisa_requisitos(cuenta_a: Cuenta) -> None:  # RN-4
    evento = completo(cuenta_a)
    publicar_evento(cuenta_a, evento.pk)
    antes = guardado(evento)
    DatosCobro.objects.all().delete()  # si volviera a revisar, fallaría

    otra_vez = publicar_evento(cuenta_a, evento.pk)

    assert otra_vez.estado == "publicado"
    assert guardado(evento) == antes


def test_pausar_y_reanudar(cuenta_a: Cuenta) -> None:  # RN-4
    evento = completo(cuenta_a)
    publicar_evento(cuenta_a, evento.pk)

    pausado = pausar_evento(cuenta_a, evento.pk)
    assert pausado.estado == "pausado"
    assert apartados_abiertos(pausado, AHORA) is False

    reanudado = reanudar_evento(cuenta_a, evento.pk)
    assert reanudado.estado == "publicado"
    assert apartados_abiertos(reanudado, AHORA) is True


def test_repetir_pausar_o_reanudar_no_cambia_nada(cuenta_a: Cuenta) -> None:  # RN-4
    evento = completo(cuenta_a)
    publicar_evento(cuenta_a, evento.pk)

    reanudar_evento(cuenta_a, evento.pk)
    assert Evento.objects.get(pk=evento.pk).estado == "publicado"

    pausar_evento(cuenta_a, evento.pk)
    antes = guardado(evento)
    assert pausar_evento(cuenta_a, evento.pk).estado == "pausado"
    assert guardado(evento) == antes


def test_pausar_o_reanudar_un_borrador_lanza_y_no_escribe(cuenta_a: Cuenta) -> None:  # RN-4
    evento = completo(cuenta_a)
    antes = guardado(evento)

    for accion in (pausar_evento, reanudar_evento):
        with pytest.raises(TransicionInvalida) as error:
            accion(cuenta_a, evento.pk)
        assert error.value.mensaje == "Publica el evento primero."

    assert guardado(evento) == antes


def test_publicar_un_evento_en_pausa_lanza_y_no_escribe(cuenta_a: Cuenta) -> None:  # RN-4
    evento = completo(cuenta_a)
    publicar_evento(cuenta_a, evento.pk)
    pausar_evento(cuenta_a, evento.pk)
    antes = guardado(evento)

    with pytest.raises(TransicionInvalida) as error:
        publicar_evento(cuenta_a, evento.pk)

    assert error.value.mensaje == "El evento está en pausa. Reanúdalo para abrir los apartados."
    assert guardado(evento) == antes


def test_cerrar_fija_el_cierre_en_este_momento(cuenta_a: Cuenta) -> None:  # RN-5
    evento = completo(cuenta_a)
    publicar_evento(cuenta_a, evento.pk)

    cerrado = cerrar_apartados(cuenta_a, evento.pk, AHORA)

    assert cerrado.cierre_apartados == AHORA
    assert Evento.objects.get(pk=evento.pk).cierre_apartados == AHORA
    assert apartados_abiertos(cerrado, AHORA) is False


def test_cerrar_otra_vez_no_mueve_el_cierre(cuenta_a: Cuenta) -> None:  # RN-5
    evento = completo(cuenta_a)
    publicar_evento(cuenta_a, evento.pk)
    cerrar_apartados(cuenta_a, evento.pk, AHORA)

    cerrar_apartados(cuenta_a, evento.pk, AHORA + timedelta(hours=1))

    assert Evento.objects.get(pk=evento.pk).cierre_apartados == AHORA


def test_cerrar_un_evento_en_pausa_fija_el_cierre(cuenta_a: Cuenta) -> None:  # RN-5
    evento = completo(cuenta_a)
    publicar_evento(cuenta_a, evento.pk)
    pausar_evento(cuenta_a, evento.pk)

    cerrar_apartados(cuenta_a, evento.pk, AHORA)
    reanudado = reanudar_evento(cuenta_a, evento.pk)

    assert reanudado.cierre_apartados == AHORA
    assert apartados_abiertos(reanudado, AHORA) is False


def test_cerrar_un_borrador_lanza(cuenta_a: Cuenta) -> None:  # RN-5
    evento = completo(cuenta_a)

    with pytest.raises(TransicionInvalida):
        cerrar_apartados(cuenta_a, evento.pk, AHORA)

    assert Evento.objects.get(pk=evento.pk).cierre_apartados is None


def test_cerrar_despues_del_inicio_no_cambia_nada(cuenta_a: Cuenta) -> None:  # RN-5
    evento = completo(cuenta_a, inicio=AHORA - timedelta(days=1))
    publicar_evento(cuenta_a, evento.pk)
    antes = guardado(evento)

    cerrar_apartados(cuenta_a, evento.pk, AHORA)

    assert guardado(evento) == antes


def test_cerrar_con_el_cierre_ya_pasado_no_lo_mueve(cuenta_a: Cuenta) -> None:  # RN-5
    pasado = AHORA - timedelta(hours=2)
    evento = completo(cuenta_a, cierre_apartados=pasado)
    publicar_evento(cuenta_a, evento.pk)

    cerrar_apartados(cuenta_a, evento.pk, AHORA)

    assert Evento.objects.get(pk=evento.pk).cierre_apartados == pasado


def test_mover_el_cierre_a_futuro_reabre_los_apartados(cuenta_a: Cuenta) -> None:  # RN-5
    evento = completo(cuenta_a)
    publicar_evento(cuenta_a, evento.pk)
    cerrar_apartados(cuenta_a, evento.pk, AHORA)

    reabierto = editar_evento(cuenta_a, evento.pk, {"cierre_apartados": AHORA + timedelta(days=2)})

    assert apartados_abiertos(reabierto, AHORA) is True


def test_quitar_el_cierre_reabre_los_apartados(cuenta_a: Cuenta) -> None:  # RN-5
    evento = completo(cuenta_a)
    publicar_evento(cuenta_a, evento.pk)
    cerrar_apartados(cuenta_a, evento.pk, AHORA)

    reabierto = editar_evento(cuenta_a, evento.pk, {"cierre_apartados": None})

    assert apartados_abiertos(reabierto, AHORA) is True


@pytest.mark.parametrize("pausado", [False, True])
def test_quitar_el_inicio_de_un_evento_publicado_o_pausado_se_rechaza(
    cuenta_a: Cuenta, pausado: bool
) -> None:  # RN-4
    evento = completo(cuenta_a)
    publicar_evento(cuenta_a, evento.pk)
    if pausado:
        pausar_evento(cuenta_a, evento.pk)
    antes = guardado(evento)

    with pytest.raises(EventoInvalido) as error:
        editar_evento(cuenta_a, evento.pk, {"inicio": None})

    assert error.value.errores == {"inicio": "Un evento publicado necesita fecha de inicio."}
    assert guardado(evento) == antes


def test_quitar_el_inicio_de_un_borrador_sin_cierre_es_valido(cuenta_a: Cuenta) -> None:  # RN-4
    evento = completo(cuenta_a)

    assert editar_evento(cuenta_a, evento.pk, {"inicio": None}).inicio is None


def test_las_acciones_con_un_evento_ajeno_no_lo_encuentran_ni_lo_cambian(
    cuenta_a: Cuenta, cuenta_b: Cuenta
) -> None:  # RN-1
    evento = completo(cuenta_a)
    publicar_evento(cuenta_a, evento.pk)
    antes = guardado(evento)

    acciones: list[Callable[[], Evento]] = [
        lambda: publicar_evento(cuenta_b, evento.pk),
        lambda: pausar_evento(cuenta_b, evento.pk),
        lambda: reanudar_evento(cuenta_b, evento.pk),
        lambda: cerrar_apartados(cuenta_b, evento.pk, AHORA),
    ]
    for accion in acciones:
        with pytest.raises(EventoNoEncontrado):
            accion()

    assert guardado(evento) == antes
