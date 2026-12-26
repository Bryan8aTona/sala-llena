# Requerimientos

<!-- Lo redacta /taller:arranque 1. Cada regla tiene ID y se puede comprobar con una prueba. -->

Fuente: `docs/brief.md`. Las horas se guardan en UTC y se muestran en hora de la Ciudad de México. Los montos son en pesos mexicanos con centavos exactos.

## Glosario

- **Lugar ocupado:** lugar de un apartado `pendiente`, `avisado` o `pagado`, o de una venta manual vigente. Todo lo demás está libre.
- **Apartado sin pagar:** apartado en estado `pendiente` o `avisado`.
- **Estados del apartado:** `pendiente` → `avisado` («Ya transferí») → `pagado`; desde `pendiente` o `avisado` puede pasar a `vencido` o `cancelado`; `pagado` puede pasar a `cancelado`.
- **Estados del evento:** `borrador`, `publicado`, `pausado`. Los apartados en línea están **abiertos** solo si el evento está publicado y no ha llegado su fecha de cierre.

## Reglas de negocio

### Cuentas

### RN-1: Aislamiento entre cuentas
- **Regla:** Una cuenta organizadora solo puede leer y modificar sus propios eventos, lugares, apartados, ventas, gastos, llegadas y datos de cobro.
- **Casos borde:** pedir por identificador un recurso de otra cuenta responde «no encontrado», igual que uno inexistente; los listados y búsquedas nunca incluyen datos de otra cuenta; una petición sin sesión a cualquier recurso de administración se rechaza.

### RN-2: Alta de cuentas por comando
- **Regla:** Las cuentas organizadoras se crean solo con un comando de administración. No existe registro público.
- **Casos borde:** crear una cuenta con un usuario que ya existe falla sin modificar la existente; ninguna ruta pública permite crear cuentas.

### RN-3: Datos de cobro
- **Regla:** Cada cuenta tiene sus datos de cobro (banco, titular, cuenta o CLABE, instrucciones). Se muestran a quien compra solo después de apartar, y se copian en el apartado al crearlo.
- **Número:** de `cuenta_o_clabe` se quitan espacios y guiones y se guarda solo con dígitos (ASCII). Largos válidos: 10 u 11 (cuenta, sin dígito verificador), 16 (tarjeta, con Luhn) o 18 (CLABE, con su dígito verificador); cualquier otro se rechaza.
- **Campos:** banco (hasta 80), titular (hasta 120) y número son obligatorios; las instrucciones (hasta 500, con saltos de línea) son opcionales.
- **Casos borde:** cambiar los datos de cobro no altera los apartados existentes; la página pública del evento nunca los muestra; si la cuenta no tiene datos de cobro, el evento no se puede publicar; los datos de cobro se cambian pero no se quitan (no hay forma de borrarlos); un número de 16 dígitos se trata como tarjeta aunque la persona lo haya llamado cuenta, y uno de 18 que no es CLABE válida se rechaza.

### Eventos

### RN-4: Estado inicial y publicación
- **Regla:** Un evento nuevo empieza en `borrador`. Mientras está en borrador, su enlace público responde «no disponible». La persona organizadora lo publica, lo pausa y lo reanuda.
- **Casos borde:** en borrador y en pausa sí se registran ventas manuales; pausar no afecta apartados existentes (pueden avisar, cancelar, pagarse y vencer); publicar requiere fecha de inicio, modalidad configurada, al menos un lugar y datos de cobro (si falta algo, la respuesta dice qué); un evento publicado o en pausa no puede quedarse sin fecha de inicio ni con la cuadrícula sin lugares; repetir una acción (publicar un evento ya publicado, pausar uno ya en pausa) no cambia nada; un evento en pausa se reanuda, no se publica; pausar, reanudar y cerrar apartados solo aplican a un evento ya publicado; los apartados están abiertos solo con el evento publicado y antes del cierre.

### RN-5: Fecha de cierre de apartados en línea
- **Regla:** Cada evento tiene fecha de cierre de apartados en línea; por defecto, su inicio. Cerrar antes equivale a mover la fecha de cierre a ahora.
- **Casos borde:** «cerrar apartados» solo aplica con el evento publicado o en pausa, y si los apartados ya están cerrados por fecha no cambia nada (no se mueve un cierre pasado); un evento publicado con el inicio ya pasado tiene los apartados cerrados; la fecha de cierre no puede ser posterior al inicio, y sin fecha de inicio no puede haber fecha de cierre (quitar el inicio de un evento con cierre se rechaza); después del cierre no se crean apartados en línea, pero los existentes siguen pudiendo avisar, cancelarse y confirmarse; mover la fecha de cierre a futuro (sin pasar del inicio) reabre los apartados.

