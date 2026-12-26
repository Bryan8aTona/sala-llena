"""Vencimiento perezoso (ADR 0003): toda escritura sobre un evento materializa antes lo vencido."""

from datetime import datetime

from sala_llena.aplicacion.historial import Cambio, registrar_en_historial
from sala_llena.datos.apartados import Apartado, Asignacion
from sala_llena.datos.eventos import Evento
from sala_llena.dominio.apartados import EstadoApartado
from sala_llena.dominio.historial import AccionHistorial, Actor, Entidad


def vencer_pendientes(evento: Evento, ahora: datetime) -> None:
    """Pasa a `vencido` los apartados sin pagar cuya hora de vencer ya llegó, libera sus lugares
    y lo anota en el historial con esa hora (RN-20, RN-31). Consultas fijas (RNF-7).

    Quien llama ya bloqueó el evento (ADR 0004) y lo obtuvo con su cuenta (RN-1). Si su operación
    falla, esto también se deshace: las lecturas usan el estado efectivo."""
    vencidos = list(
        Apartado.objects.filter(evento=evento)
        .por_vencer(ahora)
        .order_by("vence_en", "id")
        .values_list("id", "estado", "vence_en")
    )
    if not vencidos:
        return
    ids = [apartado_id for apartado_id, _, _ in vencidos]
    Apartado.objects.filter(pk__in=ids).update(estado=EstadoApartado.VENCIDO.value)
    Asignacion.objects.filter(apartado_id__in=ids, activa=True).update(activa=False)
    registrar_en_historial(
        evento,
        (
            Cambio(
                Entidad.APARTADO,
                apartado_id,
                AccionHistorial.VENCIDO,
                Actor.SISTEMA,
                vence_en,
                {"estado_anterior": estado},
            )
            for apartado_id, estado, vence_en in vencidos
        ),
    )
