# Modelo de datos

Fuente: `docs/requerimientos.md`. Las decisiones de modelado están en `docs/decisiones/` (sobre todo 0003 a 0006 y 0009).

Convenciones:

- Llaves primarias `id` enteras (`BigAutoField`).
- Montos en `DecimalField(max_digits=10, decimal_places=2)`, nunca de punto flotante (RNF-8).
- Fechas en `DateTimeField` con zona horaria, guardadas en UTC (RNF-9).
- Todas las llaves foráneas usan `on_delete=PROTECT`, porque nada se borra definitivamente (RN-31).
- «CHECK» es una restricción en la base. «Dominio» es una regla que valida `dominio/` antes de escribir.

## Entidades

### Cuenta
Usuario propio de Django (`AbstractUser`) desde la primera migración ([ADR 0007](decisiones/0007-sesion-de-django-y-cuenta-propia.md)).

| Campo | Tipo | Reglas |
| --- | --- | --- |
| `username` | texto, único | Se crea solo con `crear_cuenta`; si el usuario ya existe, falla sin modificarlo (RN-2) |
| `password` | hash de Django | — |
| `nombre` | texto ≤ 120 | Nombre visible de la persona organizadora |

### DatosCobro
| Campo | Tipo | Reglas |
| --- | --- | --- |
| `cuenta` | 1:1 → Cuenta, único | Uno por cuenta (RN-3) |
| `banco` | texto ≤ 80 | Obligatorio |
| `titular` | texto ≤ 120 | Obligatorio |
| `cuenta_o_clabe` | texto ≤ 18 | Obligatorio; solo dígitos: 10 u 11 (cuenta), 16 (tarjeta) o 18 (CLABE) |
| `instrucciones` | texto ≤ 500 | Opcional |

Restricciones: CHECK `banco` y `titular` no vacíos; CHECK `cuenta_o_clabe` con la forma `^([0-9]{10,11}|[0-9]{16}|[0-9]{18})$`. Los dígitos verificadores (CLABE y Luhn) solo los revisa el dominio.

Si la cuenta no tiene datos de cobro, ningún evento se puede publicar (RN-3, RN-4). Cambiarlos no altera los apartados, que guardan su copia.

### Evento
| Campo | Tipo | Reglas |
| --- | --- | --- |
| `cuenta` | FK → Cuenta | Alcance de todas las consultas de administración (RN-1) |
| `nombre` | texto ≤ 120 | Obligatorio |
| `descripcion` | texto ≤ 1000 | Opcional; se muestra en la página pública |
| `slug_publico` | texto ≤ 47, único | Ver «Slug público»; fijo desde que se crea |
| `estado` | `borrador` · `publicado` · `pausado` | Empieza en `borrador` (RN-4). CHECK: uno de los tres valores |
| `modalidad` | `numerada` · `general`, nulo | Nulo hasta configurarse; queda fija desde el primer apartado o venta (RN-8, Dominio) |
| `inicio` | fecha y hora, nulo | Obligatorio para publicar (RN-4) |
| `cierre_apartados` | fecha y hora, nulo | Nulo = `inicio`. CHECK: nulo, o `inicio` no nulo y `cierre_apartados ≤ inicio` (RN-5). Cerrar antes = guardar ahora |
| `precio_base` | monto | Obligatorio al crear. CHECK ≥ 0 (RN-12) |
| `max_por_apartado` | entero, 6 | CHECK entre 1 y 100 (RN-15) |
| `vigencia_horas` | entero, 24 | CHECK entre 1 y 720 (RN-20) |
| `prorroga_horas` | entero, 48 | CHECK entre 1 y 720 (RN-21) |
| `pregunta_nota` | texto ≤ 200 | Vacío = el formulario no pide nota (RN-13) |
| `filas`, `columnas` | entero, nulo | Solo en numerada. CHECK: `modalidad = numerada` si y solo si ambos son no nulos y están entre 1 y 50 (RN-9) |
| `creado_en` | fecha y hora | — |

Los apartados en línea están abiertos solo si `estado = publicado` y ahora < `cierre_apartados` (o `inicio` si es nulo) (RN-4, RN-5, Dominio). El cupo de entrada general no se guarda: es el número de lugares activos (RN-10).

