"""`/api/admin/sesion/`: iniciar, consultar y cerrar sesión (ADR 0007)."""

from collections.abc import Sequence
from typing import Any

from django.contrib.auth import login, logout
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import APIException
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import BaseThrottle
from rest_framework.views import APIView

from sala_llena.api.autenticacion import AutenticacionSesion
from sala_llena.api.limites import LimiteSesionPorHora, LimiteSesionPorMinuto
from sala_llena.aplicacion.cuentas import CONTRASENA_MAX
from sala_llena.aplicacion.sesion import autenticar
from sala_llena.datos.cuentas import Cuenta

MENSAJE_CREDENCIALES = "Usuario o contraseña incorrectos."


class InicioSesionSerializer(serializers.Serializer[Any]):
    usuario = serializers.CharField(max_length=150)
    contrasena = serializers.CharField(
        max_length=CONTRASENA_MAX, trim_whitespace=False, write_only=True
    )


class CuentaSesionSerializer(serializers.Serializer[Cuenta]):
    usuario = serializers.CharField(source="username", read_only=True)
    nombre = serializers.CharField(read_only=True)


class ErrorSerializer(serializers.Serializer[Any]):
    detail = serializers.CharField()


class ErrorInicioSesionSerializer(serializers.Serializer[Any]):
    """400 de `POST`: `detail` si las credenciales fallan; una lista de mensajes por campo si
    falta alguno o excede el máximo (errores de validación de DRF)."""

    detail = serializers.CharField(required=False)
    usuario = serializers.ListField(child=serializers.CharField(), required=False)
    contrasena = serializers.ListField(child=serializers.CharField(), required=False)


class CredencialesIncorrectas(APIException):
    """Mismo mensaje para usuario inexistente, contraseña incorrecta y cuenta inactiva."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = MENSAJE_CREDENCIALES
    default_code = "credenciales_incorrectas"


# La cookie `csrftoken` se entrega en toda respuesta, también en el 401 del GET: así la SPA
# obtiene el token antes de iniciar sesión. Se aplica a `dispatch` porque en `get` el 401 de
# una petición sin sesión sale antes de llegar al método.
@method_decorator(ensure_csrf_cookie, name="dispatch")
class VistaSesion(APIView):
    def get_permissions(self) -> Sequence[Any]:
        # Iniciar sesión no puede exigir sesión; lo demás sí.
        if self.request.method == "POST":
            return [AllowAny()]
        return super().get_permissions()

    def check_throttles(self, request: Request) -> None:
        # DRF no verifica CSRF en peticiones sin sesión, y aquí hace falta: sin esto otro sitio
        # podría iniciar sesión en el navegador de la persona con una cuenta ajena. Va antes del
        # límite para que una petición sin token (p. ej. un formulario de otro sitio) no gaste
        # los intentos de la IP de quien la recibe.
        if request.method == "POST":
            AutenticacionSesion().enforce_csrf(request)
        super().check_throttles(request)

    def get_throttles(self) -> list[BaseThrottle]:
        # Solo el inicio de sesión gasta intentos; consultar y cerrar sesión no.
        if self.request.method == "POST":
            return [LimiteSesionPorMinuto(), LimiteSesionPorHora()]
        return []

    @extend_schema(
        summary="Cuenta de la sesión actual",
        responses={200: CuentaSesionSerializer, 401: ErrorSerializer},
    )
    def get(self, request: Request) -> Response:
        cuenta = request.user
        assert isinstance(cuenta, Cuenta)
        return Response(CuentaSesionSerializer(cuenta).data)

    @extend_schema(
        summary="Iniciar sesión",
        request=InicioSesionSerializer,
        responses={
            200: CuentaSesionSerializer,
            400: OpenApiResponse(
                ErrorInicioSesionSerializer,
                description="Credenciales incorrectas (`detail`) o errores por campo.",
            ),
            403: ErrorSerializer,
            429: ErrorSerializer,
        },
    )
    def post(self, request: Request) -> Response:
        datos = InicioSesionSerializer(data=request.data)
        datos.is_valid(raise_exception=True)
        cuenta = autenticar(datos.validated_data["usuario"], datos.validated_data["contrasena"])
        if cuenta is None:
            raise CredencialesIncorrectas
        login(request, cuenta)
        return Response(CuentaSesionSerializer(cuenta).data)

    @extend_schema(
        summary="Cerrar sesión",
        responses={204: None, 401: ErrorSerializer, 403: ErrorSerializer},
    )
    def delete(self, request: Request) -> Response:
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)
