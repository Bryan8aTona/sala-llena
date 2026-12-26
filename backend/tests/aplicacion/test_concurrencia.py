"""RN-14 y RNF-3: peticiones simultáneas contra la base real, cada una con su conexión
(ADR 0004)."""

import threading
import time
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest
from django.db import connection

from sala_llena.aplicacion import duplicar as casos_de_duplicar
from sala_llena.aplicacion.duplicar import duplicar_evento
from sala_llena.aplicacion.eventos import crear_evento
from sala_llena.aplicacion.gastos import agregar_gasto
from sala_llena.aplicacion.lugares import (
    PedidoGeneral,
    PedidoNumerada,
    configurar_lugares,
    copiar_lugares,
)
from sala_llena.aplicacion.ventas import PedidoVenta, Venta, registrar_venta
from sala_llena.datos.apartados import Apartado, Asignacion
from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento
from sala_llena.datos.gastos import Gasto
from sala_llena.datos.historial import RegistroHistorial
from sala_llena.datos.lugares import Lugar
from sala_llena.dominio.apartados import Tipo
from sala_llena.dominio.lugares import LugaresInvalidos, LugarPedido
from sala_llena.dominio.ventas import VentaEnConflicto, VentaInvalida

pytestmark = pytest.mark.django_db(transaction=True)

AHORA = datetime(2027, 3, 1, 12, 0, tzinfo=UTC)
HILOS = 10


@pytest.fixture
def cuenta() -> Cuenta:
    return Cuenta.objects.create_user(username="ana", password="secreta-123", nombre="Ana")


def a_la_vez(tarea: Callable[[int], Any]) -> list[Any]:
    """Corre `tarea(i)` en `HILOS` hilos que arrancan juntos. Devuelve lo que devolvió o la
    excepción que lanzó cada uno."""
    barrera = threading.Barrier(HILOS)

    def correr(indice: int) -> Any:
        try:
            barrera.wait(timeout=10)
            return tarea(indice)
        except Exception as error:
            return error
        finally:
            connection.close()  # la conexión es del hilo: si no, la base de pruebas no se borra

    with ThreadPoolExecutor(HILOS) as ejecutor:
        return list(ejecutor.map(correr, range(HILOS)))


def numerada(cuenta: Cuenta) -> tuple[Evento, int, int]:
    evento = crear_evento(cuenta, nombre="Función", precio_base=Decimal("150.00"))
    lugares = [LugarPedido(None, 0, 0, "A1", None), LugarPedido(None, 0, 1, "A2", None)]
    configurar_lugares(cuenta, evento.pk, PedidoNumerada(1, 2, lugares), AHORA)
    a1, a2 = (Lugar.objects.get(evento=evento, etiqueta=e).pk for e in ("A1", "A2"))
    return evento, a1, a2


def general(cuenta: Cuenta, cupo: int) -> Evento:
    evento = crear_evento(cuenta, nombre="Función", precio_base=Decimal("150.00"))
    configurar_lugares(cuenta, evento.pk, PedidoGeneral(cupo), AHORA)
    return evento


def vender(
    cuenta: Cuenta,
    evento: Evento,
    *,
    lugares: list[int] | None = None,
    cantidad: int | None = None,
    clave: uuid.UUID | None = None,
) -> tuple[Venta, bool]:
    pedido = PedidoVenta(
        clave or uuid.uuid4(), Tipo.EFECTIVO, "Luz", lugares=lugares, cantidad=cantidad
    )
    return registrar_venta(cuenta, evento.pk, pedido, AHORA)


def test_un_mismo_lugar_se_vende_una_sola_vez(cuenta: Cuenta) -> None:  # RN-14, RNF-3
    evento, a1, _ = numerada(cuenta)

    resultados = a_la_vez(lambda _: vender(cuenta, evento, lugares=[a1]))

    conflictos = [r for r in resultados if isinstance(r, VentaEnConflicto)]
    assert len(conflictos) == HILOS - 1, resultados
    assert {(c.mensaje, tuple(c.lugares)) for c in conflictos} == {("Ya está ocupado: A1.", (a1,))}
    assert Apartado.objects.count() == 1
    assert Asignacion.objects.filter(lugar_id=a1, activa=True).count() == 1


