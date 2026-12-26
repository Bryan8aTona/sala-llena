"""RN-1 y RNF-2: toda ruta de administración exige sesión y está aislada por cuenta.

Cuando agregues una ruta bajo `/api/admin/` (nombre `admin-…`), esta prueba falla hasta que la
clasifiques:

- `AISLADAS`: la ruta devuelve o cambia datos de una cuenta. Declara un `Caso` que crea el
  recurso con la cuenta A y comprueba, con la sesión de la cuenta B, que no lo ve ni lo toca.
  El `Caso` debe cubrir todos los métodos de la ruta.
- `EXENTAS`: la ruta no recibe ni devuelve datos de una cuenta. Solo con una razón escrita.
"""

import json
import uuid
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Literal

import pytest
from django.urls import URLPattern, URLResolver, get_resolver, reverse
from django.urls.converters import IntConverter, UUIDConverter
from rest_framework.test import APIClient

from sala_llena.aplicacion.cobro import guardar_datos_cobro
from sala_llena.aplicacion.eventos import crear_evento, pausar_evento, publicar_evento
from sala_llena.aplicacion.gastos import agregar_gasto
from sala_llena.aplicacion.lugares import PedidoGeneral, configurar_lugares
from sala_llena.aplicacion.ventas import PedidoVenta, Venta, registrar_venta
from sala_llena.datos.apartados import Apartado, Asignacion
from sala_llena.datos.cobro import DatosCobro
from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento
from sala_llena.datos.gastos import Gasto
from sala_llena.datos.historial import RegistroHistorial
from sala_llena.datos.lugares import Lugar
from sala_llena.dominio.apartados import Tipo

PREFIJO_ADMIN = "api/admin/"
METODOS_ESTANDAR = ("DELETE", "GET", "PATCH", "POST", "PUT")
CUERPO = frozenset({"POST", "PUT", "PATCH"})
URLCONF_RUTA_NUEVA = "tests.api.urls_ruta_nueva"

ClienteDe = Callable[[Cuenta], APIClient]
TokenCsrf = Callable[[APIClient], str]


def _sin_argumentos(recurso: Any) -> dict[str, Any]:
    return {}


@dataclass(frozen=True)
class Caso:
    """Cómo comprobar que la cuenta B no ve ni toca lo que la cuenta A crea en una ruta.

    `tipo` fija lo esperado con la sesión de B (RN-1):
    - `detalle`: ruta con identificador. Responde 404, igual que uno inexistente
      (`argumentos_inexistentes` da esos argumentos).
    - `coleccion`: listado o ruta sin identificador. `GET` da 200 sin la `marca` de A (un texto
      único que `crear` pone en los datos de A). `POST` crea a nombre de B: `dueno_de_lo_creado`
      toma el cuerpo de la respuesta y devuelve la cuenta dueña.
    - `singular`: un recurso propio por cuenta. Nunca aparece la `marca` de A; el estado exacto
      de cada método lo declara `esperado` (404 mientras B no tenga datos, o 200 con los suyos).
    """

    tipo: Literal["detalle", "coleccion", "singular"]
    metodos: tuple[str, ...]
    crear: Callable[[Cuenta], Any]
    argumentos: Callable[[Any], dict[str, Any]] = _sin_argumentos
    estado: Callable[[Any], Any] | None = None
    cuerpo: Mapping[str, Any] = field(default_factory=dict)
    marca: str | None = None
    argumentos_inexistentes: Mapping[str, Any] | None = None
    esperado: Mapping[str, int] = field(default_factory=dict)
    dueno_de_lo_creado: Callable[[dict[str, Any]], Cuenta] | None = None


EXENTAS: dict[str, str] = {
    "admin-sesion": "Opera sobre la sesión de quien pide y no recibe identificadores.",
}


def _evento_de(cuenta: Cuenta) -> Evento:
    return crear_evento(cuenta, nombre="Evento secreto de Ana", precio_base=Decimal("150.00"))


