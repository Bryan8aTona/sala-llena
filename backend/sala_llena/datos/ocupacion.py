"""Qué lugares están ocupados y si el evento tiene apartados o ventas (RN-8, RN-11, RN-20)."""

from datetime import datetime

from sala_llena.datos.apartados import Apartado, Asignacion
from sala_llena.datos.eventos import Evento
from sala_llena.dominio.lugares import Ocupacion


def ocupacion_de(evento: Evento, ahora: datetime) -> Ocupacion:
    """Dos consultas, sin importar cuántos lugares o apartados haya (RNF-7). `evento` ya viene
    filtrado por cuenta (RN-1). Quien cambia algo según la respuesta llama con el evento
    bloqueado (ADR 0004)."""
    ocupados = (
        Asignacion.objects.filter(apartado__evento=evento)
        .ocupando(ahora)
        .values_list("lugar_id", flat=True)
    )
    return Ocupacion(
        ocupados=frozenset(ocupados),
        # En cualquier estado, también vencidos y cancelados (RN-8).
        tiene_apartados=Apartado.objects.filter(evento=evento).exists(),
    )
