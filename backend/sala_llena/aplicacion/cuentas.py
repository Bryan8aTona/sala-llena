from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from sala_llena.datos.cuentas import Cuenta

NOMBRE_MAX = 120
USUARIO_MAX = 150
CONTRASENA_MAX = 128  # el mismo límite que acepta el inicio de sesión


class UsuarioYaExiste(Exception):
    """Ya hay una cuenta con ese usuario (RN-2)."""


class DatosInvalidos(Exception):
    """Usuario, nombre o contraseña no cumplen las reglas."""


def crear_cuenta(usuario: str, contrasena: str, nombre: str) -> Cuenta:
    """Crea una cuenta organizadora. Si el usuario ya existe, no toca la existente (RN-2)."""
    usuario = usuario.strip()
    nombre = nombre.strip()
    if not usuario or len(usuario) > USUARIO_MAX:
        raise DatosInvalidos(f"El usuario debe tener entre 1 y {USUARIO_MAX} caracteres.")
    if len(contrasena) > CONTRASENA_MAX:
        raise DatosInvalidos(f"La contraseña no puede tener más de {CONTRASENA_MAX} caracteres.")
    try:
        UnicodeUsernameValidator()(usuario)
        validate_password(contrasena)
    except ValidationError as error:
        raise DatosInvalidos(" ".join(error.messages)) from error
    if not nombre or len(nombre) > NOMBRE_MAX:
        raise DatosInvalidos(f"El nombre debe tener entre 1 y {NOMBRE_MAX} caracteres.")
    existe = UsuarioYaExiste(f"Ya existe una cuenta con el usuario «{usuario}».")
    if Cuenta.objects.filter(username__iexact=usuario).exists():
        raise existe
    try:
        with transaction.atomic():
            return Cuenta.objects.create_user(username=usuario, password=contrasena, nombre=nombre)
    except IntegrityError as error:
        raise existe from error