def _guardado(evento: Evento) -> dict[str, Any]:
    """Todos los campos guardados del evento, para comprobar que no cambió."""
    return dict(Evento.objects.filter(pk=evento.pk).values().get())


def _guardado_con_lugares(evento: Evento) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    lugares = Lugar.objects.filter(evento=evento).order_by("id").values()
    return _guardado(evento), [dict(lugar) for lugar in lugares]


def _completo_de(cuenta: Cuenta) -> Evento:
    """Borrador con inicio, lugares y datos de cobro: `publicar` sí lo cambiaría."""
    evento = crear_evento(
        cuenta,
        nombre="Evento secreto de Ana",
        precio_base=Decimal("150.00"),
        inicio=datetime(2099, 3, 15, 20, 0, tzinfo=UTC),
    )
    configurar_lugares(cuenta, evento.pk, PedidoGeneral(10), datetime.now(UTC))
    _datos_cobro_de(cuenta)
    return evento


def _publicado_de(cuenta: Cuenta) -> Evento:
    evento = _completo_de(cuenta)
    publicar_evento(cuenta, evento.pk)
    return evento


def _pausado_de(cuenta: Cuenta) -> Evento:
    evento = _publicado_de(cuenta)
    pausar_evento(cuenta, evento.pk)
    return evento


def _accion_aislada(crear: Callable[[Cuenta], Evento]) -> Caso:
    return Caso(
        tipo="detalle",
        metodos=("POST",),
        crear=crear,
        argumentos=lambda evento: {"pk": evento.pk},
        argumentos_inexistentes={"pk": 999_999_999},
        estado=_guardado,
    )


def _con_venta_de(cuenta: Cuenta) -> tuple[Evento, Venta]:
    evento = _evento_de(cuenta)
    configurar_lugares(cuenta, evento.pk, PedidoGeneral(10), datetime.now(UTC))
    pedido = PedidoVenta(uuid.uuid4(), Tipo.EFECTIVO, "Comprador secreto de Ana", cantidad=2)
    venta, _ = registrar_venta(cuenta, evento.pk, pedido, datetime.now(UTC))
    return evento, venta


def _guardado_con_ventas(evento: Evento) -> tuple[Any, ...]:
    """El evento, sus lugares, apartados, asignaciones e historial."""
    consultas = (
        Apartado.objects.filter(evento=evento),
        Asignacion.objects.filter(apartado__evento=evento),
        RegistroHistorial.objects.filter(evento=evento),
    )
    return (
        _guardado_con_lugares(evento),
        *([dict(fila) for fila in consulta.order_by("id").values()] for consulta in consultas),
    )


def _con_gasto_de(cuenta: Cuenta) -> tuple[Evento, Gasto]:
    evento = _evento_de(cuenta)
    gasto, _ = agregar_gasto(
        cuenta, evento.pk, uuid.uuid4(), "Gasto secreto de Ana", Decimal("5000")
    )
    return evento, gasto


def _guardado_con_gastos(evento: Evento) -> tuple[Any, ...]:
    """El evento, sus gastos e historial."""
    consultas = (
        Gasto.objects.filter(evento=evento),
        RegistroHistorial.objects.filter(evento=evento),
    )
    return (
        _guardado(evento),
        *([dict(fila) for fila in consulta.order_by("id").values()] for consulta in consultas),
    )


def _con_lugares_y_gasto_de(cuenta: Cuenta) -> Evento:
    """Con todo lo que `duplicar` copia."""
    evento, _ = _con_gasto_de(cuenta)
    configurar_lugares(cuenta, evento.pk, PedidoGeneral(3), datetime.now(UTC))
    return evento


def _guardado_para_duplicar(evento: Evento) -> tuple[Any, ...]:
    """Lo del evento y los totales de cada tabla: una copia creada antes del 404 se vería."""
    modelos = (Evento, Lugar, Gasto, RegistroHistorial)
    return (
        _guardado_con_lugares(evento),
        _guardado_con_gastos(evento),
        *(modelo.objects.count() for modelo in modelos),
    )


