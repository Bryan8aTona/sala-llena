from django.contrib.auth import authenticate

from sala_llena.datos.cuentas import Cuenta


def autenticar(usuario: str, contrasena: str) -> Cuenta | None:
    """Cuenta a la que corresponden las credenciales, o `None` si fallan o está inactiva.

    El usuario se compara sin espacios alrededor y sin distinguir mayúsculas: el teclado del
    teléfono suele poner la primera en mayúscula. Si no existe, se autentica igual con lo
    escrito para que `ModelBackend` gaste el mismo tiempo y no delate qué usuarios existen.
    """
    escrito = usuario.strip()
    guardado = (
        Cuenta.objects.filter(username__iexact=escrito).values_list("username", flat=True).first()
    )
    cuenta = authenticate(username=guardado or escrito, password=contrasena)
    return cuenta if isinstance(cuenta, Cuenta) else None
