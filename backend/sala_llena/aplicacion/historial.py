"""La única escritura del historial (RN-31, ADR 0009): solo inserta.

Va en la misma transacción que el cambio: no hay cambio sin registro ni registro sin cambio.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sala_llena.datos.eventos import Evento
from sala_llena.datos.historial import RegistroHistorial
from sala_llena.dominio.historial import AccionHistorial, Actor, Entidad


@dataclass(frozen=True)
class Cambio:
    entidad: Entidad
    entidad_id: int
    accion: AccionHistorial
    actor: Actor
    ocurrido_en: datetime
    datos: dict[str, Any]


def registrar_en_historial(evento: Evento, cambios: Iterable[Cambio]) -> None:
    """Una sola consulta, sin importar cuántos cambios haya. La cuenta es la del evento (RN-1)."""
    RegistroHistorial.objects.bulk_create(
        RegistroHistorial(
            cuenta_id=evento.cuenta_id,
            evento=evento,
            entidad=cambio.entidad.value,
            entidad_id=cambio.entidad_id,
            accion=cambio.accion.value,
            actor=cambio.actor.value,
            ocurrido_en=cambio.ocurrido_en,
            datos=cambio.datos,
        )
        for cambio in cambios
    )