def _datos_cobro_de(cuenta: Cuenta) -> DatosCobro:
    return guardar_datos_cobro(
        cuenta,
        banco="BBVA",
        titular="Titular secreto de Ana",
        cuenta_o_clabe="032180000118359719",
        instrucciones="",
    )


def _datos_cobro_guardados(datos: DatosCobro) -> dict[str, Any]:
    return dict(DatosCobro.objects.filter(pk=datos.pk).values().get())


AISLADAS: dict[str, Caso] = {
    "admin-eventos": Caso(
        tipo="coleccion",
        metodos=("GET", "POST"),
        crear=_evento_de,
        estado=_guardado,
        cuerpo={"nombre": "Evento de Beto", "precio_base": "10"},
        marca="Evento secreto de Ana",
        dueno_de_lo_creado=lambda cuerpo: Evento.objects.get(pk=cuerpo["id"]).cuenta,
    ),
    "admin-evento": Caso(
        tipo="detalle",
        metodos=("GET", "PATCH"),
        crear=_evento_de,
        argumentos=lambda evento: {"pk": evento.pk},
        argumentos_inexistentes={"pk": 999_999_999},
        estado=_guardado,
        cuerpo={"nombre": "Robado por Beto"},
    ),
    "admin-evento-lugares": Caso(
        tipo="detalle",
        metodos=("GET", "PUT"),
        crear=_evento_de,
        argumentos=lambda evento: {"pk": evento.pk},
        argumentos_inexistentes={"pk": 999_999_999},
        estado=_guardado_con_lugares,
        cuerpo={"modalidad": "general", "cupo": 5},
    ),
    "admin-evento-ventas": Caso(
        tipo="detalle",
        metodos=("GET", "POST"),
        crear=lambda cuenta: _con_venta_de(cuenta)[0],
        argumentos=lambda evento: {"pk": evento.pk},
        argumentos_inexistentes={"pk": 999_999_999},
        estado=_guardado_con_ventas,
        cuerpo={
            "clave": "11111111-1111-4111-8111-111111111111",
            "tipo": "efectivo",
            "nombre": "Venta de Beto",
            "cantidad": 1,
        },
    ),
    "admin-venta-anular": Caso(
        tipo="detalle",
        metodos=("POST",),
        crear=_con_venta_de,
        argumentos=lambda par: {"pk": par[0].pk, "venta_id": par[1].id},
        argumentos_inexistentes={"pk": 999_999_999, "venta_id": 999_999_999},
        estado=lambda par: _guardado_con_ventas(par[0]),
    ),
    "admin-evento-gastos": Caso(
        tipo="detalle",
        metodos=("GET", "POST"),
        crear=lambda cuenta: _con_gasto_de(cuenta)[0],
        argumentos=lambda evento: {"pk": evento.pk},
        argumentos_inexistentes={"pk": 999_999_999},
        estado=_guardado_con_gastos,
        cuerpo={
            "clave": "11111111-1111-4111-8111-111111111111",
            "concepto": "Gasto de Beto",
            "monto": "1",
        },
    ),
    "admin-gasto": Caso(
        tipo="detalle",
        metodos=("PATCH",),
        crear=_con_gasto_de,
        argumentos=lambda par: {"pk": par[0].pk, "gasto_id": par[1].pk},
        argumentos_inexistentes={"pk": 999_999_999, "gasto_id": 999_999_999},
        estado=lambda par: _guardado_con_gastos(par[0]),
        cuerpo={"concepto": "Robado por Beto"},
    ),
    "admin-gasto-anular": Caso(
        tipo="detalle",
        metodos=("POST",),
        crear=_con_gasto_de,
        argumentos=lambda par: {"pk": par[0].pk, "gasto_id": par[1].pk},
        argumentos_inexistentes={"pk": 999_999_999, "gasto_id": 999_999_999},
        estado=lambda par: _guardado_con_gastos(par[0]),
    ),
    "admin-evento-publicar": _accion_aislada(_completo_de),
    "admin-evento-pausar": _accion_aislada(_publicado_de),
    "admin-evento-reanudar": _accion_aislada(_pausado_de),
    "admin-evento-cerrar": _accion_aislada(_publicado_de),
    "admin-evento-duplicar": Caso(
        tipo="detalle",
        metodos=("POST",),
        crear=_con_lugares_y_gasto_de,
        argumentos=lambda evento: {"pk": evento.pk},
        argumentos_inexistentes={"pk": 999_999_999},
        estado=_guardado_para_duplicar,
    ),
    # B aún no tiene datos: su GET da 404; su PUT crea los suyos y no toca los de A.
    "admin-datos-cobro": Caso(
        tipo="singular",
        metodos=("GET", "PUT"),
        crear=_datos_cobro_de,
        estado=_datos_cobro_guardados,
        cuerpo={"banco": "Banorte", "titular": "Beto Ruiz", "cuenta_o_clabe": "1234567890"},
        marca="Titular secreto de Ana",
        esperado={"GET": 404, "PUT": 200},
    ),
}