### Lugar
| Campo | Tipo | Reglas |
| --- | --- | --- |
| `evento` | FK → Evento | — |
| `etiqueta` | texto ≤ 20 | No vacía después de quitar espacios (RN-9) |
| `etiqueta_normalizada` | texto ≤ 60 | `casefold` y sin espacios al inicio ni al final. Más ancha que `etiqueta`: `casefold` puede alargar («ß» → «ss») |
| `fila`, `columna` | entero ≥ 0, nulo | Nulos en entrada general. Dominio: dentro de `filas × columnas` |
| `precio` | monto, nulo | Nulo = `precio_base`. CHECK ≥ 0 (RN-12) |
| `activo` | booleano | Quitar un lugar libre = `activo = false` (RN-11) |

- Único parcial (`evento`, `etiqueta_normalizada`) si `activo` (RN-9).
- Único parcial (`evento`, `fila`, `columna`) si `activo` y `fila` no es nula: dos lugares no comparten celda.
- Un pasillo es una celda sin lugar.
- En entrada general se crean N lugares con etiquetas internas «1…N» que quien compra no ve ([ADR 0005](decisiones/0005-lugares-como-filas-en-ambas-modalidades.md)).
- Dominio (RN-11): no se desactiva, ni cambia de etiqueta o celda, un lugar ocupado; el cupo no baja de los ocupados.
- Cupo (RN-10): subirlo crea los números libres más bajos; bajarlo desactiva los libres de número más alto.
- Al configurar, los lugares que cambian de etiqueta o celda se desactivan y se reactivan ya actualizados, en una sola transacción: los índices únicos parciales no admiten verificación diferida y así dos lugares pueden intercambiarse. Quitar o cambiar de modalidad desactiva, nunca borra.
- La ocupación sale de `datos/ocupacion.py` (`ocupacion_de`): las asignaciones que ocupan según el estado efectivo, y si el evento tiene algún apartado en cualquier estado (RN-8).

### Apartado
Una sola entidad para los apartados en línea y las ventas manuales ([ADR 0006](decisiones/0006-apartados-y-ventas-en-una-entidad.md)).

| Campo | Tipo | Reglas |
| --- | --- | --- |
| `evento` | FK → Evento | — |
| `tipo` | `transferencia` · `efectivo` · `cortesia` | `transferencia` = en línea; las otras dos son ventas manuales (RN-26) |
| `referencia` | texto de 6, única | En todos los tipos. Ver «Referencia» (RN-19) |
| `token_privado` | texto, único, nulo | ≥ 128 bits (`secrets.token_urlsafe(32)`). Solo en `transferencia` (RN-19, RNF-6) |
| `nombre` | texto ≤ 120 | Obligatorio (RN-13, RN-26) |
| `nombre_normalizado` | texto ≤ 360 | `dominio.normalizar_texto(nombre)` (RN-29). Más ancha que `nombre`: `casefold` y la descomposición pueden alargar |
| `telefono` | texto de 10, nulo | Normalizado (RN-16). Obligatorio en `transferencia`, opcional en ventas |
| `nota` | texto ≤ 500 | Opcional (RN-13) |
| `estado` | `pendiente` · `avisado` · `pagado` · `vencido` · `cancelado` | Transiciones del glosario de requerimientos (Dominio) |
| `creado_en` | fecha y hora | — |
| `vence_en` | fecha y hora, nulo | Nunca después de `inicio` (RN-20, RN-21, RN-23) |
| `avisado_en` | fecha y hora, nulo | Se fija con «Ya transferí» y no se borra nunca (RN-21, RN-23) |
| `pagado_en` | fecha y hora, nulo | Al confirmar el pago o registrar la venta |
| `cancelado_por` | `organizadora` · `comprador`, nulo | Necesario para RN-18 |
| `datos_cobro` | JSON | Copia de DatosCobro al crear (RN-3); vacío en ventas manuales |
| `clave_intento` | UUID, nulo | La manda quien registra una venta manual: repetir el envío no crea otra (RN-26). Nulo en los apartados en línea |

Restricciones:

- CHECK: `tipo`, `estado` y `cancelado_por` en sus valores; `nombre` no vacío; `telefono` nulo o `^[0-9]{10}$`.
- Únicos: `referencia` (en toda la base), `token_privado` y (`evento`, `clave_intento`).
- CHECK: `token_privado` no nulo ⇔ `tipo = transferencia`.
- CHECK: `telefono` no nulo si `tipo = transferencia`.
- CHECK: `vence_en` no nulo si `estado` ∈ {`pendiente`, `avisado`}.
- CHECK: si `tipo` ∈ {`efectivo`, `cortesia`}, `estado` ∈ {`pagado`, `cancelado`}. Las ventas nacen `pagado`; anularlas es pasarlas a `cancelado` (RN-26).
- CHECK: `cancelado_por` no nulo ⇔ `estado = cancelado`.
- Índice (no único) (`evento`, `telefono`) para RN-17, RN-18 y la búsqueda.
- La ruta pública por token además filtra `tipo = transferencia`.

Reglas que no son restricciones de la base:

- **Un apartado sin pagar por teléfono (RN-17)** se valida en `aplicacion.apartar()` bajo el bloqueo del evento y después de `vencer_pendientes`. No hay índice único: rompería RN-23. Si un teléfono deja vencer A, aparta B en línea y la organizadora reactiva A, quedan dos sin pagar, y eso es válido porque la regla no aplica a la organizadora.
- **Límite de intentos (RN-18):** cuenta los apartados `transferencia` del teléfono en el evento con `estado = vencido`, o con `estado = cancelado` y `cancelado_por = comprador`. Uno reactivado o pagado deja de contar porque cambió de estado.
- **Prórroga única (RN-21, RN-23):** puede avisar ⇔ `estado = pendiente` y `avisado_en` nulo. Reactivar conserva `avisado_en`, así que un apartado que ya usó su prórroga no vuelve a avisar.
- **Vencimientos:** al crear, `vence_en = min(creado_en + vigencia, inicio)`. Al avisar, `min(max(vence_en, avisado_en + prórroga), inicio)`. Al reactivar, `min(ahora + vigencia, inicio)`.
- **Total:** no se guarda; es la suma de `precio` de sus asignaciones (RN-12).

### Asignacion
Un lugar dentro de un apartado.

| Campo | Tipo | Reglas |
| --- | --- | --- |
| `apartado` | FK → Apartado | Al menos una por apartado (Dominio) |
| `lugar` | FK → Lugar | Del mismo evento que el apartado (Dominio) |
| `precio` | monto | Copia del precio vigente al crear; $0 en cortesía (RN-12, RN-26) |
| `activa` | booleano | `true` mientras el apartado ocupa el lugar |
| `llegada_en` | fecha y hora, nulo | Llegada registrada (RN-28); deshacer la pone en nulo y queda en el historial |

- **Único parcial (`lugar`) si `activa`** (RN-14, [ADR 0004](decisiones/0004-concurrencia-con-bloqueo-por-evento.md)).
- CHECK: `precio` ≥ 0.
- Vencer o cancelar pone `activa = false`; reactivar o confirmar un vencido (RN-23, RN-25) la vuelve `true` si el lugar sigue libre.
- Dominio (RN-28): solo se registra la llegada en asignaciones activas de apartados `pagado`.

### Gasto
| Campo | Tipo | Reglas |
| --- | --- | --- |
| `evento` | FK → Evento | — |
| `concepto` | texto ≤ 120 | Obligatorio; CHECK no vacío (RN-7) |
| `monto` | monto | CHECK > 0 (RN-7) |
| `anulado` | booleano | Un gasto anulado no suma (RN-7). No se borra (RN-31) |
| `clave_intento` | UUID, nulo | La manda quien agrega un gasto: repetir el envío no crea otro (RN-7). Nulo en los copiados al duplicar |

- Único (`evento`, `clave_intento`).
- No lleva fecha: la hora de cada cambio está en el historial.

### RegistroHistorial
Tabla de solo agregar ([ADR 0009](decisiones/0009-historial-de-solo-agregar.md)).

| Campo | Tipo | Reglas |
| --- | --- | --- |
| `cuenta` | FK → Cuenta | Para el aislamiento (RN-1) |
| `evento` | FK → Evento | — |
| `entidad` | `apartado` · `asignacion` · `gasto` | — |
| `entidad_id` | entero | — |
| `accion` | texto | Por ejemplo `creado`, `avisado`, `pagado`, `vencido`, `cancelado`, `reactivado`, `editado`, `anulado`, `llegada_registrada`, `llegada_deshecha` |
| `actor` | `organizadora` · `comprador` · `sistema` | RN-31 |
| `datos` | JSON | Valores relevantes del cambio (por ejemplo, el monto anterior de un gasto) |
| `ocurrido_en` | fecha y hora | En un vencimiento, la hora de `vence_en`, no la de la materialización |

