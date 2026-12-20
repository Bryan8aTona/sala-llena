"""`/api/admin/eventos/{id}/lugares/`: ver y configurar los lugares (spec 0003; RN-1, RNF-10).

Los serializers validan la forma; las reglas (RN-8 a RN-12) las valida el dominio. Un 400 lleva
`lugares` como lista paralela a la enviada, venga de donde venga.
"""

from typing import Any

from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.fields import Field
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from sala_llena.api.eventos import PrecioField, _cuenta, _cuerpo
from sala_llena.api.sesion import ErrorSerializer
from sala_llena.aplicacion.eventos import EventoNoEncontrado
from sala_llena.aplicacion.lugares import (
    PedidoGeneral,
    PedidoNumerada,
    configurar_lugares,
    obtener_lugares,
)
from sala_llena.dominio.lugares import (
    LUGARES_MAX,
    MENSAJE_COLUMNAS,
    MENSAJE_CUPO,
    MENSAJE_ETIQUETA_VACIA,
    MENSAJE_FILAS,
    MENSAJE_NO_EXISTE,
    LugaresInvalidos,
    LugarPedido,
    Modalidad,
)

MENSAJE_MODALIDAD = "Elige una modalidad: numerada o general."
MENSAJE_CELDA = "Escribe una fila y una columna válidas."
MENSAJE_FALTA_LISTA = "Falta la lista de lugares."
MENSAJE_DEMASIADOS = f"La cuadrícula puede tener hasta {LUGARES_MAX:,} lugares."
MENSAJE_LUGAR = "Escribe los datos de cada lugar."

_MODALIDADES = [(modalidad.value, modalidad.value) for modalidad in Modalidad]


def _entero(mensaje: str, *, minimo: int | None = None, **kwargs: Any) -> serializers.IntegerField:
    claves = ("required", "null", "invalid", "min_value", "max_string_length")
    if minimo is not None:
        kwargs["min_value"] = minimo
    return serializers.IntegerField(error_messages=dict.fromkeys(claves, mensaje), **kwargs)


class LugarPedidoSerializer(serializers.Serializer[Any]):
    id = _entero(MENSAJE_NO_EXISTE, required=False)
    fila = _entero(MENSAJE_CELDA, minimo=0)
    columna = _entero(MENSAJE_CELDA, minimo=0)
    # Lo vacío y el largo los revisa el dominio, para que salgan junto con las repetidas.
    etiqueta = serializers.CharField(
        allow_blank=True,
        error_messages={
            "required": MENSAJE_ETIQUETA_VACIA,
            "null": MENSAJE_ETIQUETA_VACIA,
            "invalid": "Escribe un texto válido.",
        },
    )
    precio = PrecioField(required=False, allow_null=True)


class ListaDeLugares(serializers.ListSerializer[Any]):
    """Los errores salen como lista paralela a la enviada (`{}` en los que están bien), la misma
    forma que usa el dominio."""

    def to_internal_value(self, data: Any) -> list[Any]:
        if not isinstance(data, list):
            raise ValidationError([MENSAJE_FALTA_LISTA])
        if len(data) > LUGARES_MAX:
            raise ValidationError([MENSAJE_DEMASIADOS])
        hijo = self.child
        assert hijo is not None
        validos: list[Any] = []
        errores: list[Any] = []
        for lugar in data:
            try:
                if lugar is None:
                    raise ValidationError({"non_field_errors": [MENSAJE_LUGAR]})
                validos.append(hijo.run_validation(lugar))
                errores.append({})
            except ValidationError as error:
                errores.append(error.detail)
        if any(errores):
            raise ValidationError(errores)
        return validos