@dataclass(frozen=True)
class RutaAdmin:
    nombre: str | None
    patron: str
    metodos: tuple[str, ...]
    argumentos: dict[str, Any]

    def url(self, urlconf: str | None = None) -> str:
        assert self.nombre, f"La ruta {self.patron!r} no tiene nombre."
        return reverse(self.nombre, kwargs=self.argumentos, urlconf=urlconf)


def _valor_ficticio(convertidor: Any) -> Any:
    if isinstance(convertidor, IntConverter):
        return 1
    if isinstance(convertidor, UUIDConverter):
        return "00000000-0000-0000-0000-000000000001"
    return "x"


def _metodos_de(callback: Any) -> tuple[str, ...]:
    acciones = getattr(callback, "actions", None)  # ViewSet de DRF
    if acciones:
        return tuple(sorted(metodo.upper() for metodo in acciones))
    clase = getattr(callback, "cls", None) or getattr(callback, "view_class", None)
    if clase is None:
        return METODOS_ESTANDAR  # Vista de función: no sabemos qué acepta, se prueba todo.
    definidos = (m.upper() for m in clase.http_method_names if hasattr(clase, m))
    return tuple(sorted(m for m in definidos if m not in {"OPTIONS", "HEAD"}))


def _recorrer(
    patrones: list[URLPattern | URLResolver],
    prefijo: str = "",
    espacio: str = "",
    convertidores: Mapping[str, Any] | None = None,
) -> Iterator[tuple[URLPattern, str, str, dict[str, Any]]]:
    for patron in patrones:
        # Una ruta `re_path(r"^admin/…$")` anidada deja `^` y `$` a media cadena: se quitan.
        texto = prefijo + str(patron.pattern).removeprefix("^").removesuffix("$")
        propios = {**(convertidores or {}), **getattr(patron.pattern, "converters", {})}
        if isinstance(patron, URLResolver):
            nuevo = f"{espacio}{patron.namespace}:" if patron.namespace else espacio
            yield from _recorrer(patron.url_patterns, texto, nuevo, propios)
        else:
            yield patron, texto.lstrip("^"), espacio, propios


def rutas_admin(urlconf: str | None = None) -> list[RutaAdmin]:
    """Toda ruta cuyo patrón completo empieza con `api/admin/`, con su nombre y sus métodos."""
    rutas = []
    for patron, texto, espacio, convertidores in _recorrer(get_resolver(urlconf).url_patterns):
        if not texto.startswith(PREFIJO_ADMIN):
            continue
        nombre = f"{espacio}{patron.name}" if patron.name else None
        argumentos = {n: _valor_ficticio(c) for n, c in convertidores.items()}
        rutas.append(RutaAdmin(nombre, texto, _metodos_de(patron.callback), argumentos))
    return rutas