- Índice (`evento`, `ocurrido_en`).
- CHECK: `entidad` y `actor` en sus valores.
- `datos` no lleva nombres ni teléfonos: el historial no se edita. En una venta guarda `tipo`, `total` (texto) y las etiquetas de sus `lugares` o la `cantidad`; en un vencimiento, `estado_anterior`. En un gasto guarda `concepto` y `monto` (texto con dos cifras) y, al editar, `anterior` y `nuevo` de lo que cambió: un nombre escrito en un concepto queda ahí de forma permanente.
- La aplicación solo inserta; no hay ruta ni caso de uso que lo edite o borre (RN-31).

## Valores generados

### Referencia
6 caracteres en mayúsculas del alfabeto `23456789ABCDEFGHJKMNPQRSTUVWXYZ` (31 símbolos, sin 0/O, 1/I/L), generados con `secrets`. Es única en toda la base; si choca, se genera otra. Se muestra como `K7Q-4RT` y se busca sin guion ni distinción de mayúsculas (RN-19, RN-29). Conocerla no da acceso al enlace privado.

### Slug público
- `dominio/slug.py` (Python puro, sin `slugify` de Django): descomposición NFKD, se quitan las marcas diacríticas y todo lo que no es ASCII, minúsculas, y todo lo que no sea letra o número (incluido `_`) se vuelve un guion, sin repetidos ni en los extremos («Función de marzo» → `funcion-de-marzo`; «¡Ñandú & Café!» → `nandu-cafe`).
- Se recorta a 40 caracteres en el último guion completo; una sola palabra larga se corta en 40.
- Se agrega `-` y 6 caracteres del alfabeto de la referencia en minúsculas. Ejemplo: `funcion-de-marzo-k7q4rt`.
- Si el nombre no deja ningún carácter, el slug es solo el código.
- Máximo 47 caracteres, único (si choca, se genera otro código) y fijo: cambiar el nombre no lo cambia. El duplicado de un evento recibe uno nuevo (RN-6).

### Texto normalizado para búsqueda
`dominio.normalizar_texto()`: descomposición NFD, quitar marcas diacríticas, `casefold` y colapsar espacios. La búsqueda por nombre es `nombre_normalizado LIKE %consulta_normalizada%` dentro del evento (RN-29). Consecuencia aceptada: al buscar, la «ñ» cuenta como «n» («pena» encuentra «Peña»).

## Estado efectivo y lugar ocupado

Un lugar está ocupado al instante *t* si tiene una asignación `activa` y su apartado no es `pendiente` ni `avisado` con `vence_en` ≤ *t*. Así un apartado vencido libera sus lugares en el instante en que vence, aunque nadie lo haya materializado (RN-20, [ADR 0003](decisiones/0003-vencimiento-perezoso.md)).

## Relaciones

```mermaid
erDiagram
  CUENTA ||--o| DATOS_COBRO : tiene
  CUENTA ||--o{ EVENTO : organiza
  EVENTO ||--o{ LUGAR : contiene
  EVENTO ||--o{ APARTADO : recibe
  EVENTO ||--o{ GASTO : registra
  APARTADO ||--|{ ASIGNACION : ocupa
  LUGAR ||--o{ ASIGNACION : "se asigna en"
  CUENTA ||--o{ REGISTRO_HISTORIAL : audita
  EVENTO ||--o{ REGISTRO_HISTORIAL : "historial de"
```

- Un lugar puede tener muchas asignaciones a lo largo del tiempo, pero solo una activa.
- Duplicar un evento (RN-6) copia su configuración, sus lugares activos y sus gastos vigentes en filas nuevas. No copia apartados, asignaciones, historial, fechas ni slug. Cada gasto copiado lleva su propio registro `creado` en el historial del duplicado (RN-31).

## Migraciones

- Migraciones de Django en `backend/sala_llena/migrations/`, una por cambio de esquema, revisadas en el mismo PR que el código.
- Una migración ya fusionada en `main` no se edita; se corrige con otra nueva.
- Las restricciones CHECK e índices parciales se declaran en `Meta.constraints` para que vivan en las migraciones.
- Migrar producción lo hace solo el dueño del repositorio, a mano y tras un respaldo ([ADR 0010](decisiones/0010-hosting-render-y-neon.md)).