### RN-6: Duplicar evento
- **Regla:** Duplicar crea un evento en `borrador` con el mismo nombre, descripción y configuración (modalidad, precios, vigencia, prórroga, pregunta de la nota, máximo por apartado), la misma cuadrícula o cupo y la misma lista de gastos.
- **Casos borde:** se duplica un evento propio en cualquier estado; se copian solo los lugares activos y los gastos vigentes; no se copian apartados, ventas, llegadas, historial, fechas ni enlace público (el duplicado tiene su propio enlace); los gastos copiados son independientes de los originales; cada vez que se duplica se crea otro borrador.

### RN-7: Gastos
- **Regla:** Cada evento tiene una lista de gastos (concepto y monto), por ejemplo la renta. El total de gastos es la suma de los gastos vigentes.
- **Casos borde:** el concepto es obligatorio (hasta 120 caracteres) y el monto debe ser mayor que cero, con dos decimales como máximo; los gastos se registran en cualquier estado del evento; repetir el envío del mismo registro no crea otro gasto; editar o anular un gasto queda en el historial y el gasto anulado deja de sumar; un gasto anulado no se edita, y anularlo de nuevo no cambia nada.

### Lugares

### RN-8: Modalidad única y fija
- **Regla:** Cada evento usa una sola modalidad: lugares numerados o entrada general. La modalidad queda fija desde el primer apartado o la primera venta manual, lo que ocurra antes.
- **Casos borde:** cambiar la modalidad con al menos un apartado o venta (en cualquier estado, incluidos vencidos y cancelados) se rechaza; un evento no puede mezclar modalidades.

### RN-9: Cuadrícula de lugares numerados
- **Regla:** En modalidad numerada, el evento tiene una cuadrícula de filas y columnas, de hasta 50 × 50. Cada celda es un lugar con etiqueta libre, de hasta 20 caracteres, o una celda vacía (pasillo).
- **Casos borde:** las etiquetas no se repiten dentro del evento (sin distinguir mayúsculas ni espacios al inicio o al final); una etiqueta vacía no es válida; una cuadrícula sin lugares no se puede publicar.

### RN-10: Cupo de entrada general
- **Regla:** En entrada general, el evento tiene un cupo de N lugares. El sistema asigna cualquier lugar libre y quien compra no ve su número.
- **Casos borde:** N es un entero de 1 a 1,000; al apartar se pide una cantidad, no lugares concretos.

### RN-11: Editar lugares con ocupación
- **Regla:** Con lugares ocupados se pueden agregar lugares, cambiar precios y editar o quitar lugares libres. No se puede quitar ni cambiar la etiqueta de un lugar ocupado, ni bajar el cupo por debajo de los lugares ocupados.
- **Casos borde:** convertir en pasillo una celda ocupada se rechaza, y mover un lugar ocupado a otra celda también (su precio sí se puede cambiar); bajar el cupo exactamente al número de ocupados se permite.

### RN-12: Precios
- **Regla:** Cada evento tiene un precio base. En modalidad numerada, un lugar puede tener un precio propio que sustituye al base. El apartado guarda el precio de cada lugar al crearse y su total es la suma.
- **Casos borde:** cambiar precios no altera apartados ni ventas existentes; el precio puede ser cero; no se aceptan precios negativos; el precio base es obligatorio al crear el evento (publicar no lo revisa, y un cero por descuido regalaría el evento); como máximo dos decimales y hasta 99,999,999.99.

### Apartado en línea

### RN-13: Crear un apartado
- **Regla:** Desde el enlace público del evento, quien compra elige lugares (numerados) o una cantidad (entrada general) y da nombre y teléfono, más la nota si el evento la pide. Se crea un apartado `pendiente` con una referencia única y un enlace privado, y se le muestran los datos de cobro y el total.
- **Casos borde:** solo se puede apartar con los apartados en línea abiertos (RN-4, RN-5); nombre y teléfono son obligatorios; la nota es opcional, con un máximo de 500 caracteres, y su pregunta la define cada evento.

