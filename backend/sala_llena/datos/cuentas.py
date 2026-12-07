from django.contrib.auth.models import AbstractUser
from django.db import models


class Cuenta(AbstractUser):
    """Persona organizadora (ADR 0007). Solo se crea con el comando `crear_cuenta` (RN-2)."""

    nombre = models.CharField(max_length=120)

    class Meta:
        verbose_name = "cuenta"
        verbose_name_plural = "cuentas"
