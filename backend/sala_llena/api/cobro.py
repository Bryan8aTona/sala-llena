"""`/api/admin/datos-cobro/`: ver y guardar los datos de cobro de la cuenta (spec 0004; RN-1, RN-3,
RNF-10).

El serializer valida la forma (obligatorio, largo, tipo) y llama al dominio para revisar el número,
de modo que un 400 junta los errores de todos los campos. Los mensajes se declaran aquí porque DRF
trata de usted.
"""

from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from sala_llena.api.eventos import MENSAJE_NULO, _cuenta, _cuerpo
from sala_llena.api.sesion import ErrorSerializer
from sala_llena.aplicacion.cobro import SinDatosCobro, guardar_datos_cobro, obtener_datos_cobro
from sala_llena.datos.cobro import DatosCobro
from sala_llena.dominio.cobro import (
    BANCO_MAX,
    INSTRUCCIONES_MAX,
    MENSAJE_SOLO_NUMEROS,
    MENSAJE_VACIO,
    TITULAR_MAX,
    DatosCobroInvalidos,
    validar_cuenta,
)

MENSAJE_SIN_DATOS = "Aún no tienes datos de cobro."
MENSAJE_TEXTO = "Escribe un texto válido."
CUENTA_O_CLABE_MAX = 50  # antes de normalizar: con separadores cabe una CLABE de 18 dígitos


class DatosCobroSerializer(serializers.ModelSerializer[DatosCobro]):
    """Los datos de cobro tal como los ve la persona organizadora."""

    class Meta:
        model = DatosCobro
        fields = ("banco", "titular", "cuenta_o_clabe", "instrucciones")
        read_only_fields = fields


def _texto(*, maximo: int, falta: str, largo: str) -> serializers.CharField:
    """Texto obligatorio, sin espacios alrededor y sin quedar vacío."""
    mensajes: Any = {
        "required": falta,
        "blank": falta,
        "max_length": largo,
        "invalid": MENSAJE_TEXTO,
    }
    mensajes["null"] = MENSAJE_NULO
    return serializers.CharField(max_length=maximo, error_messages=mensajes)


class GuardarDatosCobroSerializer(serializers.Serializer[Any]):
    """Los cuatro campos; `instrucciones` es opcional (si falta, queda vacío)."""

    banco = _texto(
        maximo=BANCO_MAX,
        falta="Escribe el nombre del banco.",
        largo=f"El banco puede tener hasta {BANCO_MAX} caracteres.",
    )
    titular = _texto(
        maximo=TITULAR_MAX,
        falta="Escribe el nombre del titular de la cuenta.",
        largo=f"El nombre del titular puede tener hasta {TITULAR_MAX} caracteres.",
    )
    cuenta_o_clabe = serializers.CharField(
        max_length=CUENTA_O_CLABE_MAX,
        error_messages={
            "required": MENSAJE_VACIO,
            "blank": MENSAJE_VACIO,
            "max_length": MENSAJE_SOLO_NUMEROS,
            "invalid": MENSAJE_SOLO_NUMEROS,
            "null": MENSAJE_NULO,
        },
    )
    instrucciones = serializers.CharField(
        max_length=INSTRUCCIONES_MAX,
        required=False,
        allow_blank=True,
        default="",
        error_messages={
            "max_length": f"Las instrucciones pueden tener hasta {INSTRUCCIONES_MAX} caracteres.",
            "invalid": MENSAJE_TEXTO,
            "null": MENSAJE_NULO,
        },
    )

    def validate_cuenta_o_clabe(self, valor: str) -> str:
        """Corre solo si la forma del número ya pasó; devuelve los dígitos normalizados."""
        try:
            return validar_cuenta(valor)
        except DatosCobroInvalidos as error:
            raise ValidationError(error.errores["cuenta_o_clabe"]) from error


class ErrorDatosCobroSerializer(serializers.Serializer[Any]):
    """400: una lista de mensajes por cada campo con error."""

    banco = serializers.ListField(child=serializers.CharField(), required=False)
    titular = serializers.ListField(child=serializers.CharField(), required=False)
    cuenta_o_clabe = serializers.ListField(child=serializers.CharField(), required=False)
    instrucciones = serializers.ListField(child=serializers.CharField(), required=False)
    detail = serializers.CharField(required=False)


class VistaDatosCobro(APIView):
    @extend_schema(
        summary="Ver mis datos de cobro",
        responses={200: DatosCobroSerializer, 401: ErrorSerializer, 404: ErrorSerializer},
    )
    def get(self, request: Request) -> Response:
        try:
            datos = obtener_datos_cobro(_cuenta(request))
        except SinDatosCobro as error:
            raise NotFound(MENSAJE_SIN_DATOS) from error
        return Response(DatosCobroSerializer(datos).data)

    @extend_schema(
        summary="Guardar mis datos de cobro",
        request=GuardarDatosCobroSerializer,
        responses={
            200: DatosCobroSerializer,
            400: ErrorDatosCobroSerializer,
            401: ErrorSerializer,
            403: ErrorSerializer,
        },
    )
    def put(self, request: Request) -> Response:
        datos = GuardarDatosCobroSerializer(data=_cuerpo(request))
        datos.is_valid(raise_exception=True)
        try:
            guardados = guardar_datos_cobro(_cuenta(request), **datos.validated_data)
        except DatosCobroInvalidos as error:
            raise ValidationError({campo: [m] for campo, m in error.errores.items()}) from error
        return Response(DatosCobroSerializer(guardados).data)