def rutas_sin_clasificar(urlconf: str | None = None) -> list[RutaAdmin]:
    """Rutas de administración que no están en `AISLADAS` ni en `EXENTAS` (o no tienen nombre)."""
    clasificadas = AISLADAS.keys() | EXENTAS.keys()
    return [r for r in rutas_admin(urlconf) if r.nombre not in clasificadas]


def pares_ruta_metodo() -> list[tuple[RutaAdmin, str]]:
    return [
        (ruta, metodo)
        for ruta in rutas_admin()
        for metodo in ruta.metodos
        if (ruta.nombre, metodo) != ("admin-sesion", "POST")  # iniciar sesión es público
    ]


def pares_aislados() -> list[tuple[str, str]]:
    return [(nombre, metodo) for nombre, caso in AISLADAS.items() for metodo in caso.metodos]


def _pedir(cliente: APIClient, token: str, metodo: str, url: str, cuerpo: Mapping[str, Any]) -> Any:
    datos = json.dumps(cuerpo) if metodo in CUERPO else ""
    return cliente.generic(
        metodo, url, datos, content_type="application/json", HTTP_X_CSRFTOKEN=token
    )


def verificar_otra_cuenta(
    nombre: str,
    caso: Caso,
    metodo: str,
    cuenta_a: Cuenta,
    cliente_b: APIClient,
    token_b: str,
    cuenta_b: Cuenta,
) -> None:
    """Con la sesión de B pide lo de A y comprueba lo que exige el `tipo` del caso (RN-1)."""
    if metodo != "GET":
        # Sin esto, una vista que modifique lo de A y responda 404 pasaría la prueba.
        assert caso.estado is not None, f"{nombre}: un Caso con {metodo} necesita `estado`."
    estado = caso.estado or (lambda recurso: None)
    recurso = caso.crear(cuenta_a)
    url = reverse(nombre, kwargs=caso.argumentos(recurso))
    antes = estado(recurso)

    respuesta = _pedir(cliente_b, token_b, metodo, url, caso.cuerpo)
    cuerpo = respuesta.content.decode()

    if caso.tipo == "detalle":
        assert respuesta.status_code == 404, f"{metodo} {url} dio {respuesta.status_code}"
        assert caso.argumentos_inexistentes is not None, "Un caso `detalle` necesita inexistentes."
        inexistente = _pedir(
            cliente_b,
            token_b,
            metodo,
            reverse(nombre, kwargs=dict(caso.argumentos_inexistentes)),
            caso.cuerpo,
        )
        assert (respuesta.status_code, cuerpo) == (
            inexistente.status_code,
            inexistente.content.decode(),
        ), "La respuesta por un recurso ajeno debe ser igual a la de uno inexistente."
    elif caso.tipo == "coleccion":
        if metodo == "POST":
            assert respuesta.status_code == 201, f"POST {url} dio {respuesta.status_code}"
            assert caso.dueno_de_lo_creado is not None, "Un POST de colección necesita dueño."
            assert caso.dueno_de_lo_creado(respuesta.json()) == cuenta_b
        else:
            assert respuesta.status_code == 200, f"{metodo} {url} dio {respuesta.status_code}"
    else:
        assert metodo in caso.esperado, f"Falta `esperado` para {metodo}."
        assert respuesta.status_code == caso.esperado[metodo], (
            f"{metodo} {url} dio {respuesta.status_code}"
        )

    if caso.tipo != "detalle" and metodo != "POST":
        assert caso.marca, "Un caso de colección o singular necesita una `marca` única."
    if caso.marca:
        assert caso.marca not in cuerpo, f"{metodo} {url} filtra datos de otra cuenta."
    assert estado(recurso) == antes, f"{metodo} {url} cambió el recurso de otra cuenta."


# --- La lista está completa ---------------------------------------------------------------------


