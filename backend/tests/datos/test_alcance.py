"""RN-1: toda consulta de administración pasa por `de_cuenta(cuenta)` (ADR 0008)."""

from typing import ClassVar

import pytest
from django.apps import apps
from django.core.exceptions import ImproperlyConfigured

from sala_llena.datos.alcance import DeCuentaQuerySet
from sala_llena.datos.cuentas import Cuenta

# Modelos que no cuelgan de una cuenta. Todo modelo nuevo de `sala_llena` debe tener
# `de_cuenta` o entrar aquí con una razón.
SIN_ALCANCE = {Cuenta}


class CuentasQuerySet(DeCuentaQuerySet[Cuenta]):
    """Una cuenta pertenece a sí misma: sirve para probar el filtro sin un modelo nuevo."""

    ruta_cuenta: ClassVar[str] = "pk"


class SinRutaQuerySet(DeCuentaQuerySet[Cuenta]):
    pass


@pytest.mark.django_db
def test_de_cuenta_devuelve_solo_lo_de_la_cuenta_pedida(  # RN-1
    cuenta_a: Cuenta, cuenta_b: Cuenta
) -> None:
    consulta = CuentasQuerySet(model=Cuenta)

    assert list(consulta.de_cuenta(cuenta_a)) == [cuenta_a]
    assert list(consulta.de_cuenta(cuenta_b)) == [cuenta_b]


@pytest.mark.django_db
def test_de_cuenta_se_puede_encadenar(cuenta_a: Cuenta, cuenta_b: Cuenta) -> None:  # RN-1
    consulta = CuentasQuerySet(model=Cuenta).filter(nombre="Beto")

    assert list(consulta.de_cuenta(cuenta_a)) == []
    assert list(consulta.de_cuenta(cuenta_b)) == [cuenta_b]


@pytest.mark.django_db
def test_una_subclase_sin_ruta_cuenta_falla_al_llamar_de_cuenta(cuenta_a: Cuenta) -> None:  # RN-1
    with pytest.raises(ImproperlyConfigured, match="ruta_cuenta"):
        SinRutaQuerySet(model=Cuenta).de_cuenta(cuenta_a)


def test_de_cuenta_rechaza_una_cuenta_sin_guardar() -> None:  # RN-1
    with pytest.raises(ValueError, match="guardada"):
        CuentasQuerySet(model=Cuenta).de_cuenta(Cuenta(username="sin-guardar"))


def test_todo_modelo_tiene_de_cuenta_o_esta_exento() -> None:  # RN-1
    sin_alcance = []
    for modelo in apps.get_app_config("sala_llena").get_models():
        if modelo in SIN_ALCANCE:
            continue
        manager = modelo._default_manager
        # `de_cuenta` sin `ruta_cuenta` existiría, pero fallaría al usarse.
        clase = getattr(manager, "_queryset_class", None)
        if not hasattr(manager, "de_cuenta") or not getattr(clase, "ruta_cuenta", None):
            sin_alcance.append(modelo.__name__)
    assert sin_alcance == [], (
        f"Estos modelos no tienen `de_cuenta` con `ruta_cuenta` y no están en SIN_ALCANCE: "
        f"{sin_alcance}. Usa `objects = MiQuerySet.as_manager()` con `DeCuentaQuerySet`."
    )
