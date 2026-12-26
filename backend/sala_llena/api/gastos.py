"""`/api/admin/eventos/{id}/gastos/`: listar, agregar, editar y anular gastos (spec 0007; RN-1,
RN-7, RNF-8, RNF-10).

El serializer valida la forma de los datos; qué monto es válido lo dice el dominio.
"""

from decimal import Decimal
from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from sala_llena.api.eventos import PrecioField, _cuenta, _cuerpo
from sala_llena.api.sesion import ErrorSerializer
from sala_llena.api.ventas import ClaveField
from sala_llena.aplicacion.eventos import EventoNoEncontrado
from sala_llena.aplicacion.gastos import (
    GastoEnConflicto,
    GastoNoEncontrado,
    agregar_gasto,
    anular_gasto,
    editar_gasto,
    listar_gastos,
)
from sala_llena.dominio.gastos import (
    CONCEPTO_MAX,
    MENSAJE_CONCEPTO,
    MENSAJE_CONCEPTO_LARGO,
    MENSAJE_DECIMALES,
    MENSAJE_MONTO,
    MENSAJE_MONTO_ALTO,
    GastoInvalido,
    error_de_monto,
)

MENSAJE_CLAVE = "No pudimos identificar este gasto. Recarga la página."


def _concepto(*, obligatorio: bool) -> serializers.CharField:
    """Sin espacios alrededor y sin quedar vacío."""
    mensajes: Any = {
        **dict.fromkeys(("required", "null", "blank", "invalid"), MENSAJE_CONCEPTO),
        "max_length": MENSAJE_CONCEPTO_LARGO,
    }
    return serializers.CharField(
        max_length=CONCEPTO_MAX, required=obligatorio, error_messages=mensajes
    )


class MontoField(PrecioField):
    """El decimal de un precio, con los mensajes de un gasto y mayor que cero (RN-7)."""

    def __init__(self, **kwargs: Any) -> None:
        kwargs["error_messages"] = {
            **dict.fromkeys(("required", "null", "invalid", "max_string_length"), MENSAJE_MONTO),
            **dict.fromkeys(("max_digits", "max_whole_digits"), MENSAJE_MONTO_ALTO),
            "max_decimal_places": MENSAJE_DECIMALES,
        }
        super().__init__(**kwargs)

    def to_internal_value(self, data: Any) -> Decimal:
        monto = super().to_internal_value(data)
        mensaje = error_de_monto(monto)
        if mensaje:
            raise ValidationError(mensaje)
        return monto


class AgregarGastoSerializer(serializers.Serializer[Any]):
    clave = ClaveField(
        error_messages=dict.fromkeys(("required", "null", "invalid"), MENSAJE_CLAVE),
        help_text="Un UUID por intento: repetirlo no crea otro gasto.",
    )
    concepto = _concepto(obligatorio=True)
    monto = MontoField()


class EditarGastoSerializer(serializers.Serializer[Any]):
    """Cualquier subconjunto de los campos."""

    concepto = _concepto(obligatorio=False)
    monto = MontoField(required=False)


class GastoSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    concepto = serializers.CharField()
    monto = serializers.DecimalField(max_digits=10, decimal_places=2)
    anulado = serializers.BooleanField()


class GastosSerializer(serializers.Serializer[Any]):
    gastos = GastoSerializer(many=True)
    # No hay límite de gastos por evento: la suma no cabe en las cifras de un monto (RNF-8).
    total = serializers.DecimalField(max_digits=20, decimal_places=2)


class ErrorGastoSerializer(serializers.Serializer[Any]):
    """400: una lista de mensajes por cada campo con error."""

    clave = serializers.ListField(child=serializers.CharField(), required=False)
    concepto = serializers.ListField(child=serializers.CharField(), required=False)
    monto = serializers.ListField(child=serializers.CharField(), required=False)
    detail = serializers.CharField(required=False)


class ConflictoGastoSerializer(serializers.Serializer[Any]):
    """409: `gasto` es el gasto como está guardado."""

    detail = serializers.CharField()
    gasto = GastoSerializer()


def _conflicto(error: GastoEnConflicto) -> Response:
    # Sin pasar por el manejador de errores, que volvería texto el `id` y `anulado`.
    return Response(
        {"detail": error.mensaje, "gasto": GastoSerializer(error.gasto).data},
        status=status.HTTP_409_CONFLICT,
    )


class VistaGastos(APIView):
    @extend_schema(
        summary="Listar los gastos vigentes de un evento y su total",
        responses={200: GastosSerializer, 401: ErrorSerializer, 404: ErrorSerializer},
    )
    def get(self, request: Request, pk: int) -> Response:
        try:
            gastos = listar_gastos(_cuenta(request), pk)
        except EventoNoEncontrado as error:
            raise NotFound from error
        return Response(GastosSerializer(gastos).data)

    @extend_schema(
        summary="Agregar un gasto",
        request=AgregarGastoSerializer,
        responses={
            200: GastoSerializer,
            201: GastoSerializer,
            400: ErrorGastoSerializer,
            401: ErrorSerializer,
            403: ErrorSerializer,
            404: ErrorSerializer,
            409: ConflictoGastoSerializer,
        },
    )
    def post(self, request: Request, pk: int) -> Response:
        datos = AgregarGastoSerializer(data=_cuerpo(request))
        datos.is_valid(raise_exception=True)
        try:
            gasto, creado = agregar_gasto(_cuenta(request), pk, **datos.validated_data)
        except EventoNoEncontrado as error:
            raise NotFound from error
        except GastoInvalido as error:
            raise ValidationError(error.errores) from error
        except GastoEnConflicto as error:
            return _conflicto(error)
        codigo = status.HTTP_201_CREATED if creado else status.HTTP_200_OK
        return Response(GastoSerializer(gasto).data, status=codigo)


class VistaGasto(APIView):
    @extend_schema(
        summary="Editar un gasto",
        request=EditarGastoSerializer,
        responses={
            200: GastoSerializer,
            400: ErrorGastoSerializer,
            401: ErrorSerializer,
            403: ErrorSerializer,
            404: ErrorSerializer,
            409: ConflictoGastoSerializer,
        },
    )
    def patch(self, request: Request, pk: int, gasto_id: int) -> Response:
        datos = EditarGastoSerializer(data=_cuerpo(request), partial=True)
        datos.is_valid(raise_exception=True)
        try:
            gasto = editar_gasto(_cuenta(request), pk, gasto_id, datos.validated_data)
        except (EventoNoEncontrado, GastoNoEncontrado) as error:
            raise NotFound from error
        except GastoInvalido as error:
            raise ValidationError(error.errores) from error
        except GastoEnConflicto as error:
            return _conflicto(error)
        return Response(GastoSerializer(gasto).data)


class VistaAnularGasto(APIView):
    @extend_schema(
        summary="Anular un gasto",
        request=None,
        responses={
            200: GastoSerializer,
            401: ErrorSerializer,
            403: ErrorSerializer,
            404: ErrorSerializer,
        },
    )
    def post(self, request: Request, pk: int, gasto_id: int) -> Response:
        try:
            gasto = anular_gasto(_cuenta(request), pk, gasto_id)
        except (EventoNoEncontrado, GastoNoEncontrado) as error:
            raise NotFound from error
        return Response(GastoSerializer(gasto).data)