def test_con_cupo_de_cinco_se_venden_exactamente_cinco(cuenta: Cuenta) -> None:  # RN-14
    evento = general(cuenta, cupo=5)

    resultados = a_la_vez(lambda _: vender(cuenta, evento, cantidad=1))

    assert sum(isinstance(r, VentaEnConflicto) for r in resultados) == HILOS - 5, resultados
    assert Apartado.objects.count() == 5
    assert Asignacion.objects.filter(activa=True).values("lugar").distinct().count() == 5


def test_la_misma_clave_crea_una_sola_venta(cuenta: Cuenta) -> None:  # RN-26
    evento = general(cuenta, cupo=20)
    clave = uuid.uuid4()

    resultados = a_la_vez(lambda _: vender(cuenta, evento, cantidad=1, clave=clave))

    assert all(isinstance(r, tuple) for r in resultados), resultados
    assert len({venta.id for venta, _ in resultados}) == 1
    assert sum(creada for _, creada in resultados) == 1
    assert Apartado.objects.count() == 1


def test_la_misma_clave_crea_un_solo_gasto(cuenta: Cuenta) -> None:  # RN-7, RN-31
    evento = general(cuenta, cupo=1)
    clave = uuid.uuid4()

    resultados = a_la_vez(
        lambda _: agregar_gasto(cuenta, evento.pk, clave, "Renta", Decimal("5000"), AHORA)
    )

    assert all(isinstance(r, tuple) for r in resultados), resultados
    assert len({gasto.pk for gasto, _ in resultados}) == 1
    assert sum(creado for _, creado in resultados) == 1
    assert Gasto.objects.count() == 1
    assert RegistroHistorial.objects.filter(entidad="gasto").count() == 1


@pytest.mark.parametrize("vuelta", range(3))
def test_vender_un_lugar_mientras_se_quita(cuenta: Cuenta, vuelta: int) -> None:  # RN-11, RN-14
    evento, a1, a2 = numerada(cuenta)
    sin_a2 = PedidoNumerada(1, 2, [LugarPedido(a1, 0, 0, "A1", None)])

    def tarea(indice: int) -> Any:
        if indice == vuelta:
            return configurar_lugares(cuenta, evento.pk, sin_a2, AHORA)
        return vender(cuenta, evento, lugares=[a2])

    resultados = a_la_vez(tarea)

    quitar = resultados.pop(vuelta)
    esperados = (tuple, VentaEnConflicto, VentaInvalida)
    assert all(isinstance(r, esperados) for r in resultados), resultados
    # O se quitó y nadie lo vendió, o se vendió una vez y ya no se pudo quitar.
    assert not Asignacion.objects.filter(activa=True, lugar__activo=False).exists()
    vendidos = sum(isinstance(r, tuple) for r in resultados)
    if isinstance(quitar, LugaresInvalidos):
        assert vendidos == 1
    else:
        assert not isinstance(quitar, Exception), quitar
        assert vendidos == 0


def test_duplicar_mientras_cambia_la_cuadricula_no_la_mezcla(  # RN-6
    cuenta: Cuenta, monkeypatch: pytest.MonkeyPatch
) -> None:
    evento, _, _ = numerada(cuenta)
    otra = PedidoNumerada(2, 3, [LugarPedido(None, 1, c, f"B{c + 1}", None) for c in range(3)])
    copiando = threading.Event()

    def copiar_despacio(*args: Any) -> None:
        copiando.set()
        time.sleep(0.5)  # sin el bloqueo del evento, el cambio entraría aquí
        copiar_lugares(*args)

    monkeypatch.setattr(casos_de_duplicar, "copiar_lugares", copiar_despacio)

    def en_su_conexion(tarea: Callable[[], Any]) -> Any:
        try:
            return tarea()
        finally:
            connection.close()

    def cambiar() -> None:
        assert copiando.wait(timeout=10)
        configurar_lugares(cuenta, evento.pk, otra, AHORA)

    with ThreadPoolExecutor(2) as ejecutor:
        duplicado = ejecutor.submit(en_su_conexion, lambda: duplicar_evento(cuenta, evento.pk))
        cambio = ejecutor.submit(en_su_conexion, cambiar)
        nuevo = duplicado.result(timeout=20)
        cambio.result(timeout=20)

    etiquetas = Lugar.objects.filter(evento=nuevo).activos().order_by("id")
    assert (nuevo.filas, nuevo.columnas) == (1, 2)
    assert list(etiquetas.values_list("etiqueta", flat=True)) == ["A1", "A2"]