### RN-14: Ningún lugar asignado dos veces
- **Regla:** Un lugar no puede estar ocupado por más de un apartado o venta a la vez. El apartado se crea completo o no se crea: si alguno de los lugares pedidos ya está ocupado, falla entero y no ocupa ninguno.
- **Casos borde:** dos peticiones simultáneas por el mismo lugar: una gana y la otra recibe un error que indica qué lugares ya no están libres; en entrada general, pedir más lugares que los libres falla sin apartar ninguno.

### RN-15: Máximo de lugares por apartado
- **Regla:** Cada evento fija un máximo de lugares por apartado en línea; por defecto, 6.
- **Casos borde:** el máximo es un entero de 1 a 100; pedir cero lugares o más del máximo se rechaza; el máximo no aplica a ventas manuales.

### RN-16: Teléfono
- **Regla:** El teléfono se normaliza a 10 dígitos (se quitan espacios, guiones, paréntesis y el prefijo +52, 52 o +52 1). No se verifica.
- **Casos borde:** un teléfono que tras normalizar no tiene 10 dígitos se rechaza; «55 1234 5678», «+52 5512345678», «+52 1 55 1234 5678» (como lo copian algunas apps de mensajes) y «(55)1234-5678» son el mismo teléfono; un número de 10 dígitos que empieza con 52 no se toca.

### RN-17: Un apartado sin pagar por teléfono
- **Regla:** Un teléfono no puede tener más de un apartado sin pagar a la vez en el mismo evento.
- **Casos borde:** cuando el apartado anterior vence, se cancela o se paga, el teléfono puede volver a apartar; tener apartados pagados no impide apartar otra vez; la regla no aplica a acciones de la persona organizadora.

### RN-18: Límite de intentos por teléfono
- **Regla:** Si un teléfono acumula 3 apartados en el mismo evento que vencieron o que canceló quien compra, ya no puede apartar en línea en ese evento.
- **Casos borde:** los apartados cancelados por la persona organizadora no cuentan; un apartado vencido que se reactiva o se paga deja de contar; el teléfono bloqueado puede recibir una venta manual.

### RN-19: Referencia y enlace privado
- **Regla:** Cada apartado tiene una referencia única, corta y fácil de dictar, para escribirla en la transferencia, y un enlace privado para consultar su estado, sus lugares, su total y los datos de cobro copiados.
- **Casos borde:** la referencia no usa caracteres confundibles (0/O, 1/I/L); conocer la referencia no da acceso al enlace privado; la persona organizadora puede ver y copiar el enlace privado para reenviarlo.

### RN-20: Vigencia
- **Regla:** Un apartado `pendiente` vence al cumplirse la vigencia del evento (24 h por defecto) contada desde su creación. Al vencer pasa a `vencido` y sus lugares quedan libres.
- **Casos borde:** la vigencia es un número entero de horas de 1 a 720 (30 días); ningún apartado sin pagar vence después del inicio del evento: si la vigencia lo rebasa, vence al inicio; un lugar de un apartado vencido está libre en el instante en que vence, aunque nadie haya consultado el apartado ni haya corrido ningún proceso.

### RN-21: Aviso «Ya transferí» y prórroga
- **Regla:** Quien compra puede avisar «Ya transferí» una sola vez, desde su enlace privado, mientras el apartado está `pendiente`. El apartado pasa a `avisado` y su vencimiento se vuelve el aviso más la prórroga del evento (48 h por defecto). Si vence sin confirmación, pasa a `vencido` y sus lugares quedan libres.
- **Casos borde:** la prórroga es un número entero de horas de 1 a 720 (30 días); si el aviso más la prórroga queda antes del vencimiento que ya tenía, se conserva el que tenía; el nuevo vencimiento nunca pasa del inicio del evento; un apartado vencido o cancelado no puede avisar.

### RN-22: Cancelar
- **Regla:** Quien compra puede cancelar desde su enlace privado solo si el apartado está `pendiente`. La persona organizadora puede cancelar un apartado `pendiente`, `avisado` o `pagado`. Cancelar libera los lugares.
- **Casos borde:** cancelar un apartado `pagado` no registra ningún reembolso (ocurre fuera del sistema) y deja de sumar a lo cobrado; un apartado `vencido` o `cancelado` no se puede cancelar.

