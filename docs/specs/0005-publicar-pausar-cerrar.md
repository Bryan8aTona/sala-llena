# Spec 0005: Publicar, pausar, reanudar y cerrar apartados  ·  Issue #16

## Objetivo
La persona organizadora decide cuándo se puede apartar: publica el evento cuando está completo, lo pausa y lo reanuda, y cierra los apartados en línea antes del inicio (RN-4, RN-5). Si publicar se rechaza, la respuesta dice qué falta. El servidor calcula si los apartados están abiertos, para que las pantallas (#17), la página pública (#24) y apartar (#25) usen la misma regla.

## Alcance
- Incluye:
  - Reglas en `dominio/eventos.py`: requisitos para publicar (RN-3, RN-4, RN-9), transiciones de estado, efecto de «cerrar» (RN-5), apertura de apartados y visibilidad pública (RN-4).
  - `POST /api/admin/eventos/{id}/publicar/`, `pausar/`, `reanudar/` y `cerrar/`, con sus casos en la prueba de aislamiento (RN-1, RNF-2).
  - Campo calculado `apartados_abiertos` en el evento (detalle, listado, edición y respuesta de las acciones).
  - Invariante: un evento publicado o pausado siempre cumple los requisitos para publicar. `PATCH` con `inicio: null` y `PUT` de lugares que deja la cuadrícula sin lugares se rechazan si el evento no está en borrador.
  - Mensajes en español, de tú (RNF-10). Contrato OpenAPI y tipos regenerados (ADR 0011).
  - Docs: `requerimientos.md` (RN-4, RN-5) y `arquitectura.md` (contrato de las acciones).
- Fuera de alcance:
  - La ruta pública `GET /api/publico/eventos/{slug}/` y su «no disponible» en borrador: #24, que ya tiene ese criterio. Aquí queda la regla `visible_al_publico` en el dominio con su prueba; el criterio del issue se cumple al cerrar #24 (se anota en el PR).
  - Pantallas y botones: #17. Apartar: #25. Ventas manuales en cualquier estado: #19.
  - Que pausar o cerrar no afecte apartados existentes: todavía no hay apartados. Aquí ninguna acción toca otra tabla que `Evento`; las pruebas con apartados reales van en #28 y #29 (ver «Pendiente para otros issues»).
  - Volver a borrador («despublicar»), historial de cambios de estado del evento (RN-31 no cubre eventos), cancelar un evento completo (#6).
  - Modelo de datos: no cambia. `estado` y `cierre_apartados` ya existen con sus CHECK; no hay migración.

## Diseño

### Decisiones de la entrevista
| Tema | Decisión | Por qué |
| --- | --- | --- |
| Enlace público | La regla va aquí (`visible_al_publico`, `apartados_abiertos`); la ruta, en #24 | #24 ya incluye el criterio; una ruta mínima aquí se rediseñaría allá |
| Invariante | Publicado o pausado siempre cumple los requisitos: se rechaza quitar el inicio o dejar la cuadrícula sin lugares | Un evento abierto nunca queda a medias, y reanudar no tiene nada que revisar |
| Acción repetida | Lleva al estado en que ya está: 200 sin cambios. Acción que no aplica: 409 con qué hacer | Un doble toque en el teléfono no muestra un error |
| Inicio en el pasado | Se puede publicar; los apartados quedan cerrados solos | Coherente con la spec 0002; sirve para registrar ventas o la entrada de un evento ya hecho |
| Respuesta del evento | Agrega `apartados_abiertos` (booleano con la hora del servidor) | Las pantallas no calculan reglas (arquitectura) ni dependen del reloj del teléfono (RNF-9) |
| Error al publicar | 400 con una clave por requisito: `inicio`, `lugares`, `datos_cobro`; todos los que falten juntos | Misma forma que los demás 400; `errores.ts` ya la entiende y #17 enlaza cada clave a su pantalla |
| Cerrar | Solo en publicado y pausado; si ya están cerrados por fecha, 200 sin cambios | En borrador el cierre se edita con la fecha; no se mueve un cierre que ya pasó |

### Contrato
Las cuatro acciones no reciben cuerpo (se ignora si llega), exigen sesión y CSRF, y responden el `Evento` completo.

| Método y ruta | Nombre | Respuestas |
| --- | --- | --- |
| `POST /api/admin/eventos/{id}/publicar/` | `admin-evento-publicar` | 200 `Evento` · 400 `ErrorPublicar` · 401 · 403 · 404 · 409 |
| `POST /api/admin/eventos/{id}/pausar/` | `admin-evento-pausar` | 200 `Evento` · 401 · 403 · 404 · 409 |
| `POST /api/admin/eventos/{id}/reanudar/` | `admin-evento-reanudar` | 200 `Evento` · 401 · 403 · 404 · 409 |
| `POST /api/admin/eventos/{id}/cerrar/` | `admin-evento-cerrar` | 200 `Evento` · 401 · 403 · 404 · 409 |

`GET`, `PUT`, `PATCH` y `DELETE` en esas rutas: 405. El 409 lleva `{"detail": "<mensaje>"}`. `ErrorPublicar`: `inicio`, `lugares` y `datos_cobro`, cada una opcional y con una lista de mensajes.

`Evento` (spec 0002) agrega `apartados_abiertos: boolean`, de solo lectura, en todas las rutas que lo devuelven (`GET`/`POST /eventos/`, `GET`/`PATCH /eventos/{id}/` y las cuatro acciones). Se calcula con un solo `ahora` por petición.

### Reglas (dominio)
| Función | Regla |
| --- | --- |
| `requisitos_para_publicar(inicio, modalidad, lugares_activos, tiene_datos_cobro) -> dict[str, str]` | Vacío si se puede publicar. `inicio` si es nulo; `lugares` si la modalidad es nula o si hay cero lugares activos (en numerada, RN-9; en general el cupo es ≥ 1); `datos_cobro` si la cuenta no los tiene (RN-3). Junta todos |
| `transicion(estado, accion) -> Estado` | `publicar`: borrador → publicado; publicado → publicado (sin cambios); pausado → 409. `pausar`: publicado → pausado; pausado → pausado; borrador → 409. `reanudar`: pausado → publicado; publicado → publicado; borrador → 409. Lanza `TransicionInvalida(mensaje)` |
| `cierre_al_cerrar(estado, inicio, cierre, ahora) -> datetime \| None` | Borrador → `TransicionInvalida`. Límite = `cierre` o, si es nulo, `inicio`. Si límite ≤ ahora → `None` (ya cerrados, sin cambios). Si no → `ahora` (queda < límite ≤ inicio, así que respeta el CHECK) |
| `apartados_abiertos(estado, inicio, cierre, ahora) -> bool` | `estado = publicado`, `inicio` no nulo y ahora < (`cierre` o `inicio`). En el instante exacto del cierre ya están cerrados, como `vence_en ≤ ahora` ya vencido (RN-20) |
| `visible_al_publico(estado) -> bool` | Falso solo en borrador (RN-4). En pausa la página se ve, con los apartados cerrados (#24) |
| `validar(config, estado)` (cambia) | Además de lo de la spec 0002: si `estado` no es borrador e `inicio` es nulo → error en `inicio` |

### Mensajes (RNF-10)
| Dónde | Caso | Mensaje |
| --- | --- | --- |
| 400 `inicio` | Publicar sin inicio | «Pon la fecha de inicio.» |
| 400 `lugares` | Publicar sin modalidad | «Configura los lugares del evento.» |
| 400 `lugares` | Publicar numerada sin lugares | «La cuadrícula no tiene lugares.» |
| 400 `datos_cobro` | Publicar sin datos de cobro | «Agrega tus datos de cobro.» |
| 409 | Pausar, reanudar o cerrar un borrador | «Publica el evento primero.» |
| 409 | Publicar un evento en pausa | «El evento está en pausa. Reanúdalo para abrir los apartados.» |
| 400 `inicio` en `PATCH` | Quitar el inicio de un evento publicado o pausado | «Un evento publicado necesita fecha de inicio.» |
| 400 `lugares` en `PUT` de lugares | Cuadrícula sin lugares en un evento publicado o pausado | «Un evento publicado necesita al menos un lugar.» (lista de mensajes, forma que `ErrorLugares` ya admite) |

Si a un `PATCH` le falta el inicio y además trae un cierre, ambos errores salen juntos (`inicio` y `cierre_apartados`).

### Archivos e interfaces
- `backend/sala_llena/dominio/eventos.py`: `Accion(StrEnum)` (`publicar`, `pausar`, `reanudar`); `TransicionInvalida(Exception)` con `mensaje`; `NoSePuedePublicar(Exception)` con `errores: dict[str, str]`; las funciones de la tabla de reglas; `validar` recibe `estado` (por defecto borrador, para que `crear_evento` no cambie) y las constantes de los mensajes.
- `backend/sala_llena/aplicacion/eventos.py`:
  - `publicar_evento(cuenta, evento_id) -> Evento`, `pausar_evento(...)`, `reanudar_evento(...)` y `cerrar_apartados(cuenta, evento_id, ahora) -> Evento`. Cada uno en `transaction.atomic` con `Evento.objects.de_cuenta(cuenta).select_for_update().get(pk=...)` (ADR 0004, ADR 0008); `EventoNoEncontrado` si no existe o es de otra cuenta.
  - Publicar desde borrador, ya con el bloqueo, cuenta `Lugar.objects.de_cuenta(cuenta).filter(evento=evento).activos()` y consulta `DatosCobro.objects.de_cuenta(cuenta).exists()`; si `requisitos_para_publicar` no está vacío, lanza `NoSePuedePublicar` sin escribir. Publicar lo ya publicado no consulta nada más.
  - Guardan solo lo que cambia (`update_fields=["estado"]` o `["cierre_apartados"]`); sin cambios, no escriben.
  - `editar_evento` pasa `evento.estado` a `validar`.
  - `apartados_abiertos(evento, ahora) -> bool`: envoltura del dominio para la API.
- `backend/sala_llena/aplicacion/lugares.py`: `configurar_lugares`, ya con el bloqueo, lanza `LugaresInvalidos({"lugares": [MENSAJE]})` si el evento no está en borrador y el pedido es numerado sin lugares. Ver con el bloqueo evita que un `PUT` y un «publicar» simultáneos dejen publicado un evento sin lugares.
- `backend/sala_llena/api/eventos.py`:
  - `EventoSerializer` agrega `apartados_abiertos` (`SerializerMethodField` tipado como `bool` para el esquema) que lee `self.context["ahora"]`; todas las vistas pasan `context={"ahora": timezone.now()}`.
  - `Conflicto(APIException)` con `status_code = 409`.
  - `ErrorPublicarSerializer`.
  - Una vista por acción (`VistaPublicar`, `VistaPausar`, `VistaReanudar`, `VistaCerrar`, solo `post`), o una base común con la acción como atributo. Traducen `EventoNoEncontrado` → `NotFound`, `TransicionInvalida` → `Conflicto(mensaje)` y `NoSePuedePublicar` → `ValidationError` por clave. `@extend_schema` con todas las respuestas y `request=None` (`--fail-on-warn`).
- `backend/sala_llena/api/urls.py`: las cuatro rutas bajo `admin/eventos/<int:pk>/`.
- `frontend/src/api/esquema.d.ts` y `openapi.yaml`: regenerados con `bash scripts/contrato`. Sin cambios de pantalla (#17).
- `docs/requerimientos.md`:
  - RN-4: publicar también exige al menos un lugar; publicado o pausado no puede quedarse sin inicio ni con la cuadrícula vacía; repetir una acción no cambia nada; un evento en pausa se reanuda, no se publica.
  - RN-5: «cerrar» solo con el evento publicado o en pausa; con los apartados ya cerrados por fecha no cambia nada.
- `docs/arquitectura.md`: en la fila de administración, las cuatro acciones con 400 y 409, y el campo `apartados_abiertos`.

### Pruebas (se escriben antes que el código y citan su regla)
- `backend/tests/dominio/test_eventos.py`:
  - RN-4, RN-3, RN-9: `requisitos_para_publicar` vacío con todo; cada falta por separado con su clave y mensaje; todas juntas; modalidad nula da «Configura los lugares…»; numerada con 0 lugares da «La cuadrícula no tiene lugares.»
  - RN-4: tabla completa de `transicion` (3 estados × 3 acciones): las 6 permitidas o repetidas y las 3 que lanzan, con su mensaje.
  - RN-5: `cierre_al_cerrar` en borrador lanza; cierre nulo e inicio futuro → ahora; cierre futuro → ahora; cierre pasado → `None`; inicio pasado sin cierre → `None`; límite igual a ahora → `None`.
  - RN-4, RN-5: `apartados_abiertos` falso en borrador y en pausa con fechas futuras; verdadero publicado antes del cierre; falso en el instante del cierre y después; cierre nulo usa el inicio; inicio nulo → falso.
  - RN-4: `visible_al_publico` falso solo en borrador.
  - RN-4: `validar` con estado publicado o pausado e inicio nulo → error en `inicio`; en borrador, válido.
- `backend/tests/aplicacion/test_eventos.py` (`django_db`):
  - RN-4: publicar un evento completo (general y numerada) → publicado. Cada falta (sin inicio, sin modalidad, numerada vacía, sin datos de cobro) → `NoSePuedePublicar` con sus claves y el estado sigue en borrador. Un lugar desactivado no cuenta.
  - RN-4: publicar con inicio en el pasado → publicado y `apartados_abiertos` falso.
  - RN-4: pausar y reanudar; repetir cada acción no cambia nada; las tres transiciones inválidas lanzan y no escriben.
  - RN-5: cerrar fija `cierre_apartados = ahora`; repetirlo no lo mueve; en borrador lanza; después del inicio no cambia nada. Tras cerrar, `editar_evento` con un cierre futuro ≤ inicio, o con `cierre_apartados: None`, vuelve a abrir (`apartados_abiertos` verdadero).
  - RN-4: `editar_evento` con `inicio: None` en publicado y pausado → `EventoInvalido` en `inicio` y nada cambia; en borrador sin cierre, válido.
  - RN-9: `configurar_lugares` numerada con `lugares=[]` en publicado o pausado → `LugaresInvalidos` y nada cambia; en borrador se guarda; cambiar a general en publicado se permite.
  - RN-1: cada acción con el id de un evento de otra cuenta → `EventoNoEncontrado`, el evento no cambia.
- `backend/tests/api/test_eventos.py`:
  - Cada acción: 200 con el `Evento`; publicar incompleto → 400 con `inicio`, `lugares` y `datos_cobro`; 409 con `detail` en los casos de la tabla; sin sesión 401; sin CSRF 403; id inexistente 404; `GET` 405.
  - `apartados_abiertos` aparece en listado, detalle, creación y edición; verdadero tras publicar con inicio futuro, falso tras cerrar, verdadero de nuevo tras `PATCH` con cierre futuro.
  - `PATCH` `inicio: null` en publicado → 400 en `inicio`.
- `backend/tests/api/test_lugares.py`: `PUT` numerado sin lugares en un evento publicado → 400 `{"lugares": ["Un evento publicado necesita al menos un lugar."]}`.
- `backend/tests/api/test_aislamiento.py`: las cuatro rutas en `AISLADAS`, tipo `detalle`, método `POST`, `estado = _guardado`. `crear` deja el evento de A en el estado donde la acción sí cambiaría algo si se colara: completo y en borrador con datos de cobro (publicar), publicado con inicio futuro (pausar y cerrar), pausado (reanudar).

## Casos borde
- Doble toque en «Publicar»: el segundo responde 200 con el mismo evento; no vuelve a revisar requisitos.
- Publicar con todo menos datos de cobro, y sin inicio: un solo 400 con `inicio` y `datos_cobro`.
- Una cuadrícula con lugares solo desactivados (todos quitados) cuenta como sin lugares.
- Entrada general siempre tiene al menos un lugar (cupo ≥ 1, RN-10): solo falla si la modalidad es nula.
- Publicar con inicio pasado: publicado, `apartados_abiertos` falso; mover el inicio a futuro con `PATCH` los abre.
- Cerrar después del inicio, o con el cierre ya pasado: 200 sin cambios (el cierre guardado no se mueve hacia adelante).
- Cerrar un evento en pausa fija el cierre; al reanudar, siguen cerrados hasta mover el cierre a futuro.
- Mover el cierre a futuro sin pasar del inicio, o ponerlo en `null`, reabre (RN-5); pasar del inicio sigue siendo 400 (spec 0002).
- Quitar el inicio de un evento publicado o pausado: 400, aunque no tenga cierre.
- Cambiar de numerada a general en un evento publicado sin apartados: se permite (RN-8 solo fija la modalidad desde el primer apartado o venta) y sigue cumpliendo los requisitos.
- Una acción y un `PATCH` o `PUT` de lugares simultáneos se ordenan por el bloqueo del evento; el segundo valida contra lo que dejó el primero.
- Id de otra cuenta: 404 igual que uno inexistente (RN-1).

## Pendiente para otros issues
- #17: botones según `estado` y `apartados_abiertos`; el 400 de publicar enlaza `inicio` al formulario, `lugares` al editor (#18) y `datos_cobro` a `/admin/datos-cobro`; el 409 se muestra con su `detail`.
- #24: `GET /api/publico/eventos/{slug}/` responde 404 «no disponible» si `visible_al_publico` es falso, y muestra si los apartados están cerrados con `apartados_abiertos`. Cumple el criterio «borrador = no disponible» de #16.
- #25: `apartar` revisa `apartados_abiertos` después de tomar el bloqueo del evento, con el mismo `ahora` que usa para vencer.
- #28 y #29: pruebas de que avisar, cancelar, confirmar y vencer funcionan con el evento en pausa y después del cierre (RN-4, RN-5).
- #22: duplicar no copia `estado` (nace borrador) ni `cierre_apartados` (es una fecha, RN-6).

## Verificación de punta a punta
1. `bash scripts/check` en verde (incluye `scripts/contrato --verificar`, pytest, mypy y el resto de compuertas).
2. A mano, con `docker compose up`, la sesión de la spec 0002 (`$J`, `$T`) y un evento suyo `<id>` en borrador, sin inicio ni lugares, con la cuenta sin datos de cobro:
   ```bash
   accion() { curl -s -c $J -b $J -X POST -H "X-CSRFToken: $T" -w "\n%{http_code}\n" \
     localhost:8000/api/admin/eventos/<id>/$1/; }
   accion pausar
   # 409: «Publica el evento primero.»
   accion publicar
   # 400: inicio «Pon la fecha de inicio.», lugares «Configura los lugares del evento.», datos_cobro «Agrega tus datos de cobro.»
   curl -s -c $J -b $J -X PATCH -H "X-CSRFToken: $T" -H "Content-Type: application/json" \
     -d '{"inicio":"2027-03-15T20:00"}' localhost:8000/api/admin/eventos/<id>/
   curl -s -c $J -b $J -X PUT -H "X-CSRFToken: $T" -H "Content-Type: application/json" \
     -d '{"modalidad":"general","cupo":80}' localhost:8000/api/admin/eventos/<id>/lugares/
   curl -s -c $J -b $J -X PUT -H "X-CSRFToken: $T" -H "Content-Type: application/json" \
     -d '{"banco":"BBVA","titular":"Ana","cuenta_o_clabe":"032180000118359719","instrucciones":""}' \
     localhost:8000/api/admin/datos-cobro/
   accion publicar
   # 200: estado "publicado", apartados_abiertos true
   accion publicar
   # 200: igual, sin cambios
   accion pausar      # 200: "pausado", apartados_abiertos false
   accion publicar
   # 409: «El evento está en pausa. Reanúdalo para abrir los apartados.»
   accion reanudar    # 200: "publicado", apartados_abiertos true
   accion cerrar
   # 200: cierre_apartados = ahora (con -06:00), apartados_abiertos false
   curl -s -c $J -b $J -X PATCH -H "X-CSRFToken: $T" -H "Content-Type: application/json" \
     -d '{"cierre_apartados":"2027-03-15T18:00"}' localhost:8000/api/admin/eventos/<id>/
   # 200: apartados_abiertos true (reabiertos)
   curl -s -c $J -b $J -X PATCH -H "X-CSRFToken: $T" -H "Content-Type: application/json" \
     -d '{"inicio":null,"cierre_apartados":null}' localhost:8000/api/admin/eventos/<id>/
   # 400: inicio «Un evento publicado necesita fecha de inicio.»
   curl -s -c $J -b $J -X PUT -H "X-CSRFToken: $T" -H "Content-Type: application/json" \
     -d '{"modalidad":"numerada","filas":2,"columnas":2,"lugares":[]}' \
     localhost:8000/api/admin/eventos/<id>/lugares/
   # 400: lugares «Un evento publicado necesita al menos un lugar.»
   ```
3. Aislamiento a mano con la segunda cuenta de la spec 0002 (`$K`, `$T2`):
   ```bash
   curl -s -c $K -b $K -X POST -H "X-CSRFToken: $T2" -w "\n%{http_code}\n" \
     localhost:8000/api/admin/eventos/<id>/pausar/      # 404; con $J, el evento sigue "publicado"
   ```
4. Evidencia: guardar en `.evidencia/16/` la salida literal completa de los `curl` de los pasos 2 y 3, y listar esa ruta en el PR (cuyo cuerpo lleva solo un resumen). `.evidencia/` está en `.gitignore`: la ruta es local y no viaja en el PR.
5. «Borrador = no disponible» en el enlace público y los efectos sobre apartados existentes no se pueden probar a mano hasta #24, #25, #28 y #29; aquí los cubren las pruebas de dominio.

## Progreso (solo si dura varias sesiones)
