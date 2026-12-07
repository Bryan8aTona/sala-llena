"""Guardia de entorno de las pruebas (RNF-1).

`conftest.py` llama a `problemas_de_entorno` al configurar pytest, antes de que pytest-django
cree la base, y aborta la sesión si encuentra alguno. Solo después, y ya con un host local
aceptado, comprueba con `base_responde` que la base esté arriba para avisar en segundos.
"""

import socket
from collections.abc import Mapping
from typing import Any

SETTINGS_DE_PRUEBAS = "config.settings.pruebas"
HOSTS_LOCALES = frozenset({"localhost", "127.0.0.1", "db"})
PREFIJO_DE_BASE = "test_"
PUERTO_POR_OMISION = 5432
TIEMPO_LIMITE_DE_BASE = 3.0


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


def base_responde(host: str, puerto: int, tiempo_limite: float) -> bool:
    """Dice si algo acepta conexiones TCP en `host:puerto` dentro del tiempo límite (segundos)."""
    try:
        with socket.create_connection((host, puerto), timeout=tiempo_limite):
            return True
    except OSError:  # incluye rechazo, host desconocido y TimeoutError
        return False


def aviso_de_base_apagada(host: str, puerto: int) -> str:
    return (
        f"Guardia de entorno: la base de pruebas no responde en {host}:{puerto}.\n"
        "Levántala con `bash scripts/base-local` (Docker Desktop abierto) y vuelve a correr pytest."
    )
