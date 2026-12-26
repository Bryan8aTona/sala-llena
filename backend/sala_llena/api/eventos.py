"""`/api/admin/eventos/`: listar, crear, ver y editar eventos, y publicar, pausar, reanudar,
cerrar apartados y duplicar (specs 0002, 0005 y 0008; RN-1, RN-4, RN-5, RN-6, RNF-10).

Los serializers validan la forma (tipo, longitud, obligatorio); las reglas (precio ≥ 0, rangos,
cierre ≤ inicio) las valida el dominio. Los mensajes se declaran aquí porque DRF trata de usted.
"""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, extend_schema_field
from rest_framework import serializers, status
from rest_framework.exceptions import APIException, NotFound, ParseError, ValidationError
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from sala_llena.api.sesion import ErrorSerializer
from sala_llena.aplicacion.duplicar import duplicar_evento
from sala_llena.aplicacion.eventos import (
    EventoNoEncontrado,
    apartados_abiertos,
    cerrar_apartados,
    crear_evento,
    editar_evento,
    listar_eventos,
    obtener_evento,
    pausar_evento,
    publicar_evento,
    reanudar_evento,
)
from sala_llena.datos.cuentas import Cuenta
from sala_llena.datos.eventos import Evento
from sala_llena.dominio.eventos import EventoInvalido, NoSePuedePublicar, TransicionInvalida

MENSAJE_NULO = "Este campo no puede quedar vacío."
MENSAJE_FECHA = "Escribe una fecha y hora válidas."
MENSAJE_PRECIO_INVALIDO = "Escribe un precio válido, por ejemplo 150.00."
MENSAJE_HORAS = "Escribe un número entero de horas, de 1 a 720."
MENSAJE_MAXIMO = "Escribe un número entero, de 1 a 100."


class FechaHoraField(serializers.DateTimeField):
    """Fecha y hora con zona (RNF-9). Sin zona se toma como la hora de la Ciudad de México.

    Rechaza las que no caben en UTC (p. ej. el año 9999 con desplazamiento): la base las guardaría
    y después no se podrían leer.
    """

    def __init__(self, **kwargs: Any) -> None:
        kwargs["error_messages"] = {
            "invalid": MENSAJE_FECHA,
            "date": MENSAJE_FECHA,
            "make_aware": MENSAJE_FECHA,
            "overflow": MENSAJE_FECHA,
            "null": MENSAJE_NULO,
        }
        super().__init__(**kwargs)

    def enforce_timezone(self, value: datetime) -> datetime:
        valor = super().enforce_timezone(value)
        try:
            valor.astimezone(UTC)
        except OverflowError:
            self.fail("overflow")
        return valor


class PrecioField(serializers.DecimalField):
    """Decimal de a lo más 8 cifras enteras y 2 decimales, enviado como número o texto."""

    def __init__(self, **kwargs: Any) -> None:
        kwargs["error_messages"] = {
            "invalid": MENSAJE_PRECIO_INVALIDO,
            "max_string_length": MENSAJE_PRECIO_INVALIDO,
            "max_decimal_places": "Usa como máximo dos decimales.",
            "max_digits": "El precio es demasiado alto.",
            "max_whole_digits": "El precio es demasiado alto.",
            "null": MENSAJE_NULO,
            **kwargs.get("error_messages", {}),
        }
        super().__init__(max_digits=10, decimal_places=2, **kwargs)

    def validate_precision(self, value: Decimal) -> Decimal:
        # DRF revisa antes el total de cifras: «0.00000000001» diría «demasiado alto».
        exponente = value.as_tuple().exponent
        if isinstance(exponente, int) and -exponente > 2:
            self.fail("max_decimal_places", max_decimal_places=2)
        return super().validate_precision(value)


def _entero(mensaje: str) -> serializers.IntegerField:
    return serializers.IntegerField(
        required=False,
        error_messages={"invalid": mensaje, "max_string_length": mensaje, "null": MENSAJE_NULO},
    )


def _texto(maximo: int, mensaje_largo: str) -> serializers.CharField:
    """Texto opcional que puede quedar vacío."""
    mensajes: Any = {
        "max_length": mensaje_largo,
        "invalid": "Escribe un texto válido.",
        "null": MENSAJE_NULO,
    }
    return serializers.CharField(
        max_length=maximo, required=False, allow_blank=True, error_messages=mensajes
    )


class EventoSerializer(serializers.ModelSerializer[Evento]):
    """El evento tal como lo ve la persona organizadora.

    Exige `context["ahora"]`: `apartados_abiertos` se calcula con la hora del servidor, una sola por
    petición (RNF-9), para que ninguna pantalla repita la regla (RN-4, RN-5).
    """

    apartados_abiertos = serializers.SerializerMethodField()

    class Meta:
        model = Evento
        fields = (
            "id",
            "nombre",
            "descripcion",
            "slug_publico",
            "estado",
            "modalidad",
            "inicio",
            "cierre_apartados",
            "precio_base",
            "max_por_apartado",
            "vigencia_horas",
            "prorroga_horas",
            "pregunta_nota",
            "creado_en",
            "apartados_abiertos",
        )
        read_only_fields = fields

    @extend_schema_field(OpenApiTypes.BOOL)
    def get_apartados_abiertos(self, evento: Evento) -> bool:
        return apartados_abiertos(evento, self.context["ahora"])