def test_toda_ruta_admin_esta_clasificada() -> None:  # RNF-2
    sin_nombre = [r.patron for r in rutas_admin() if not r.nombre]
    assert sin_nombre == [], f"Rutas de administración sin nombre (usa `admin-…`): {sin_nombre}"
    assert [r.nombre for r in rutas_sin_clasificar()] == [], (
        "Clasifica estas rutas en `AISLADAS` (con un `Caso`) o en `EXENTAS` (con una razón)."
    )
    nombres = {r.nombre for r in rutas_admin()}
    vencidas = (AISLADAS.keys() | EXENTAS.keys()) - nombres
    assert vencidas == set(), f"Entradas de la lista que ya no existen: {sorted(vencidas)}"
    assert AISLADAS.keys().isdisjoint(EXENTAS), "Una ruta no puede estar en ambas listas."
    for ruta in rutas_admin():
        if ruta.nombre in AISLADAS:
            sin_cubrir = set(ruta.metodos) - set(AISLADAS[ruta.nombre].metodos)
            assert sin_cubrir == set(), f"{ruta.nombre}: su Caso no cubre {sorted(sin_cubrir)}"


@pytest.mark.urls(URLCONF_RUTA_NUEVA)
def test_detecta_una_ruta_sin_clasificar() -> None:  # RNF-2
    sin_clasificar = rutas_sin_clasificar(URLCONF_RUTA_NUEVA)

    nombres = [r.nombre for r in sin_clasificar]
    assert "admin-evento-detalle" in nombres
    assert "admin-con-regex" in nombres  # `re_path` dentro de un `include` no se escapa
    assert None in nombres  # una ruta de administración sin nombre también se reporta
    assert "admin-sesion" not in nombres


def test_rutas_admin_lee_los_metodos_de_la_vista() -> None:
    sesion = next(r for r in rutas_admin() if r.nombre == "admin-sesion")

    assert sesion.metodos == ("DELETE", "GET", "POST")
    assert sesion.url() == "/api/admin/sesion/"


# --- Sin sesión ---------------------------------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("ruta", "metodo"),
    pares_ruta_metodo(),
    ids=lambda v: v if isinstance(v, str) else str(v.nombre),
)
def test_sin_sesion_se_rechaza(ruta: RutaAdmin, metodo: str) -> None:  # RN-1
    cliente = APIClient(enforce_csrf_checks=True)

    respuesta = cliente.generic(metodo, ruta.url(), "", content_type="application/json")

    assert respuesta.status_code == 401, f"{metodo} {ruta.patron} dio {respuesta.status_code}"


# --- Con la sesión de otra cuenta ---------------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize(("nombre", "metodo"), pares_aislados())
def test_otra_cuenta_no_ve_ni_toca_lo_ajeno(
    nombre: str,
    metodo: str,
    cuenta_a: Cuenta,
    cuenta_b: Cuenta,
    cliente_de: ClienteDe,
    token_csrf: TokenCsrf,
) -> None:  # RN-1, RNF-2
    cliente_b = cliente_de(cuenta_b)
    verificar_otra_cuenta(
        nombre, AISLADAS[nombre], metodo, cuenta_a, cliente_b, token_csrf(cliente_b), cuenta_b
    )


# --- La maquinaria de arriba detecta fugas -------------------------------------------------------


def _caso_sesion(marca: str) -> Caso:
    return Caso(
        tipo="singular",
        metodos=("GET",),
        crear=lambda cuenta: cuenta,
        marca=marca,
        esperado={"GET": 200},
    )


@pytest.mark.django_db
def test_la_maquinaria_acepta_un_singular_que_no_filtra(
    cuenta_a: Cuenta, cuenta_b: Cuenta, cliente_de: ClienteDe, token_csrf: TokenCsrf
) -> None:
    cliente_b = cliente_de(cuenta_b)

    # `admin-sesion` solo devuelve la cuenta de quien pide: nunca el nombre de A.
    verificar_otra_cuenta(
        "admin-sesion",
        _caso_sesion("Ana"),
        "GET",
        cuenta_a,
        cliente_b,
        token_csrf(cliente_b),
        cuenta_b,
    )


