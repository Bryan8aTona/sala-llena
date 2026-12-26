"""Los gastos de cada evento (RN-7)."""

from typing import ClassVar, Self

from django.db import models
from django.db.models import Q

from sala_llena.datos.alcance import DeCuentaQuerySet
from sala_llena.datos.eventos import Evento
from sala_llena.dominio.gastos import CONCEPTO_MAX


class GastoQuerySet(DeCuentaQuerySet["Gasto"]):
    ruta_cuenta: ClassVar[str] = "evento__cuenta"

    def vigentes(self) -> Self:
        """Los que suman: un gasto anulado ya no es vigente (RN-7)."""
        return self.filter(anulado=False)


class Gasto(models.Model):
    """Un gasto de un evento. No se borra: se anula (RN-31)."""

    evento = models.ForeignKey(Evento, on_delete=models.PROTECT, related_name="gastos")
    concepto = models.CharField(max_length=CONCEPTO_MAX)
    monto = models.DecimalField(max_digits=10, decimal_places=2)
    anulado = models.BooleanField(default=False)
    # La manda quien lo agrega: repetir el envío no crea otro. Nula en los copiados (RN-6).
    clave_intento = models.UUIDField(null=True, blank=True)

    objects = GastoQuerySet.as_manager()

    class Meta:
        verbose_name = "gasto"
        verbose_name_plural = "gastos"
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["evento", "clave_intento"], name="gasto_clave_unica_por_evento"
            ),
            models.CheckConstraint(condition=~Q(concepto=""), name="gasto_concepto_no_vacio"),
            models.CheckConstraint(condition=Q(monto__gt=0), name="gasto_monto_positivo"),
        ]

    def __str__(self) -> str:
        return f"{self.concepto} · {self.monto}"