### RN-23: Reactivar un apartado vencido
- **Regla:** La persona organizadora puede reactivar un apartado `vencido` si todos sus lugares siguen libres. Vuelve a `pendiente` con una vigencia nueva y completa contada desde la reactivación, con los mismos precios y datos de cobro.
- **Casos borde:** si algún lugar está ocupado, no se reactiva; si el apartado ya había usado su prórroga, no puede volver a avisar; no se puede reactivar después del inicio del evento (sí se puede confirmar el pago, RN-25); un apartado cancelado no se reactiva.

### Cobros

### RN-24: Confirmar pago
- **Regla:** La persona organizadora confirma la transferencia de un apartado `pendiente` o `avisado`, que pasa a `pagado`. El monto cobrado es el total del apartado.
- **Casos borde:** la persona organizadora puede buscar el apartado por su referencia; confirmar dos veces el mismo apartado no lo cuenta dos veces; confirmar un apartado cancelado se rechaza.

### RN-25: Confirmar el pago de un apartado vencido
- **Regla:** Confirmar el pago de un apartado `vencido` lo pasa directamente a `pagado` si todos sus lugares siguen libres, con los precios que tenía.
- **Casos borde:** si algún lugar está ocupado, se rechaza y no cambia nada; se permite también después del inicio del evento.

### RN-26: Ventas manuales
- **Regla:** La persona organizadora registra ventas manuales de tipo efectivo o cortesía, con nombre obligatorio y teléfono opcional. En numerados elige los lugares; en entrada general indica la cantidad y el sistema asigna. Una venta de efectivo cobra el precio vigente de cada lugar; una cortesía, $0.
- **Casos borde:** se permiten en borrador, en pausa, después del cierre y después del inicio del evento; respetan RN-14 (ningún lugar dos veces); no aplican RN-15, RN-17 ni RN-18; anular una venta libera sus lugares, queda en el historial y deja de sumar a lo cobrado; anularla de nuevo no cambia nada; repetir el envío del mismo registro no crea otra venta; se exige que el evento tenga sus lugares configurados.

### RN-27: Resumen y punto de equilibrio
- **Regla:** El resumen del evento muestra: lugares libres y ocupados; cobrado (apartados pagados más ventas de efectivo vigentes); pendiente (total de apartados sin pagar); total de gastos; y la diferencia entre cobrado y gastos, indicando si ya se cubrieron los costos y cuánto falta o cuánto se gana.
- **Casos borde:** las cortesías ocupan lugar pero suman $0; los apartados vencidos y cancelados no cuentan en ninguna cifra; un evento sin gastos se muestra cubierto desde $0; las cifras reflejan los vencimientos al instante de la consulta (RN-20).

### Entrada

### RN-28: Registrar llegada
- **Regla:** La persona organizadora registra la llegada por lugar, solo en lugares de apartados `pagado` o de ventas manuales vigentes. Puede deshacer una llegada.
- **Casos borde:** un apartado de varios lugares puede registrar llegadas parciales (por ejemplo, 2 de 3); registrar dos veces el mismo lugar no duplica la llegada; un lugar de un apartado sin pagar no se puede registrar hasta confirmar el pago o hacer una venta manual; deshacer una llegada queda en el historial.

### RN-29: Búsqueda en la entrada
- **Regla:** En la entrada se busca por nombre, referencia o teléfono, dentro del evento.
- **Casos borde:** el nombre se busca por coincidencia parcial sin distinguir mayúsculas ni acentos; el teléfono se normaliza como en RN-16 antes de buscar; la referencia se busca sin distinguir mayúsculas.

### RN-30: Exportar lista de entrada
- **Regla:** La lista de entrada se exporta en CSV con una fila por apartado pagado o venta manual vigente: referencia, nombre, teléfono, lugares (etiquetas o cantidad en entrada general), tipo (transferencia, efectivo o cortesía), monto y llegadas registradas.
- **Casos borde:** un evento sin ventas exporta solo el encabezado; los acentos y la «ñ» se ven bien al abrirlo en Excel y Google Sheets; no incluye apartados sin pagar, vencidos ni cancelados.

### Historial

### RN-31: Historial y nada se borra
- **Regla:** Cada cambio de estado de un apartado, venta, gasto o llegada queda en un historial con fecha, hora y quién lo hizo (persona organizadora, quien compra o el sistema por vencimiento). Ningún apartado, venta, gasto o llegada se borra definitivamente.
- **Casos borde:** cancelar, anular y deshacer son cambios de estado, no borrados; el historial no se puede editar desde la aplicación.

