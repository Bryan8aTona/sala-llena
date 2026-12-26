"""`/api/admin/eventos/{id}/ventas/`: listar, registrar y anular ventas de efectivo o cortesía
(spec 0006; RN-1, RN-14, RN-26, RNF-10).

El serializer valida la forma de los datos de la persona. `lugares` y `cantidad` dependen de la
modalidad del evento, que solo se conoce al bloquearlo: se pasan al caso de uso aunque vengan mal
formados, y los rechaza solo si aplican.
"""

from typing import Any

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, extend_schema_field
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.fields import Field
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from sala_llena.api.eventos import _cuenta, _cuerpo
from sala_llena.api.sesion import ErrorSerializer
from sala_llena.aplicacion.eventos import EventoNoEncontrado
from sala_llena.aplicacion.ventas import (
    MENSAJE_NOMBRE,
    PedidoVenta,
    VentaNoEncontrada,
    VentaYaRegistrada,
    anular_venta,
    listar_ventas,
    registrar_venta,
)
from sala_llena.dominio.apartados import TIPOS_DE_VENTA, EstadoApartado, Tipo
from sala_llena.dominio.lugares import LUGARES_MAX
from sala_llena.dominio.telefono import MENSAJE_TELEFONO, TelefonoInvalido, normalizar_telefono
from sala_llena.dominio.ventas import MENSAJE_TIPO, VentaEnConflicto, VentaInvalida

MENSAJE_CLAVE = "No pudimos identificar esta venta. Recarga la página."
NOMBRE_MAX = 120
MENSAJE_NOMBRE_LARGO = f"El nombre puede tener hasta {NOMBRE_MAX} caracteres."
# Ningún lugar tiene el `id` 0: el caso de uso responde que ese lugar no existe.
_LUGARES_ILEGIBLES = [0]

_TIPOS = [(tipo.value, tipo.value) for tipo in TIPOS_DE_VENTA]
_ESTADOS = [(e.value, e.value) for e in (EstadoApartado.PAGADO, EstadoApartado.CANCELADO)]


def _mensajes(mensaje: str, *claves: str) -> dict[str, Any]:
    return dict.fromkeys(("required", "null", *claves), mensaje)


class ClaveField(serializers.UUIDField):
    """Solo texto: DRF tomaría un número o un booleano como UUID."""

    def to_internal_value(self, data: Any) -> Any:
        if not isinstance(data, str):
            self.fail("invalid", value=data)
        return super().to_internal_value(data)


@extend_schema_field({"type": "array", "items": {"type": "integer"}})
class LugaresPedidosField(Field[Any, Any, Any, Any]):
    """Lista de hasta 2,500 `id`; si viene mal formada, pasa como un lugar que no existe."""

    def to_internal_value(self, data: Any) -> list[int]:
        # `type` y no `isinstance`: un booleano no es un `id`.
        if (
            isinstance(data, list)
            and len(data) <= LUGARES_MAX
            and all(type(x) is int for x in data)
        ):
            return data
        return list(_LUGARES_ILEGIBLES)


@extend_schema_field(OpenApiTypes.INT)
class CantidadField(Field[Any, Any, Any, Any]):
    """Un entero; si viene mal formado, pasa como si faltara."""

    def to_internal_value(self, data: Any) -> int | None:
        try:
            return serializers.IntegerField().to_internal_value(data)
        except ValidationError:
            return None


class RegistrarVentaSerializer(serializers.Serializer[Any]):
    """Numerada: `lugares`. General: `cantidad`. Lo de la otra modalidad se ignora."""

    clave = ClaveField(
        error_messages=_mensajes(MENSAJE_CLAVE, "invalid"),
        help_text="Un UUID por intento: repetirlo no crea otra venta.",
    )
    tipo = serializers.ChoiceField(
        choices=_TIPOS, error_messages=_mensajes(MENSAJE_TIPO, "invalid_choice")
    )
    nombre = serializers.CharField(
        max_length=NOMBRE_MAX,
        error_messages={
            **_mensajes(MENSAJE_NOMBRE, "blank", "invalid"),
            "max_length": MENSAJE_NOMBRE_LARGO,
        },
    )
    telefono = serializers.CharField(
        required=False,
        allow_null=True,
        allow_blank=True,
        error_messages={"invalid": MENSAJE_TELEFONO},
    )
    lugares = LugaresPedidosField(required=False, allow_null=True)
    cantidad = CantidadField(required=False, allow_null=True)

    def validate_telefono(self, valor: str | None) -> str | None:
        """RN-16. Vacío o solo espacios es «sin teléfono»."""
        if valor is None or not valor.strip():
            return None
        try:
            return normalizar_telefono(valor)
        except TelefonoInvalido as error:
            raise ValidationError(MENSAJE_TELEFONO) from error


class LugarVendidoSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    etiqueta = serializers.CharField()
    precio = serializers.DecimalField(max_digits=10, decimal_places=2)


class VentaSerializer(serializers.Serializer[Any]):
    id = serializers.IntegerField()
    tipo = serializers.ChoiceField(choices=_TIPOS)
    estado = serializers.ChoiceField(choices=_ESTADOS)
    referencia = serializers.CharField()
    nombre = serializers.CharField()
    telefono = serializers.CharField(allow_null=True)
    cantidad = serializers.IntegerField()
    lugares = LugarVendidoSerializer(many=True)
    # Cabe la suma de 2,500 lugares al precio máximo (RNF-8).
    total = serializers.DecimalField(max_digits=14, decimal_places=2)
    creado_en = serializers.DateTimeField()


class ErrorVentaSerializer(serializers.Serializer[Any]):
    """400: una lista de mensajes por cada campo con error."""

    clave = serializers.ListField(child=serializers.CharField(), required=False)
    tipo = serializers.ListField(child=serializers.CharField(), required=False)
    nombre = serializers.ListField(child=serializers.CharField(), required=False)
    telefono = serializers.ListField(child=serializers.CharField(), required=False)
    lugares = serializers.ListField(child=serializers.CharField(), required=False)
    cantidad = serializers.ListField(child=serializers.CharField(), required=False)
    detail = serializers.CharField(required=False)


class ConflictoVentaSerializer(serializers.Serializer[Any]):
    """409: `lugares` son los `id` ocupados (vacía cuando no aplica). `venta` es la que ya se
    registró con esa clave y otros datos; nula en los demás casos."""

    detail = serializers.CharField()
    lugares = serializers.ListField(child=serializers.IntegerField())
    venta = VentaSerializer(allow_null=True)


class VistaVentas(APIView):
    @extend_schema(
        summary="Listar las ventas vigentes de un evento",
        responses={200: VentaSerializer(many=True), 401: ErrorSerializer, 404: ErrorSerializer},
    )
    def get(self, request: Request, pk: int) -> Response:
        try:
            ventas = listar_ventas(_cuenta(request), pk)
        except EventoNoEncontrado as error:
            raise NotFound from error
        return Response(VentaSerializer(ventas, many=True).data)

    @extend_schema(
        summary="Registrar una venta de efectivo o cortesía",
        request=RegistrarVentaSerializer,
        responses={
            200: VentaSerializer,
            201: VentaSerializer,
            400: ErrorVentaSerializer,
            401: ErrorSerializer,
            403: ErrorSerializer,
            404: ErrorSerializer,
            409: ConflictoVentaSerializer,
        },
    )
    def post(self, request: Request, pk: int) -> Response:
        datos = RegistrarVentaSerializer(data=_cuerpo(request))
        datos.is_valid(raise_exception=True)
        valores = datos.validated_data
        pedido = PedidoVenta(
            clave=valores["clave"],
            tipo=Tipo(valores["tipo"]),
            nombre=valores["nombre"],
            telefono=valores.get("telefono"),
            lugares=valores.get("lugares"),
            cantidad=valores.get("cantidad"),
        )
        try:
            venta, creada = registrar_venta(_cuenta(request), pk, pedido)
        except EventoNoEncontrado as error:
            raise NotFound from error
        except VentaInvalida as error:
            raise ValidationError(error.errores) from error
        except VentaEnConflicto as error:
            # Sin pasar por el manejador de errores, que volvería texto los `id`.
            previa = error.venta if isinstance(error, VentaYaRegistrada) else None
            return Response(
                {
                    "detail": error.mensaje,
                    "lugares": error.lugares,
                    "venta": None if previa is None else VentaSerializer(previa).data,
                },
                status=status.HTTP_409_CONFLICT,
            )
        codigo = status.HTTP_201_CREATED if creada else status.HTTP_200_OK
        return Response(VentaSerializer(venta).data, status=codigo)


class VistaAnularVenta(APIView):
    @extend_schema(
        summary="Anular una venta",
        request=None,
        responses={
            200: VentaSerializer,
            401: ErrorSerializer,
            403: ErrorSerializer,
            404: ErrorSerializer,
        },
    )
    def post(self, request: Request, pk: int, venta_id: int) -> Response:
        try:
            venta = anular_venta(_cuenta(request), pk, venta_id)
        except (EventoNoEncontrado, VentaNoEncontrada) as error:
            raise NotFound from error
        return Response(VentaSerializer(venta).data)
