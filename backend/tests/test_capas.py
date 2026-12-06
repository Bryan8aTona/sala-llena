"""ADR 0002: `dominio/` es Python puro y no importa Django, DRF ni otras capas."""

import ast
from pathlib import Path

import pytest

DOMINIO = Path(__file__).resolve().parents[1] / "sala_llena" / "dominio"
PROHIBIDOS = (
    "django",
    "rest_framework",
    "sala_llena.aplicacion",
    "sala_llena.datos",
    "sala_llena.api",
)


def modulos_importados(codigo: str, paquete: str) -> set[str]:
    """Nombres absolutos de los módulos que importa `codigo`, que vive en `paquete`."""
    modulos: set[str] = set()
    for nodo in ast.walk(ast.parse(codigo)):
        if isinstance(nodo, ast.Import):
            modulos.update(alias.name for alias in nodo.names)
        elif isinstance(nodo, ast.ImportFrom):
            if nodo.level == 0:
                base = nodo.module or ""
            else:
                partes = paquete.split(".")
                partes = partes[: len(partes) - nodo.level + 1]
                base = ".".join([*partes, nodo.module] if nodo.module else partes)
            modulos.add(base)
            modulos.update(f"{base}.{alias.name}" for alias in nodo.names)
    return modulos


def es_prohibido(modulo: str) -> bool:
    return any(modulo == p or modulo.startswith(f"{p}.") for p in PROHIBIDOS)


@pytest.mark.parametrize(
    "codigo",
    [
        "import django",
        "from django.db import models",
        "from rest_framework import serializers",
        "from sala_llena.datos import modelos",
        "from ..datos import modelos",
        "from .. import api",
    ],
)
def test_detecta_imports_prohibidos(codigo: str) -> None:
    assert any(es_prohibido(m) for m in modulos_importados(codigo, "sala_llena.dominio"))


@pytest.mark.parametrize(
    "codigo",
    ["from decimal import Decimal", "from . import estados", "from .estados import Estado"],
)
def test_permite_biblioteca_estandar_y_el_propio_dominio(codigo: str) -> None:
    assert not any(es_prohibido(m) for m in modulos_importados(codigo, "sala_llena.dominio"))


def test_dominio_no_importa_otras_capas() -> None:
    archivos = sorted(DOMINIO.rglob("*.py"))
    assert archivos, f"No se encontró código en {DOMINIO}"
    violaciones = []
    for archivo in archivos:
        relativo = archivo.relative_to(DOMINIO.parent.parent).with_suffix("")
        partes = list(relativo.parts)
        if partes[-1] == "__init__":
            partes.pop()
        else:
            partes = partes[:-1]
        paquete = ".".join(partes)
        for modulo in modulos_importados(archivo.read_text(encoding="utf-8"), paquete):
            if es_prohibido(modulo):
                violaciones.append(f"{archivo.relative_to(DOMINIO)}: {modulo}")
    assert violaciones == []