class _CamposOpcionales(serializers.Serializer[Any]):
    descripcion = _texto(1000, "La descripción puede tener hasta 1000 caracteres.")
    inicio = FechaHoraField(required=False, allow_null=True)
    cierre_apartados = FechaHoraField(required=False, allow_null=True)
    max_por_apartado = _entero(MENSAJE_MAXIMO)
    vigencia_horas = _entero(MENSAJE_HORAS)
    prorroga_horas = _entero(MENSAJE_HORAS)
    pregunta_nota = _texto(200, "La pregunta puede tener hasta 200 caracteres.")


def _nombre(*, obligatorio: bool) -> serializers.CharField:
    """Sin espacios alrededor y sin quedar vacío."""
    mensajes: Any = {
        "required": "Escribe el nombre del evento.",
        "blank": "Escribe el nombre del evento.",
        "max_length": "El nombre puede tener hasta 120 caracteres.",
        "invalid": "Escribe un texto válido.",
        "null": MENSAJE_NULO,
    }
    return serializers.CharField(max_length=120, required=obligatorio, error_messages=mensajes)


def _precio(*, obligatorio: bool) -> PrecioField:
    return PrecioField(required=obligatorio, error_messages={"required": "Escribe el precio base."})


class CrearEventoSerializer(_CamposOpcionales):
    """`nombre` y `precio_base` son obligatorios; el resto, opcional."""

    nombre = _nombre(obligatorio=True)
    precio_base = _precio(obligatorio=True)


class EditarEventoSerializer(_CamposOpcionales):
    """Cualquier subconjunto de los campos editables."""

    nombre = _nombre(obligatorio=False)
    precio_base = _precio(obligatorio=False)


class ErrorEventoSerializer(serializers.Serializer[Any]):
    """400: una lista de mensajes por cada campo con error."""

    nombre = serializers.ListField(child=serializers.CharField(), required=False)
    descripcion = serializers.ListField(child=serializers.CharField(), required=False)
    inicio = serializers.ListField(child=serializers.CharField(), required=False)
    cierre_apartados = serializers.ListField(child=serializers.CharField(), required=False)
    precio_base = serializers.ListField(child=serializers.CharField(), required=False)
    max_por_apartado = serializers.ListField(child=serializers.CharField(), required=False)
    vigencia_horas = serializers.ListField(child=serializers.CharField(), required=False)
    prorroga_horas = serializers.ListField(child=serializers.CharField(), required=False)
    pregunta_nota = serializers.ListField(child=serializers.CharField(), required=False)
    detail = serializers.CharField(required=False)


class ErrorPublicarSerializer(serializers.Serializer[Any]):
    """400 de `publicar`: una lista de mensajes por cada requisito que falta."""

    inicio = serializers.ListField(child=serializers.CharField(), required=False)
    lugares = serializers.ListField(child=serializers.CharField(), required=False)
    datos_cobro = serializers.ListField(child=serializers.CharField(), required=False)


