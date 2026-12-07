# Brief

<!-- Lo llena /taller:arranque 0 con tus respuestas. Nada se decide sin ti. -->

## Problema

Quien organiza funciones privadas renta la sala, asume ese costo fijo y necesita vender suficientes lugares para cubrirlo y ganar. Vender a mano produce confusiones y lugares asignados dos veces, apartados sin pago que bloquean la venta y poca claridad sobre cuánto se ha cobrado, cuánto falta y quién puede entrar. Lo mismo aplica a otros eventos con lugares limitados, como un local dividido en puestos para pequeños comercios durante un día.

## Situación actual

- La persona organizadora vende por mensajes y manda capturas del mapa de la sala para mostrar la disponibilidad.
- Revisa comprobantes de transferencia y cuadra a mano pagos, saldos y lista de entrada.
- Referencia de escala en funciones privadas: unos 150–300 boletos de alrededor de $130 MXN, un evento cada dos meses.

## Objetivo

Una aplicación web para publicar un evento, apartar lugares desde un enlace, confirmar transferencias, seguir el punto de equilibrio y controlar la entrada. El pago ocurre fuera de la aplicación.

Se considera logrado si:

- ningún lugar queda asignado dos veces;
- ningún apartado vencido sigue bloqueando lugares;
- en menos de un minuto se sabe cuántos lugares hay libres, cuánto se cobró, cuánto falta y si ya se cubrieron los costos;
- cada llegada se confirma sin buscar en conversaciones.

## Usuario final

- **Persona organizadora:** administra sus eventos, confirma pagos y controla la entrada, sobre todo desde el teléfono. Puede compartir su cuenta con quien le ayude en la entrada; esa persona ve todo, incluidos los cobros. Es una decisión de quien organiza.
- **Quien compra o renta un lugar:** aparta desde su teléfono mediante un enlace, sin crear una cuenta, y transfiere por su cuenta.

## Alcance mínimo

### Cuentas y eventos

- Varias cuentas organizadoras aisladas entre sí: ninguna puede leer ni modificar datos de otra. Las altas se hacen por comando.
- Cada cuenta tiene varios eventos y sus propios datos de cobro, que se muestran solo después de apartar y quedan copiados en el apartado.
- Un evento puede duplicarse para reutilizar su configuración y su cuadrícula.

### Lugares

- Cada evento usa una sola modalidad, fija desde el primer apartado: lugares numerados o entrada general.
- Numerados: cuadrícula con etiquetas libres y celdas vacías para pasillos.
- Entrada general: un cupo de N lugares; el sistema asigna cualquiera libre sin mostrar su número.
- Precio base por evento y precio distinto opcional por lugar. El apartado conserva el precio con el que se hizo.

### Apartado

- Enlace público por evento. Al apartar se entrega una referencia única y un enlace privado para consultar el apartado; si se pierde, lo reenvía la persona organizadora.
- Máximo de lugares por apartado configurable por evento.
- Un solo apartado sin pagar a la vez por teléfono en cada evento, más un límite de intentos. El número no se verifica.
- Campo de nota con una pregunta configurable por evento (por ejemplo, nombre del negocio y giro).
- Vigencia configurable por evento, 24 h por defecto. Al vencer, los lugares se liberan.
- El aviso «Ya transferí» da una sola prórroga, contada desde el aviso: configurable por evento, 48 h por defecto. Si vence sin confirmación, los lugares se liberan.
- La persona organizadora puede reactivar un apartado vencido si sus lugares siguen libres.
- Quien compra puede cancelar desde su enlace mientras no haya avisado ni pagado. En cualquier otro caso cancela la persona organizadora.
- Cada evento tiene fecha de cierre de apartados en línea (por defecto, su inicio) y puede pausarse o cerrarse antes.

### Cobros y entrada

- Confirmación manual de transferencias, cuadradas con la referencia del apartado.
- Ventas manuales (efectivo en la puerta, cortesías) que descuentan cupo, aun con los apartados en línea cerrados.
- Punto de equilibrio en dinero: pagos confirmados contra renta y otros gastos.
- Registro de llegada por lugar, buscando por nombre, referencia o teléfono.
- Lista de entrada exportable por si falla la señal.

### Orden de construcción

No cambia el alcance de la v1; define qué queda usable primero.

1. Eventos, lugares y venta manual.
2. Enlace público y apartado con vencimiento.
3. Confirmación de pagos y punto de equilibrio.
4. Control de entrada y exportación.

## Fuera de alcance

- Pasarela de pagos, reembolsos dentro del sistema y verificación bancaria automática.
- Subida de comprobantes.
- Registro público de organizadores, equipos, roles y permisos propios para personal de entrada.
- Cuentas para quien compra y envío de correos, SMS o mensajes; verificación del teléfono.
- Escaneo de códigos QR (posterior a la v1).
- Editor de planos o arrastrar y soltar; plantillas compartidas de espacios.
- Aprobación previa de apartados o puestos y formularios a la medida.
- Eventos que mezclen modalidades.
- Directorio público de eventos y subdominios.
- Registro de entradas sin conexión.
- Otros idiomas y aplicaciones nativas.

