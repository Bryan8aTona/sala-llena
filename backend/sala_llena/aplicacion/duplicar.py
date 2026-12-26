"""Caso de uso de duplicar un evento (RN-1, RN-6, RN-7)."""

from datetime import datetime

from django.db import transaction
from django.utils import timezone

from sala_llena.aplicacion.eventos import crear_evento, evento_bloqueado
from sala_llena.aplicacion.gastos import copiar_gastos
from sala_llena.aplicacion.lugares import copiar_lugares
from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento


def duplicar_evento(cuenta: Cuenta, evento_id: int, ahora: datetime | None = None) -> Evento:
    """Crea un borrador con la configuración, los lugares activos y los gastos vigentes del evento,
    sin fechas y con su propio slug. No copia apartados, ventas, llegadas ni historial (RN-6). Cada
    llamada crea otro.

    El original queda bloqueado mientras se copia (ADR 0004): no sale a medias si alguien cambia
    sus lugares o gastos. No vence apartados: copiar no depende de la ocupación.

    Lanza `EventoNoEncontrado`."""
    with transaction.atomic():
        original = evento_bloqueado(cuenta, evento_id)
        ahora = ahora or timezone.now()  # tras esperar el turno del evento
        nuevo = crear_evento(
            cuenta,
            nombre=original.nombre,
            descripcion=original.descripcion,
            precio_base=original.precio_base,
            max_por_apartado=original.max_por_apartado,
            vigencia_horas=original.vigencia_horas,
            prorroga_horas=original.prorroga_horas,
            pregunta_nota=original.pregunta_nota,
        )
        nuevo.modalidad = original.modalidad
        nuevo.filas, nuevo.columnas = original.filas, original.columnas
        nuevo.save(update_fields=["modalidad", "filas", "columnas"])
        copiar_lugares(cuenta, original, nuevo)
        copiar_gastos(cuenta, original, nuevo, ahora)
        return nuevo