class Conflicto(APIException):
    """409: la acción no aplica al estado del evento. `detail` dice qué hacer."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = "La acción no aplica al estado del evento."
    default_code = "conflicto"


def _cuenta(request: Request) -> Cuenta:
    cuenta = request.user
    assert isinstance(cuenta, Cuenta)
    return cuenta


def _cuerpo(request: Request) -> dict[str, Any]:
    """El cuerpo debe ser un objeto JSON; cualquier otra cosa es ilegible."""
    datos = request.data
    if not isinstance(datos, dict):
        raise ParseError
    return datos


def _como_validacion(error: EventoInvalido) -> ValidationError:
    return ValidationError({campo: [mensaje] for campo, mensaje in error.errores.items()})


class VistaEventos(APIView):
    @extend_schema(
        summary="Listar mis eventos",
        responses={200: EventoSerializer(many=True), 401: ErrorSerializer},
    )
    def get(self, request: Request) -> Response:
        ahora = timezone.now()
        eventos = listar_eventos(_cuenta(request), ahora)
        return Response(EventoSerializer(eventos, many=True, context={"ahora": ahora}).data)

    @extend_schema(
        summary="Crear un evento",
        request=CrearEventoSerializer,
        responses={
            201: EventoSerializer,
            400: ErrorEventoSerializer,
            401: ErrorSerializer,
            403: ErrorSerializer,
        },
    )
    def post(self, request: Request) -> Response:
        datos = CrearEventoSerializer(data=_cuerpo(request))
        datos.is_valid(raise_exception=True)
        try:
            evento = crear_evento(_cuenta(request), **datos.validated_data)
        except EventoInvalido as error:
            raise _como_validacion(error) from error
        cuerpo = EventoSerializer(evento, context={"ahora": timezone.now()}).data
        return Response(cuerpo, status=status.HTTP_201_CREATED)


class VistaEvento(APIView):
    @extend_schema(
        summary="Ver un evento",
        responses={200: EventoSerializer, 401: ErrorSerializer, 404: ErrorSerializer},
    )
    def get(self, request: Request, pk: int) -> Response:
        try:
            evento = obtener_evento(_cuenta(request), pk)
        except EventoNoEncontrado as error:
            raise NotFound from error
        return Response(EventoSerializer(evento, context={"ahora": timezone.now()}).data)

    @extend_schema(
        summary="Editar un evento",
        request=EditarEventoSerializer,
        responses={
            200: EventoSerializer,
            400: ErrorEventoSerializer,
            401: ErrorSerializer,
            403: ErrorSerializer,
            404: ErrorSerializer,
        },
    )
    def patch(self, request: Request, pk: int) -> Response:
        datos = EditarEventoSerializer(data=_cuerpo(request), partial=True)
        datos.is_valid(raise_exception=True)
        try:
            evento = editar_evento(_cuenta(request), pk, datos.validated_data)
        except EventoNoEncontrado as error:
            raise NotFound from error
        except EventoInvalido as error:
            raise _como_validacion(error) from error
        return Response(EventoSerializer(evento, context={"ahora": timezone.now()}).data)


class _VistaAccion(APIView):
    """Una acción sobre el estado del evento: sin cuerpo (se ignora), responde el `Evento`."""

    def ejecutar(self, cuenta: Cuenta, evento_id: int, ahora: datetime) -> Evento:
        raise NotImplementedError

    def post(self, request: Request, pk: int) -> Response:
        ahora = timezone.now()
        try:
            evento = self.ejecutar(_cuenta(request), pk, ahora)
        except EventoNoEncontrado as error:
            raise NotFound from error
        except TransicionInvalida as error:
            raise Conflicto(error.mensaje) from error
        except NoSePuedePublicar as error:
            raise ValidationError(
                {clave: [mensaje] for clave, mensaje in error.errores.items()}
            ) from error
        return Response(EventoSerializer(evento, context={"ahora": ahora}).data)


class VistaPublicar(_VistaAccion):
    @extend_schema(
        summary="Publicar un evento",
        request=None,
        responses={
            200: EventoSerializer,
            400: ErrorPublicarSerializer,
            401: ErrorSerializer,
            403: ErrorSerializer,
            404: ErrorSerializer,
            409: ErrorSerializer,
        },
    )
    def post(self, request: Request, pk: int) -> Response:
        return super().post(request, pk)

    def ejecutar(self, cuenta: Cuenta, evento_id: int, ahora: datetime) -> Evento:
        return publicar_evento(cuenta, evento_id)


class VistaPausar(_VistaAccion):
    @extend_schema(
        summary="Pausar un evento",
        request=None,
        responses={
            200: EventoSerializer,
            401: ErrorSerializer,
            403: ErrorSerializer,
            404: ErrorSerializer,
            409: ErrorSerializer,
        },
    )
    def post(self, request: Request, pk: int) -> Response:
        return super().post(request, pk)

    def ejecutar(self, cuenta: Cuenta, evento_id: int, ahora: datetime) -> Evento:
        return pausar_evento(cuenta, evento_id)


class VistaReanudar(_VistaAccion):
    @extend_schema(
        summary="Reanudar un evento en pausa",
        request=None,
        responses={
            200: EventoSerializer,
            401: ErrorSerializer,
            403: ErrorSerializer,
            404: ErrorSerializer,
            409: ErrorSerializer,
        },
    )
    def post(self, request: Request, pk: int) -> Response:
        return super().post(request, pk)

    def ejecutar(self, cuenta: Cuenta, evento_id: int, ahora: datetime) -> Evento:
        return reanudar_evento(cuenta, evento_id)


class VistaCerrar(_VistaAccion):
    @extend_schema(
        summary="Cerrar los apartados en línea",
        request=None,
        responses={
            200: EventoSerializer,
            401: ErrorSerializer,
            403: ErrorSerializer,
            404: ErrorSerializer,
            409: ErrorSerializer,
        },
    )
    def post(self, request: Request, pk: int) -> Response:
        return super().post(request, pk)

    def ejecutar(self, cuenta: Cuenta, evento_id: int, ahora: datetime) -> Evento:
        return cerrar_apartados(cuenta, evento_id, ahora)


# Aparte de `_VistaAccion`: crea otro evento en vez de cambiar el estado de este.
class VistaDuplicar(APIView):
    @extend_schema(
        summary="Duplicar un evento",
        request=None,
        responses={
            201: EventoSerializer,
            401: ErrorSerializer,
            403: ErrorSerializer,
            404: ErrorSerializer,
        },
    )
    def post(self, request: Request, pk: int) -> Response:
        try:
            evento = duplicar_evento(_cuenta(request), pk)
        except EventoNoEncontrado as error:
            raise NotFound from error
        cuerpo = EventoSerializer(evento, context={"ahora": timezone.now()}).data
        return Response(cuerpo, status=status.HTTP_201_CREATED)
