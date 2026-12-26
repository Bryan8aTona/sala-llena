"""Apartados, ventas manuales y sus asignaciones de lugares (ADR 0004, ADR 0006)."""

from datetime import datetime
from typing import ClassVar, Self

from django.db import models
from django.db.models import Q
from django.utils import timezone

from sala_llena.datos.alcance import DeCuentaQuerySet
from sala_llena.datos.eventos import Evento
from sala_llena.datos.lugares import Lugar
from sala_llena.dominio.apartados import (
    SIN_PAGAR,
    TIPOS_DE_VENTA,
    CanceladoPor,
    EstadoApartado,
    Tipo,
)

# Nombres que la aplicación reconoce cuando la base rechaza una escritura.
REFERENCIA_UNICA = "apartado_referencia_unica"
LUGAR_ACTIVO_UNICO = "asignacion_lugar_activo_unico"

_EN_LINEA = Q(tipo=Tipo.TRANSFERENCIA.value)
_SIN_PAGAR = Q(estado__in=[estado.value for estado in SIN_PAGAR])
_CANCELADO = Q(estado=EstadoApartado.CANCELADO.value)


class ApartadoQuerySet(DeCuentaQuerySet["Apartado"]):
    ruta_cuenta: ClassVar[str] = "evento__cuenta"

    def ventas(self) -> Self:
        """Las ventas manuales: efectivo y cortesía (RN-26)."""
        return self.filter(tipo__in=[tipo.value for tipo in TIPOS_DE_VENTA])

    def vigentes(self) -> Self:
        """Las pagadas: una venta anulada ya no es vigente."""
        return self.filter(estado=EstadoApartado.PAGADO.value)

    def por_vencer(self, ahora: datetime) -> Self:
        """Sin pagar y con la hora de vencer cumplida, aún sin materializar (ADR 0003)."""
        return self.filter(_SIN_PAGAR, vence_en__lte=ahora)


