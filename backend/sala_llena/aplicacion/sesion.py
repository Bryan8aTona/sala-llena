import unicodedata

from django.contrib.auth import authenticate

from sala_llena.datos.cuentas import Cuenta


def autenticar(usuario: str, contrasena: str) -> Cuenta | None:
    """Cuenta a la que corresponden las credenciales, o `None` si fallan o está inactiva.

    El usuario se compara sin espacios alrededor y sin distinguir mayúsculas: el teclado del
    teléfono suele poner la primera en mayúscula. Si no existe, se autentica igual con lo
    escrito para que `ModelBackend` gaste el mismo tiempo y no delate qué usuarios existen.
    """
    # Django guarda el usuario normalizado (NFKC): un acento escrito en forma descompuesta
    # debe coincidir con el guardado en forma compuesta.
    escrito = unicodedata.normalize("NFKC", usuario.strip())
    parecidos = list(
        Cuenta.objects.filter(username__iexact=escrito).values_list("username", flat=True)
    )
    # Si hay cuentas que solo difieren en mayúsculas (`crear_cuenta` lo impide, otras vías no),
    # gana la que se escribió exacta.
    guardado = escrito if escrito in parecidos else next(iter(parecidos), None)
    cuenta = authenticate(username=guardado or escrito, password=contrasena)
    return cuenta if isinstance(cuenta, Cuenta) else None
