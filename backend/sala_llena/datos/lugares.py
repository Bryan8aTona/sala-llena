from typing import ClassVar, Self

from django.db import models
from django.db.models import Q

from sala_llena.datos.alcance import DeCuentaQuerySet
from sala_llena.datos.eventos import Evento


class LugarQuerySet(DeCuentaQuerySet["Lugar"]):
    ruta_cuenta: ClassVar[str] = "evento__cuenta"

    def activos(self) -> Self:
        return self.filter(activo=True)


class Lugar(models.Model):
    """Un lugar de un evento, en ambas modalidades (ADR 0005). Quitarlo es `activo = False`:
    las filas no se borran (RN-11)."""

    evento = models.ForeignKey(Evento, on_delete=models.PROTECT, related_name="lugares")
    etiqueta = models.CharField(max_length=20)
    # Más ancha que `etiqueta`: `casefold` puede alargar («ß» → «ss», «ﬃ» → «ffi»).
    etiqueta_normalizada = models.CharField(max_length=60)
    # Nulos en entrada general.
    fila = models.PositiveSmallIntegerField(null=True, blank=True)
    columna = models.PositiveSmallIntegerField(null=True, blank=True)
    # Nulo = el precio base del evento (RN-12).
    precio = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    activo = models.BooleanField(default=True)

    objects = LugarQuerySet.as_manager()

    class Meta:
        verbose_name = "lugar"
        verbose_name_plural = "lugares"
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=["evento", "activo"], name="lugar_evento_activo"),
        ]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=Q(precio__isnull=True) | Q(precio__gte=0),
                name="lugar_precio_no_negativo",
            ),
            models.CheckConstraint(
                condition=Q(fila__isnull=True, columna__isnull=True)
                | Q(fila__isnull=False, columna__isnull=False),
                name="lugar_fila_y_columna_juntas",
            ),
            models.CheckConstraint(
                condition=~Q(etiqueta_normalizada=""), name="lugar_etiqueta_no_vacia"
            ),
            models.UniqueConstraint(
                fields=["evento", "etiqueta_normalizada"],
                condition=Q(activo=True),
                name="lugar_etiqueta_unica_entre_activos",
            ),
            models.UniqueConstraint(
                fields=["evento", "fila", "columna"],
                condition=Q(activo=True, fila__isnull=False),
                name="lugar_celda_unica_entre_activos",
            ),
        ]

    def __str__(self) -> str:
        return self.etiqueta
