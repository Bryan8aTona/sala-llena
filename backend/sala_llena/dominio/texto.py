"""Texto normalizado para búsqueda (RN-29)."""

import unicodedata


def normalizar_texto(texto: str) -> str:
    """Sin acentos ni diferencia de mayúsculas, con un solo espacio entre palabras. La «ñ» cuenta
    como «n»: buscar «pena» encuentra «Peña».

    El resultado mide a lo más el triple que la entrada (NFD separa una sílaba coreana en tres)."""
    descompuesto = unicodedata.normalize("NFD", texto)
    sin_marcas = "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")
    return " ".join(sin_marcas.casefold().split())
