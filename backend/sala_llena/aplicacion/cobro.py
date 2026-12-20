"""Casos de uso de los datos de cobro: ver y guardar (RN-1, RN-3). Toda consulta pasa por
`de_cuenta` (ADR 0008)."""

from sala_llena.datos.cobro import DatosCobro
from sala_llena.datos.cuentas import Cuenta
from sala_llena.dominio.cobro import validar_cuenta


class SinDatosCobro(Exception):
    """La cuenta aún no tiene datos de cobro."""


def obtener_datos_cobro(cuenta: Cuenta) -> DatosCobro:
    try:
        return DatosCobro.objects.de_cuenta(cuenta).get()
    except DatosCobro.DoesNotExist as error:
        raise SinDatosCobro from error


def guardar_datos_cobro(
    cuenta: Cuenta, *, banco: str, titular: str, cuenta_o_clabe: str, instrucciones: str
) -> DatosCobro:
    """Crea o reemplaza los cuatro campos (RN-3). Valida y normaliza el número antes de escribir.

    Dos guardados simultáneos de la primera vez no dan error: el índice único de `cuenta` hace
    fallar el segundo `INSERT`, `update_or_create` vuelve a leer y actualiza; gana el último.
    """
    digitos = validar_cuenta(cuenta_o_clabe)
    datos, _ = DatosCobro.objects.update_or_create(
        cuenta=cuenta,
        defaults={
            "banco": banco,
            "titular": titular,
            "cuenta_o_clabe": digitos,
            "instrucciones": instrucciones,
        },
    )
    return datos
