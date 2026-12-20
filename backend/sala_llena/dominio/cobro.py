"""Número de cobro de la cuenta: normalización y validación (RN-3).

Cuenta de 10 u 11 dígitos (sin dígito verificador: cada banco usa el suyo), tarjeta de 16 (Luhn)
o CLABE de 18 (dígito verificador). Banco, titular e instrucciones solo cuidan su forma, en la API.
"""

BANCO_MAX = 80
TITULAR_MAX = 120
INSTRUCCIONES_MAX = 500
LARGOS_VALIDOS = frozenset({10, 11, 16, 18})

_PESOS_CLABE = (3, 7, 1)
_DIGITOS = frozenset("0123456789")

MENSAJE_VACIO = "Escribe la cuenta, tarjeta o CLABE."
MENSAJE_SOLO_NUMEROS = "Usa solo números; puedes separarlos con espacios o guiones."
MENSAJE_CLABE = "Revisa la CLABE: no es válida."
MENSAJE_TARJETA = "Revisa el número de tarjeta: no es válido."


class DatosCobroInvalidos(Exception):
    """Los datos de cobro rompen una regla. `errores` va de campo a mensaje."""

    def __init__(self, errores: dict[str, str]) -> None:
        super().__init__(errores)
        self.errores = errores


def normalizar_cuenta(texto: str) -> str:
    """Quita todo espacio en blanco (también tabuladores y saltos de línea) y los guiones."""
    return "".join(texto.split()).replace("-", "")


def clabe_valida(digitos: str) -> bool:
    """El dígito 18 es `(10 − (Σ (dᵢ × pᵢ mod 10)) mod 10) mod 10` de los primeros 17, con pesos
    3, 7, 1 repetidos."""
    if len(digitos) != 18 or not set(digitos) <= _DIGITOS:
        return False
    suma = sum(int(d) * _PESOS_CLABE[i % 3] % 10 for i, d in enumerate(digitos[:17]))
    return int(digitos[17]) == (10 - suma % 10) % 10


def luhn_valido(digitos: str) -> bool:
    """Algoritmo de Luhn sobre una cadena de dígitos ASCII."""
    if not digitos or not set(digitos) <= _DIGITOS:
        return False
    suma = 0
    for posicion, digito in enumerate(reversed(digitos)):
        valor = int(digito)
        if posicion % 2 == 1:
            valor *= 2
            if valor > 9:
                valor -= 9
        suma += valor
    return suma % 10 == 0


def validar_cuenta(texto: str) -> str:
    """Normaliza el número y aplica las reglas de RN-3. Devuelve solo los dígitos, o lanza
    `DatosCobroInvalidos({"cuenta_o_clabe": …})`."""
    digitos = normalizar_cuenta(texto)
    if not digitos:
        raise DatosCobroInvalidos({"cuenta_o_clabe": MENSAJE_VACIO})
    # `str.isdigit` aceptaría dígitos de otros alfabetos; solo valen 0-9.
    if not set(digitos) <= _DIGITOS:
        raise DatosCobroInvalidos({"cuenta_o_clabe": MENSAJE_SOLO_NUMEROS})
    if len(digitos) not in LARGOS_VALIDOS:
        raise DatosCobroInvalidos(
            {
                "cuenta_o_clabe": (
                    "Debe tener 10 u 11 dígitos (cuenta), 16 (tarjeta) o 18 (CLABE); "
                    f"tiene {len(digitos)}."
                )
            }
        )
    if len(digitos) == 18 and not clabe_valida(digitos):
        raise DatosCobroInvalidos({"cuenta_o_clabe": MENSAJE_CLABE})
    if len(digitos) == 16 and not luhn_valido(digitos):
        raise DatosCobroInvalidos({"cuenta_o_clabe": MENSAJE_TARJETA})
    return digitos
