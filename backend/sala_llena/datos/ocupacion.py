"""Puerto de ocupación: qué lugares están ocupados y si el evento tiene apartados o ventas.

Todavía no existen apartados: **#19 conecta esta función con `Asignacion`** (estado efectivo,
RN-20). Mientras tanto responde «nada ocupado y sin apartados».
"""

from datetime import datetime

from sala_llena.datos.eventos import Evento
from sala_llena.dominio.lugares import Ocupacion


def ocupacion_de(evento: Evento, ahora: datetime) -> Ocupacion:
    """Debe usar un número fijo de consultas (RNF-7). Quien cambia algo según la respuesta llama
    con el evento bloqueado (ADR 0004)."""
    return Ocupacion(ocupados=frozenset(), tiene_apartados=False)
