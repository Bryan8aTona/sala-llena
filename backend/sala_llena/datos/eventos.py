from datetime import datetime
from typing import ClassVar, Self

from django.db import models
from django.db.models import Case, DateTimeField, F, IntegerField, Q, When
from django.utils import timezone

from sala_llena.datos.alcance import DeCuentaQuerySet
from sala_llena.datos.cuentas import Cuenta
from sala_llena.dominio.eventos import (
    HORAS_MAX,
    MAX_POR_APARTADO_DEFECTO,
    MAX_POR_APARTADO_TOPE,
    PRORROGA_DEFECTO,
    VIGENCIA_DEFECTO,
    Estado,
)
from sala_llena.dominio.lugares import DIMENSION_MAX, Modalidad

# Grupos del listado: lo próximo arriba, lo pendiente de fecha en medio, lo viejo al final.
_PROXIMOS, _SIN_INICIO, _PASADOS = 0, 1, 2


class EventoQuerySet(DeCuentaQuerySet["Evento"]):
    ruta_cuenta: ClassVar[str] = "cuenta"

    def ordenado_para_listado(self, ahora: datetime) -> Self:
        """Tres grupos: próximos (`inicio >= ahora`, el más cercano primero), sin inicio y
        pasados (el más reciente primero). Empate: creación más reciente, luego `id`
        descendente. Todo en una sola consulta."""
        inicio = F("inicio")
        return self.annotate(
            grupo=Case(
                When(inicio__gte=ahora, then=_PROXIMOS),
                When(inicio__isnull=True, then=_SIN_INICIO),
                default=_PASADOS,
                output_field=IntegerField(),
            ),
            # Solo tienen valor dentro de su grupo; en los demás no desempatan.
            inicio_proximo=Case(When(inicio__gte=ahora, then=inicio), output_field=DateTimeField()),
            inicio_pasado=Case(When(inicio__lt=ahora, then=inicio), output_field=DateTimeField()),
        ).order_by("grupo", "inicio_proximo", F("inicio_pasado").desc(), "-creado_en", "-id")


class Evento(models.Model):
    """Un evento con cupo limitado (RN-4)."""

    cuenta = models.ForeignKey(Cuenta, on_delete=models.PROTECT, related_name="eventos")
    nombre = models.CharField(max_length=120)
    descripcion = models.CharField(max_length=1000, blank=True, default="")
    slug_publico = models.CharField(max_length=47, unique=True)
    estado = models.CharField(
        max_length=10,
        choices=[(estado.value, estado.value) for estado in Estado],
        default=Estado.BORRADOR.value,
    )
    # Nula hasta configurar los lugares (RN-8). `filas` y `columnas` son solo de la numerada.
    modalidad = models.CharField(  # noqa: DJ001 - nulo = sin configurar, no hay texto vacío
        max_length=8,
        null=True,
        blank=True,
        choices=[(modalidad.value, modalidad.value) for modalidad in Modalidad],
    )
    filas = models.PositiveSmallIntegerField(null=True, blank=True)
    columnas = models.PositiveSmallIntegerField(null=True, blank=True)
    inicio = models.DateTimeField(null=True, blank=True)
    # Nulo = al inicio (RN-5).
    cierre_apartados = models.DateTimeField(null=True, blank=True)
    precio_base = models.DecimalField(max_digits=10, decimal_places=2)
    max_por_apartado = models.PositiveIntegerField(default=MAX_POR_APARTADO_DEFECTO)
    vigencia_horas = models.PositiveIntegerField(default=VIGENCIA_DEFECTO)
    prorroga_horas = models.PositiveIntegerField(default=PRORROGA_DEFECTO)
    pregunta_nota = models.CharField(max_length=200, blank=True, default="")
    creado_en = models.DateTimeField(default=timezone.now)

    objects = EventoQuerySet.as_manager()

    class Meta:
        verbose_name = "evento"
        verbose_name_plural = "eventos"
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=Q(precio_base__gte=0), name="evento_precio_base_no_negativo"
            ),
            models.CheckConstraint(
                condition=Q(max_por_apartado__gte=1, max_por_apartado__lte=MAX_POR_APARTADO_TOPE),
                name="evento_max_por_apartado_en_rango",
            ),
            models.CheckConstraint(
                condition=Q(vigencia_horas__gte=1, vigencia_horas__lte=HORAS_MAX),
                name="evento_vigencia_en_rango",
            ),
            models.CheckConstraint(
                condition=Q(prorroga_horas__gte=1, prorroga_horas__lte=HORAS_MAX),
                name="evento_prorroga_en_rango",
            ),
            models.CheckConstraint(
                condition=Q(cierre_apartados__isnull=True)
                | Q(inicio__isnull=False, cierre_apartados__lte=F("inicio")),
                name="evento_cierre_no_posterior_al_inicio",
            ),
            models.CheckConstraint(
                condition=Q(estado__in=[estado.value for estado in Estado]),
                name="evento_estado_conocido",
            ),
            models.CheckConstraint(
                condition=Q(modalidad__isnull=True)
                | Q(modalidad__in=[modalidad.value for modalidad in Modalidad]),
                name="evento_modalidad_conocida",
            ),
            # RN-9: la numerada tiene cuadrícula en rango; las demás, ninguna. Los `isnull` van
            # explícitos porque un CHECK que da NULL se da por cumplido.
            models.CheckConstraint(
                condition=Q(
                    modalidad__isnull=False,
                    modalidad=Modalidad.NUMERADA.value,
                    filas__isnull=False,
                    filas__gte=1,
                    filas__lte=DIMENSION_MAX,
                    columnas__isnull=False,
                    columnas__gte=1,
                    columnas__lte=DIMENSION_MAX,
                )
                | (
                    (Q(modalidad__isnull=True) | Q(modalidad=Modalidad.GENERAL.value))
                    & Q(filas__isnull=True, columnas__isnull=True)
                ),
                name="evento_cuadricula_solo_en_numerada",
            ),
        ]

    def __str__(self) -> str:
        return self.nombre
