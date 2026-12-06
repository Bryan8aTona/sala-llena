"""Guardia de entorno de las pruebas (RNF-1).

`conftest.py` llama a `problemas_de_entorno` al configurar pytest, antes de que pytest-django
cree la base, y aborta la sesión si encuentra alguno.
"""

from collections.abc import Mapping
from typing import Any

SETTINGS_DE_PRUEBAS = "config.settings.pruebas"
HOSTS_LOCALES = frozenset({"localhost", "127.0.0.1", "db"})
PREFIJO_DE_BASE = "test_"


def problemas_de_entorno(settings_module: str | None, base: Mapping[str, Any]) -> list[str]:
    """Devuelve por qué no es seguro correr las pruebas; vacío si se puede."""
    problemas: list[str] = []
    if settings_module != SETTINGS_DE_PRUEBAS:
        problemas.append(
            f"DJANGO_SETTINGS_MODULE es {settings_module!r}; debe ser {SETTINGS_DE_PRUEBAS!r}."
        )
    host = str(base.get("HOST") or "")
    if host not in HOSTS_LOCALES:
        problemas.append(
            f"el host de la base es {host!r}; debe ser uno de {', '.join(sorted(HOSTS_LOCALES))}."
        )
    nombres = [str(base.get("NAME") or "")]
    nombre_de_prueba = (base.get("TEST") or {}).get("NAME")
    if nombre_de_prueba:
        nombres.append(str(nombre_de_prueba))
    for nombre in nombres:
        if not nombre.startswith(PREFIJO_DE_BASE):
            problemas.append(f"la base se llama {nombre!r}; debe empezar con {PREFIJO_DE_BASE!r}.")
    return problemas