@pytest.mark.django_db
def test_la_maquinaria_falla_si_la_respuesta_contiene_la_marca(
    cuenta_a: Cuenta, cuenta_b: Cuenta, cliente_de: ClienteDe, token_csrf: TokenCsrf
) -> None:
    cliente_b = cliente_de(cuenta_b)

    # Con la marca de B, la respuesta sí la contiene: es lo que pasaría con una fuga.
    with pytest.raises(AssertionError, match="filtra datos de otra cuenta"):
        verificar_otra_cuenta(
            "admin-sesion",
            _caso_sesion("Beto"),
            "GET",
            cuenta_a,
            cliente_b,
            token_csrf(cliente_b),
            cuenta_b,
        )


@pytest.mark.django_db
@pytest.mark.urls(URLCONF_RUTA_NUEVA)
def test_la_maquinaria_acepta_un_detalle_que_responde_404(
    cuenta_a: Cuenta, cuenta_b: Cuenta, cliente_de: ClienteDe, token_csrf: TokenCsrf
) -> None:
    caso = Caso(
        tipo="detalle",
        metodos=("GET",),
        crear=lambda cuenta: 7,
        argumentos=lambda recurso: {"pk": recurso},
        argumentos_inexistentes={"pk": 999_999},
    )
    cliente_b = cliente_de(cuenta_b)

    verificar_otra_cuenta(
        "admin-evento-detalle", caso, "GET", cuenta_a, cliente_b, token_csrf(cliente_b), cuenta_b
    )


@pytest.mark.django_db
@pytest.mark.urls(URLCONF_RUTA_NUEVA)
def test_la_maquinaria_falla_con_un_detalle_que_devuelve_datos_ajenos(
    cuenta_a: Cuenta, cuenta_b: Cuenta, cliente_de: ClienteDe, token_csrf: TokenCsrf
) -> None:
    caso = Caso(
        tipo="detalle",
        metodos=("GET",),
        crear=lambda cuenta: 7,
        argumentos=lambda recurso: {"pk": recurso},
        argumentos_inexistentes={"pk": 999_999},
    )
    cliente_b = cliente_de(cuenta_b)

    with pytest.raises(AssertionError, match="dio 200"):
        verificar_otra_cuenta(
            "admin-evento-con-fuga",
            caso,
            "GET",
            cuenta_a,
            cliente_b,
            token_csrf(cliente_b),
            cuenta_b,
        )


@pytest.mark.django_db
@pytest.mark.urls(URLCONF_RUTA_NUEVA)
def test_la_maquinaria_exige_estado_si_el_metodo_puede_modificar(
    cuenta_a: Cuenta, cuenta_b: Cuenta, cliente_de: ClienteDe, token_csrf: TokenCsrf
) -> None:
    caso = Caso(tipo="detalle", metodos=("DELETE",), crear=lambda cuenta: 7)
    cliente_b = cliente_de(cuenta_b)

    with pytest.raises(AssertionError, match="necesita `estado`"):
        verificar_otra_cuenta(
            "admin-evento-detalle",
            caso,
            "DELETE",
            cuenta_a,
            cliente_b,
            token_csrf(cliente_b),
            cuenta_b,
        )


@pytest.mark.django_db
def test_la_maquinaria_falla_si_el_recurso_de_a_cambio(
    cuenta_a: Cuenta, cuenta_b: Cuenta, cliente_de: ClienteDe, token_csrf: TokenCsrf
) -> None:
    cambios = iter(range(100))
    caso = Caso(
        tipo="singular",
        metodos=("GET",),
        crear=lambda cuenta: cuenta,
        estado=lambda recurso: next(cambios),  # distinto antes y después: simula un cambio
        marca="Ana",
        esperado={"GET": 200},
    )
    cliente_b = cliente_de(cuenta_b)

    with pytest.raises(AssertionError, match="cambió el recurso de otra cuenta"):
        verificar_otra_cuenta(
            "admin-sesion", caso, "GET", cuenta_a, cliente_b, token_csrf(cliente_b), cuenta_b
        )
