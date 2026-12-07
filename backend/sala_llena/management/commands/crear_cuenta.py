import getpass
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from sala_llena.aplicacion.cuentas import DatosInvalidos, UsuarioYaExiste, crear_cuenta


class Command(BaseCommand):
    help = "Crea una cuenta organizadora (RN-2). No hay registro público."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("usuario")
        parser.add_argument("--nombre", required=True)
        parser.add_argument(
            "--contrasena",
            help="Si se omite, se pide sin mostrarla (evita dejarla en el historial).",
        )

    def handle(self, *args: Any, **opciones: Any) -> None:
        try:
            contrasena = opciones["contrasena"] or getpass.getpass("Contraseña: ")
        except EOFError as error:
            raise CommandError("No hay contraseña: usa --contrasena o una terminal.") from error
        if not contrasena:
            raise CommandError("La contraseña no puede estar vacía.")
        try:
            cuenta = crear_cuenta(opciones["usuario"], contrasena, opciones["nombre"])
        except (UsuarioYaExiste, DatosInvalidos) as error:
            raise CommandError(str(error)) from error
        self.stdout.write(self.style.SUCCESS(f"Cuenta «{cuenta.username}» creada."))
