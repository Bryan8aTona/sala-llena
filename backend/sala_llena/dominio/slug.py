"""Slug público de un evento: nombre + código, único y fijo (modelo de datos, «Slug público»).

Python puro: `dominio/` no importa Django, así que no se usa `django.utils.text.slugify`.
"""

import re
import unicodedata

BASE_MAX = 40
_NO_ALFANUMERICO = re.compile(r"[^a-z0-9]+")


def slugificar(texto: str) -> str:
    """Minúsculas, sin acentos ni caracteres fuera de ASCII; todo lo que no sea letra o número
    (incluido `_`) separa con un guion, sin guiones repetidos ni en los extremos."""
    ascii_ = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return _NO_ALFANUMERICO.sub("-", ascii_.lower()).strip("-")


def recortar(base: str, largo: int = BASE_MAX) -> str:
    """Si pasa de `largo`, corta en el último guion que cae dentro de `largo` (sin partir una
    palabra); si es una sola palabra larga, corta en `largo`."""
    if len(base) <= largo:
        return base
    guion = base[: largo + 1].rfind("-")
    return base[:guion] if guion > 0 else base[:largo]


def generar_slug(nombre: str, codigo: str) -> str:
    """`nombre-codigo` en minúsculas (máximo 47); si el nombre no deja nada útil, solo el código."""
    base = recortar(slugificar(nombre))
    codigo = codigo.lower()
    return f"{base}-{codigo}" if base else codigo