## Fecha objetivo

Primera versión funcional y desplegada a mediados de enero de 2027 (meta aproximada; no depende de la fecha de un evento).

## Alternativas consideradas

| Alternativa | Resultado | Motivo |
| --- | --- | --- |
| Plataforma de boletaje existente u hoja de cálculo | Descartada | Se busca construir software propio que se use de verdad |
| Panel de administración con mapa público de solo lectura | Descartada | No cubre el apartado por parte de quien compra |
| Autoservicio con subida de comprobantes o pago en línea | Descartada | Agrega resguardo de archivos, costos e integraciones |
| **Autoservicio con transferencia externa y confirmación manual** | **Elegida** | Cubre el proceso completo sin manejar dinero ni comprobantes |
| Una sola cuenta organizadora | Descartada | Agregar el aislamiento después obliga a revisar todo el acceso a datos |
| Plataforma abierta con registro público | Descartada | Es otro producto: moderación, riesgo de eventos falsos y datos de desconocidos |

## Decisiones base

| Pregunta | Decisión | Por qué |
| --- | --- | --- |
| Dónde vive y quién lo mantiene | Planes gratuitos o de menor costo para desarrollo, demo y validación inicial. Con uso regular en eventos reales, migrar a un PaaS de pago. Lo mantiene quien administra el repositorio | Minimiza el costo mientras se valida. Se aceptan los límites de esos planes; se respalda la base a mano antes de cualquier prueba real; los contenedores permiten migrar sin reescribir |
| Stack y versión del lenguaje (tipado estricto si se puede) | Python 3.13, Django 5.2 LTS, Django REST Framework, PostgreSQL 17, Node 24 LTS, React con TypeScript estricto, Vite y Docker. Tipado con mypy y tsc | Versiones estables y errores de tipos detectados antes de ejecutar |
| Entornos: cómo se aísla la prueba de producción y qué guardia lo impide | Local con Docker, CI y producción. Las pruebas abortan si la base no es local y de pruebas. Las credenciales de producción solo existen en el hosting | Ninguna prueba puede tocar datos reales |
| Usuario final y dispositivos (matriz de resoluciones o plataformas) | Web móvil primero: 360, 768 y 1280 px de ancho, en Chrome y Safari recientes. Compra, administración y entrada funcionan en teléfono | Ambos tipos de usuario trabajan sobre todo desde el teléfono |
| Compuertas: qué comandos definen "verde" | `bash scripts/check`: formato, lint, tipos (mypy y tsc), pruebas (pytest y Vitest) y build | El mismo comando en local y en la CI |
| Fuente y licencia de assets; dónde van los créditos | Solo propios o con licencia libre, sin marcas ni logotipos de terceros; créditos en `CREDITS.md` | Repositorio público y herramienta genérica |
| Tono de los textos que ve el usuario final | Español de México, de tú: claro, cercano y breve; pesos mexicanos y hora local. Un solo idioma | Público local y menos textos que mantener |
| Acciones irreversibles y quién las ejecuta | Desplegar, migrar producción, borrar o restaurar datos: solo el dueño del repositorio, a mano y tras un respaldo. En la aplicación, cancelar pide confirmación, queda historial y nada se borra definitivamente | Evita pérdidas de datos sin recuperación |
| Licencia del proyecto (si será público) | MIT, © 2026 Colaboradores de sala-llena | Permisiva y sin datos personales |

## Supuestos por validar

Declarados, todavía sin evidencia de uso:

- La persona organizadora cambiará su forma de trabajar y usará la aplicación como registro único, incluidas las ventas por otros canales.
- Quienes compran apartarán desde un enlace en lugar de pedir por mensaje.
- Escribirán la referencia en la transferencia con la frecuencia suficiente para cuadrar pagos.
- Los lugares numerados se respetan en la sala.
- Las confusiones e impagos son lo bastante frecuentes para justificar el cambio (no hay línea base).
- Rentar una sala privada permite vender los accesos sin restricción.
- Rentar un local permite subarrendar puestos y no requiere permisos adicionales.
- Hay señal suficiente en la entrada; la lista exportada basta como respaldo.
- Los planes gratuitos aguantan una prueba real.

## Preguntas abiertas

- Datos personales: aviso de privacidad, cuánto tiempo se conservan y cómo se atiende una solicitud de borrado si nada se borra definitivamente.
- Cancelación de un evento completo (por ejemplo, por baja venta): qué pasa con sus apartados y qué ve quien compró.
- Pagos con un monto distinto al del apartado (parciales o de más).
- Cambio de lugar en un apartado ya hecho.
- Recuperación de contraseña de una cuenta organizadora sin envío de correos.

Resuelta en el diseño: el proveedor de hosting es Render para la aplicación y Neon para la base (`docs/decisiones/0010-hosting-render-y-neon.md`).
