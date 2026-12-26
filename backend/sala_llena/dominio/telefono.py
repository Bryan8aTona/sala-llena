"""Teléfono a 10 dígitos (RN-16). No se verifica que exista."""

import unicodedata

# Cualquier guion (Pd) y las marcas invisibles de formato (Cf) que traen algunos números copiados.
_CATEGORIAS_DE_ADORNO = frozenset({"Cf", "Pd"})
_DIGITOS = frozenset("0123456789")
LARGO = 10

MENSAJE_TELEFONO = f"Escribe un teléfono de {LARGO} dígitos."


class TelefonoInvalido(Exception):
    """Lo escrito no queda en 10 dígitos."""


def normalizar_telefono(texto: str) -> str:
    """Quita espacios, guiones y paréntesis y el prefijo de México: «+52», «52» o «521» (así
    vienen algunos números copiados de WhatsApp). Un número de 10 dígitos que empieza con 52 no se
    toca. Lanza `TelefonoInvalido`."""
    numero = "".join(
        c
        for c in "".join(texto.split())
        if c not in "()" and unicodedata.category(c) not in _CATEGORIAS_DE_ADORNO
    )
    if numero.startswith("+52"):
        numero = numero.removeprefix("+52")
        if len(numero) == LARGO + 1:
            numero = numero.removeprefix("1")
    elif len(numero) == LARGO + 2:
        numero = numero.removeprefix("52")
    elif len(numero) == LARGO + 3:
        numero = numero.removeprefix("521")
    # `str.isdigit` aceptaría dígitos de otros alfabetos; solo valen 0-9.
    if len(numero) != LARGO or not set(numero) <= _DIGITOS:
        raise TelefonoInvalido
    return numero
