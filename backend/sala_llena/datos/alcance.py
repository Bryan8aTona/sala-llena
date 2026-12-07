"""Alcance por cuenta (RN-1, ADR 0008): la única puerta a los datos de administración."""

from typing import ClassVar, Self

from django.core.exceptions import ImproperlyConfigured
from django.db import models

from sala_llena.datos.cuentas import Cuenta


class DeCuentaQuerySet[M: models.Model](models.QuerySet[M]):
    """QuerySet con `de_cuenta`. Cada modelo declara su camino hasta la cuenta.

    Ejemplos de `ruta_cuenta`: `"cuenta"` para un evento, `"evento__cuenta"` para un lugar.
    Se usa como `objects = EventoQuerySet.as_manager()`.
    """

    ruta_cuenta: ClassVar[str]

    def de_cuenta(self, cuenta: Cuenta) -> Self:
        ruta = getattr(type(self), "ruta_cuenta", None)
        if not ruta:
            raise ImproperlyConfigured(
                f"{type(self).__name__} debe definir `ruta_cuenta` para usar `de_cuenta`."
            )
        if cuenta.pk is None:
            raise ValueError("`de_cuenta` necesita una cuenta guardada.")
        return self.filter(**{ruta: cuenta.pk})
