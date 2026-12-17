"""Casos de uso de eventos: crear, editar, ver y listar (RN-1, RN-4, RN-5, RN-12, RN-15, RN-20,
RN-21). Toda consulta pasa por `de_cuenta` (ADR 0008)."""

from collections.abc import Mapping
from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from typing import Any

from django.db import IntegrityError, transaction

from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento
from sala_llena.dominio.codigos import generar_codigo
from sala_llena.dominio.eventos import (
    MAX_POR_APARTADO_DEFECTO,
    PRORROGA_DEFECTO,
    VIGENCIA_DEFECTO,
    ConfiguracionEvento,
    validar,
)
from sala_llena.dominio.slug import generar_slug

INTENTOS_DE_SLUG = 5

# Lo único que `editar_evento` puede cambiar: nunca el slug, el estado, la cuenta ni la creación.
CAMPOS_EDITABLES = (
    "nombre",
    "descripcion",
    "inicio",
    "cierre_apartados",
    "precio_base",
    "max_por_apartado",
    "vigencia_horas",
    "prorroga_horas",
    "pregunta_nota",
)
_CAMPOS_DE_CONFIGURACION = (
    "inicio",
    "cierre_apartados",
    "precio_base",
    "max_por_apartado",
    "vigencia_horas",
    "prorroga_horas",
)


class EventoNoEncontrado(Exception):
    """No hay un evento con ese id en la cuenta (o es de otra: RN-1 no lo distingue)."""


def crear_evento(
    cuenta: Cuenta,
    *,
    nombre: str,
    precio_base: Decimal,
    descripcion: str = "",
    inicio: datetime | None = None,
    cierre_apartados: datetime | None = None,
    max_por_apartado: int = MAX_POR_APARTADO_DEFECTO,
    vigencia_horas: int = VIGENCIA_DEFECTO,
    prorroga_horas: int = PRORROGA_DEFECTO,
    pregunta_nota: str = "",
) -> Evento:
    """Crea un evento en `borrador` (RN-4) con su slug público.

    Valida la configuración antes de escribir. Si el slug choca con otro, genera otro código;
    tras `INTENTOS_DE_SLUG` choques lanza el `IntegrityError`.
    """
    validar(
        ConfiguracionEvento(
            inicio=inicio,
            cierre_apartados=cierre_apartados,
            precio_base=precio_base,
            max_por_apartado=max_por_apartado,
            vigencia_horas=vigencia_horas,
            prorroga_horas=prorroga_horas,
        )
    )
    for intento in range(1, INTENTOS_DE_SLUG + 1):
        try:
            # Un `atomic` anidado: el choque no deja rota la transacción de quien llama.
            with transaction.atomic():
                return Evento.objects.create(
                    cuenta=cuenta,
                    nombre=nombre,
                    descripcion=descripcion,
                    slug_publico=generar_slug(nombre, generar_codigo()),
                    inicio=inicio,
                    cierre_apartados=cierre_apartados,
                    precio_base=precio_base,
                    max_por_apartado=max_por_apartado,
                    vigencia_horas=vigencia_horas,
                    prorroga_horas=prorroga_horas,
                    pregunta_nota=pregunta_nota,
                )
        except IntegrityError:
            if intento == INTENTOS_DE_SLUG:
                raise
    raise AssertionError("inalcanzable")  # pragma: no cover


def editar_evento(cuenta: Cuenta, evento_id: int, cambios: Mapping[str, Any]) -> Evento:
    """Aplica `cambios` (solo `CAMPOS_EDITABLES`; lo demás se ignora) y valida la configuración
    resultante completa contra lo guardado. Con el evento bloqueado (ADR 0004), dos ediciones
    simultáneas se ordenan y cada una valida contra lo que dejó la anterior."""
    with transaction.atomic():
        try:
            evento = Evento.objects.de_cuenta(cuenta).select_for_update().get(pk=evento_id)
        except Evento.DoesNotExist as error:
            raise EventoNoEncontrado from error
        propios = {campo: cambios[campo] for campo in CAMPOS_EDITABLES if campo in cambios}
        actual = ConfiguracionEvento(
            **{campo: getattr(evento, campo) for campo in _CAMPOS_DE_CONFIGURACION}
        )
        de_configuracion = {c: v for c, v in propios.items() if c in _CAMPOS_DE_CONFIGURACION}
        validar(replace(actual, **de_configuracion))
        for campo, valor in propios.items():
            setattr(evento, campo, valor)
        evento.save(update_fields=list(propios))
        return evento


def obtener_evento(cuenta: Cuenta, evento_id: int) -> Evento:
    try:
        return Evento.objects.de_cuenta(cuenta).get(pk=evento_id)
    except Evento.DoesNotExist as error:
        raise EventoNoEncontrado from error


def listar_eventos(cuenta: Cuenta, ahora: datetime) -> list[Evento]:
    """Los eventos de la cuenta: próximos, sin inicio y pasados (ver `ordenado_para_listado`)."""
    return list(Evento.objects.de_cuenta(cuenta).ordenado_para_listado(ahora))
