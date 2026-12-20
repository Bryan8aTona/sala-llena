from typing import ClassVar

from django.db import models
from django.db.models import Q

from sala_llena.datos.alcance import DeCuentaQuerySet
from sala_llena.datos.cuentas import Cuenta
from sala_llena.dominio.cobro import BANCO_MAX, INSTRUCCIONES_MAX, TITULAR_MAX


class DatosCobroQuerySet(DeCuentaQuerySet["DatosCobro"]):
    ruta_cuenta: ClassVar[str] = "cuenta"


class DatosCobro(models.Model):
    """Los datos de cobro de la cuenta: uno por cuenta (RN-3).

    Los dígitos verificadores de la CLABE y de la tarjeta los revisa solo el dominio.
    """

    cuenta = models.OneToOneField(Cuenta, on_delete=models.PROTECT, related_name="datos_cobro")
    banco = models.CharField(max_length=BANCO_MAX)
    titular = models.CharField(max_length=TITULAR_MAX)
    # Solo dígitos: cuenta (10 u 11), tarjeta (16) o CLABE (18).
    cuenta_o_clabe = models.CharField(max_length=18)
    instrucciones = models.CharField(max_length=INSTRUCCIONES_MAX, blank=True, default="")

    objects = DatosCobroQuerySet.as_manager()

    class Meta:
        verbose_name = "datos de cobro"
        verbose_name_plural = "datos de cobro"
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(condition=~Q(banco=""), name="datos_cobro_banco_no_vacio"),
            models.CheckConstraint(condition=~Q(titular=""), name="datos_cobro_titular_no_vacio"),
            models.CheckConstraint(
                condition=Q(cuenta_o_clabe__regex=r"^([0-9]{10,11}|[0-9]{16}|[0-9]{18})$"),
                name="datos_cobro_cuenta_o_clabe_valida",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.banco} · {self.titular}"