class ConfigurarLugaresSerializer(serializers.Serializer[Any]):
    """Numerada: `filas`, `columnas` y `lugares`. General: `cupo`. Lo de la otra modalidad se
    ignora."""

    modalidad = serializers.ChoiceField(
        choices=_MODALIDADES,
        error_messages=dict.fromkeys(("required", "null", "invalid_choice"), MENSAJE_MODALIDAD),
    )
    filas = _entero(MENSAJE_FILAS, required=False)
    columnas = _entero(MENSAJE_COLUMNAS, required=False)
    lugares = ListaDeLugares(
        child=LugarPedidoSerializer(error_messages={"invalid": MENSAJE_LUGAR}),
        required=False,
        error_messages={"required": MENSAJE_FALTA_LISTA, "null": MENSAJE_FALTA_LISTA},
    )
    cupo = _entero(MENSAJE_CUPO, required=False)

    def get_fields(self) -> dict[str, Field[Any, Any, Any, Any]]:
        """Con datos, deja solo los campos de la modalidad pedida y los vuelve obligatorios. Sin
        datos (al generar el contrato) quedan todos, opcionales."""
        campos = super().get_fields()
        datos = getattr(self, "initial_data", None)
        if datos is None:
            return campos
        modalidad = datos.get("modalidad")
        if modalidad == Modalidad.NUMERADA:
            propios = ["filas", "columnas", "lugares"]
        elif modalidad == Modalidad.GENERAL:
            propios = ["cupo"]
        else:
            propios = []
        for nombre in propios:
            campos[nombre].required = True
        return {nombre: campos[nombre] for nombre in ["modalidad", *propios]}


class LugarSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    fila = serializers.IntegerField()
    columna = serializers.IntegerField()
    etiqueta = serializers.CharField()
    precio = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)
    ocupado = serializers.BooleanField()


class LugaresSerializer(serializers.Serializer[Any]):
    modalidad = serializers.ChoiceField(choices=_MODALIDADES, allow_null=True)
    modalidad_editable = serializers.BooleanField()
    filas = serializers.IntegerField(allow_null=True)
    columnas = serializers.IntegerField(allow_null=True)
    cupo = serializers.IntegerField(allow_null=True)
    ocupados = serializers.IntegerField()
    lugares = LugarSerializer(many=True)


class ErrorLugaresSerializer(serializers.Serializer[Any]):
    """400: mensajes por campo. `lugares` es una lista paralela a la enviada, con los mensajes de
    cada lugar por campo (`{}` si está bien), o una lista de mensajes si falla la lista entera."""

    modalidad = serializers.ListField(child=serializers.CharField(), required=False)
    filas = serializers.ListField(child=serializers.CharField(), required=False)
    columnas = serializers.ListField(child=serializers.CharField(), required=False)
    lugares = serializers.ListField(child=serializers.JSONField(), required=False)
    lugares_quitados = serializers.ListField(child=serializers.CharField(), required=False)
    cupo = serializers.ListField(child=serializers.CharField(), required=False)
    detail = serializers.CharField(required=False)


def _pedido(datos: dict[str, Any]) -> PedidoNumerada | PedidoGeneral:
    if datos["modalidad"] == Modalidad.GENERAL:
        return PedidoGeneral(datos["cupo"])
    lugares = [
        LugarPedido(x.get("id"), x["fila"], x["columna"], x["etiqueta"], x.get("precio"))
        for x in datos["lugares"]
    ]
    return PedidoNumerada(datos["filas"], datos["columnas"], lugares)


class VistaLugaresEvento(APIView):
    @extend_schema(
        summary="Ver los lugares de un evento",
        responses={200: LugaresSerializer, 401: ErrorSerializer, 404: ErrorSerializer},
    )
    def get(self, request: Request, pk: int) -> Response:
        try:
            estado = obtener_lugares(_cuenta(request), pk, timezone.now())
        except EventoNoEncontrado as error:
            raise NotFound from error
        return Response(LugaresSerializer(estado).data)

    @extend_schema(
        summary="Configurar los lugares de un evento",
        request=ConfigurarLugaresSerializer,
        responses={
            200: LugaresSerializer,
            400: ErrorLugaresSerializer,
            401: ErrorSerializer,
            403: ErrorSerializer,
            404: ErrorSerializer,
        },
    )
    def put(self, request: Request, pk: int) -> Response:
        datos = ConfigurarLugaresSerializer(data=_cuerpo(request))
        datos.is_valid(raise_exception=True)
        try:
            estado = configurar_lugares(
                _cuenta(request), pk, _pedido(datos.validated_data), timezone.now()
            )
        except EventoNoEncontrado as error:
            raise NotFound from error
        except LugaresInvalidos as error:
            raise ValidationError(error.errores) from error
        return Response(LugaresSerializer(estado).data)