## Requisitos no funcionales

### RNF-1: Pruebas aisladas del entorno real
- **Requisito:** Las pruebas abortan antes de ejecutarse si la base de datos no es local y de pruebas. La guardia tiene su propia prueba.

### RNF-2: Aislamiento verificado
- **Requisito:** Cada ruta de administración tiene una prueba que, con la sesión de otra cuenta, recibe «no encontrado» (RN-1).

### RNF-3: Concurrencia
- **Requisito:** Una prueba lanza al menos 10 peticiones simultáneas por el mismo lugar y comprueba que exactamente una ocupa el lugar (RN-14).

### RNF-4: Web móvil primero
- **Requisito:** Compra, administración y entrada funcionan en anchos de 360, 768 y 1280 px, en versiones recientes de Chrome y Safari, sin desplazamiento horizontal de la página (la cuadrícula de lugares puede desplazarse dentro de su propio contenedor).

### RNF-5: Accesibilidad básica
- **Requisito:** Contraste de texto AA de WCAG 2.2; zonas táctiles de al menos 44 × 44 px; el estado de un lugar (libre, ocupado, elegido) no se distingue solo por color.

### RNF-6: Privacidad en lo público
- **Requisito:** La página pública del evento muestra solo la disponibilidad y los precios: nunca nombres, teléfonos, notas, referencias ni datos de cobro. El enlace privado de un apartado usa un token aleatorio de al menos 128 bits.

### RNF-7: Resumen rápido
- **Requisito:** El número de consultas a la base para el resumen del evento (RN-27) y para el mapa de lugares no crece con el número de lugares ni de apartados; una prueba con 500 lugares lo verifica.

### RNF-8: Montos exactos
- **Requisito:** Los montos se guardan y se calculan como decimales con dos cifras, nunca como números de punto flotante, y se muestran como `$1,234.00`.

### RNF-9: Hora local
- **Requisito:** Las fechas se guardan en UTC y se muestran en la zona `America/Mexico_City`. Los vencimientos se calculan con la hora del servidor, no con la del dispositivo.

### RNF-10: Textos
- **Requisito:** Todos los textos que ve el usuario final están en español de México, de tú, claros y breves. Un solo idioma.

### RNF-11: Confirmación en lo destructivo
- **Requisito:** Cancelar un apartado, anular una venta o un gasto y deshacer una llegada piden confirmación en la interfaz antes de ejecutarse.

### RNF-12: Compuertas
- **Requisito:** `bash scripts/check` corre formato, lint, tipos (mypy y tsc estricto), pruebas (pytest y Vitest) y build, y es el mismo comando en local y en la CI.

## Fuera de alcance

- Pasarela de pagos, reembolsos dentro del sistema y verificación bancaria automática.
- Subida de comprobantes.
- Registro público de organizadores, equipos, roles y permisos propios para personal de entrada. Quien ayuda en la entrada usa la cuenta de la persona organizadora y ve todo, incluidos los cobros.
- Cuentas para quien compra; envío de correos, SMS o mensajes; verificación del teléfono.
- Escaneo de códigos QR (posterior a la v1).
- Editor de planos o arrastrar y soltar; plantillas compartidas de espacios.
- Aprobación previa de apartados o puestos y formularios a la medida (solo hay una pregunta de nota por evento).
- Eventos que mezclen modalidades.
- Directorio público de eventos y subdominios.
- Registro de entradas sin conexión (el respaldo es el CSV de RN-30).
- Otros idiomas y aplicaciones nativas.

## Preguntas abiertas

- Datos personales: aviso de privacidad, cuánto tiempo se conservan y cómo se atiende una solicitud de borrado si nada se borra definitivamente (RN-31).
- Cancelación de un evento completo (por ejemplo, por baja venta): qué pasa con sus apartados y qué ve quien compró.
- Pagos con un monto distinto al del apartado (parciales o de más).
- Cambio de lugar en un apartado ya hecho.
- Recuperación de contraseña de una cuenta organizadora sin envío de correos.
- Protección contra apartados masivos con teléfonos inventados (por ejemplo, límite por conexión): RN-17 y RN-18 no la cubren porque el teléfono no se verifica.

Resuelta en el diseño: el proveedor de hosting es Render para la aplicación y Neon para la base (`docs/decisiones/0010-hosting-render-y-neon.md`).
