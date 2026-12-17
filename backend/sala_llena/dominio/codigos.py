"""Códigos aleatorios legibles: sin 0, O, 1, I ni L, que se confunden al leerlos o dictarlos."""

import secrets

ALFABETO = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"


def generar_codigo(largo: int = 6) -> str:
    """Código de `largo` caracteres del `ALFABETO`. Lo usan el slug de un evento y, en #25, la
    referencia de un apartado."""
    return "".join(secrets.choice(ALFABETO) for _ in range(largo))
