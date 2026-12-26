"""El historial de solo agregar (RN-31, ADR 0009)."""

from typing import ClassVar

from django.db import models
from django.db.models import Q
from django.utils import timezone

from sala_llena.datos.alcance import DeCuentaQuerySet
from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento
from sala_llena.dominio.historial import Actor, Entidad


class RegistroHistorialQuerySet(DeCuentaQuerySet["RegistroHistorial"]):
    ruta_cuenta: ClassVar[str] = "cuenta"


class RegistroHistorial(models.Model):
    """Un cambio: la aplicación solo inserta; no hay caso de uso que lo edite ni lo borre."""

    cuenta = models.ForeignKey(Cuenta, on_delete=models.PROTECT, related_name="historial")
    evento = models.ForeignKey(Evento, on_delete=models.PROTECT, related_name="historial")
    entidad = models.CharField(max_length=10, choices=[(e.value, e.value) for e in Entidad])
    entidad_id = models.PositiveBigIntegerField()
    accion = models.CharField(max_length=30)
    actor = models.CharField(max_length=12, choices=[(a.value, a.value) for a in Actor])
    datos = models.JSONField(blank=True, default=dict)
    ocurrido_en = models.DateTimeField(default=timezone.now)

    objects = RegistroHistorialQuerySet.as_manager()

    class Meta:
        verbose_name = "registro de historial"
        verbose_name_plural = "registros de historial"
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=["evento", "ocurrido_en"], name="historial_evento_hora"),
        ]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=Q(entidad__in=[e.value for e in Entidad]),
                name="historial_entidad_conocida",
            ),
            models.CheckConstraint(
                condition=Q(actor__in=[a.value for a in Actor]), name="historial_actor_conocido"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.entidad} {self.entidad_id}: {self.accion}"