class Apartado(models.Model):
    """Un apartado en línea o una venta manual (ADR 0006). No se borra (RN-31)."""

    evento = models.ForeignKey(Evento, on_delete=models.PROTECT, related_name="apartados")
    tipo = models.CharField(max_length=13, choices=[(t.value, t.value) for t in Tipo])
    referencia = models.CharField(max_length=6)  # RN-19
    # Solo el apartado en línea (RN-19, RNF-6).
    token_privado = models.CharField(  # noqa: DJ001 - nulo = no tiene enlace privado
        max_length=64, null=True, blank=True
    )
    nombre = models.CharField(max_length=120)
    # El triple que `nombre`: ver `dominio.texto.normalizar_texto` (RN-29).
    nombre_normalizado = models.CharField(max_length=360)
    telefono = models.CharField(  # noqa: DJ001 - nulo = sin teléfono (RN-16)
        max_length=10, null=True, blank=True
    )
    nota = models.CharField(max_length=500, blank=True, default="")
    estado = models.CharField(max_length=9, choices=[(e.value, e.value) for e in EstadoApartado])
    creado_en = models.DateTimeField(default=timezone.now)
    vence_en = models.DateTimeField(null=True, blank=True)
    avisado_en = models.DateTimeField(null=True, blank=True)
    pagado_en = models.DateTimeField(null=True, blank=True)
    cancelado_por = models.CharField(  # noqa: DJ001 - nulo = no está cancelado
        max_length=12, null=True, blank=True, choices=[(c.value, c.value) for c in CanceladoPor]
    )
    # Copia de `DatosCobro` al apartar en línea; vacía en ventas manuales (RN-3).
    datos_cobro = models.JSONField(blank=True, default=dict)
    # La manda quien registra una venta: repetir el envío no crea otra (RN-26).
    clave_intento = models.UUIDField(null=True, blank=True)

    objects = ApartadoQuerySet.as_manager()

    class Meta:
        verbose_name = "apartado"
        verbose_name_plural = "apartados"
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=["evento", "telefono"], name="apartado_evento_telefono"),
        ]
        # Los `isnull` van explícitos porque un CHECK que da NULL se da por cumplido.
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=["referencia"], name=REFERENCIA_UNICA),
            models.UniqueConstraint(fields=["token_privado"], name="apartado_token_unico"),
            models.UniqueConstraint(
                fields=["evento", "clave_intento"], name="apartado_clave_unica_por_evento"
            ),
            models.CheckConstraint(
                condition=Q(tipo__in=[t.value for t in Tipo]), name="apartado_tipo_conocido"
            ),
            models.CheckConstraint(
                condition=Q(estado__in=[e.value for e in EstadoApartado]),
                name="apartado_estado_conocido",
            ),
            models.CheckConstraint(
                condition=Q(cancelado_por__isnull=True)
                | Q(cancelado_por__in=[c.value for c in CanceladoPor]),
                name="apartado_cancelado_por_conocido",
            ),
            models.CheckConstraint(condition=~Q(nombre=""), name="apartado_nombre_no_vacio"),
            models.CheckConstraint(
                condition=Q(telefono__isnull=True) | Q(telefono__regex=r"^[0-9]{10}$"),
                name="apartado_telefono_valido",
            ),
            models.CheckConstraint(
                condition=(_EN_LINEA & Q(token_privado__isnull=False))
                | (~_EN_LINEA & Q(token_privado__isnull=True)),
                name="apartado_token_solo_en_transferencia",
            ),
            models.CheckConstraint(
                condition=~_EN_LINEA | Q(telefono__isnull=False),
                name="apartado_telefono_obligatorio_en_transferencia",
            ),
            models.CheckConstraint(
                condition=~_SIN_PAGAR | Q(vence_en__isnull=False),
                name="apartado_vence_en_si_sin_pagar",
            ),
            models.CheckConstraint(
                condition=_EN_LINEA
                | Q(estado__in=[EstadoApartado.PAGADO.value, EstadoApartado.CANCELADO.value]),
                name="apartado_venta_pagada_o_cancelada",
            ),
            models.CheckConstraint(
                condition=(_CANCELADO & Q(cancelado_por__isnull=False))
                | (~_CANCELADO & Q(cancelado_por__isnull=True)),
                name="apartado_cancelado_por_solo_en_cancelado",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.referencia} · {self.nombre}"


class AsignacionQuerySet(DeCuentaQuerySet["Asignacion"]):
    ruta_cuenta: ClassVar[str] = "apartado__evento__cuenta"

    def ocupando(self, ahora: datetime) -> Self:
        """El estado efectivo (RN-20, ADR 0003): ocupa toda asignación activa cuyo apartado no
        haya vencido, aunque nadie lo haya materializado. Es el único lugar donde se decide."""
        return self.filter(activa=True).exclude(
            apartado__estado__in=[estado.value for estado in SIN_PAGAR],
            apartado__vence_en__lte=ahora,
        )


class Asignacion(models.Model):
    """Un lugar dentro de un apartado. No se borra: se desactiva (RN-31)."""

    apartado = models.ForeignKey(Apartado, on_delete=models.PROTECT, related_name="asignaciones")
    lugar = models.ForeignKey(Lugar, on_delete=models.PROTECT, related_name="asignaciones")
    # Copia del precio vigente al crear; $0 en cortesía (RN-12, RN-26).
    precio = models.DecimalField(max_digits=10, decimal_places=2)
    activa = models.BooleanField(default=True)
    llegada_en = models.DateTimeField(null=True, blank=True)  # RN-28

    objects = AsignacionQuerySet.as_manager()

    class Meta:
        verbose_name = "asignación"
        verbose_name_plural = "asignaciones"
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=Q(precio__gte=0), name="asignacion_precio_no_negativo"
            ),
            # La última defensa contra un lugar asignado dos veces (RN-14, ADR 0004).
            models.UniqueConstraint(
                fields=["lugar"], condition=Q(activa=True), name=LUGAR_ACTIVO_UNICO
            ),
        ]

    def __str__(self) -> str:
        return f"{self.apartado_id} · {self.lugar_id}"
