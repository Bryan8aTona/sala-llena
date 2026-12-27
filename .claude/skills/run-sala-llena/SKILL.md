---
name: run-sala-llena
description: Levantar, correr y manejar la app Sala llena (Django + React) en local, tomar capturas a 360, 768 y 1280 px, llenar formularios y comprobar un cambio en la app real. Usar cuando pidan correr, arrancar, probar a mano o capturar pantalla.
---

# Correr Sala llena

PostgreSQL, Django y Vite corren con `docker compose`; la interfaz se maneja con `driver.mjs`, que abre Edge o Chrome sin ventana. Rutas relativas a la raíz del repo. Verificado en Windows 11 con Git Bash.

Requisitos: Docker Desktop abierto, Node 24 o posterior, y Edge o Chrome (otra ruta: `BROWSER_BIN`). El driver no instala nada.

## Levantar

```bash
docker compose up -d
timeout 180 bash -c 'until [ "$(curl -s -o /dev/null -w "%{http_code}" http://localhost:5173/api/admin/sesion/)" = 401 ]; do sleep 2; done' && echo listo
```

## Manejar

```bash
node .claude/skills/run-sala-llena/driver.mjs <<'EOF'
nav /
wait Sala llena
text h1
noscroll
ss inicio-360
viewport 768 1024
noscroll
ss inicio-768
viewport 1280 800
noscroll
ss inicio-1280
errors
EOF
```

El driver imprime la ruta de cada captura (por defecto, `sala-llena-shots/` en la carpeta temporal; otra: `SHOTS`). **Abre las capturas**: que el comando termine en 0 no dice cómo se ve la pantalla. Empieza en 360 × 800 y se detiene con código 1 en el primer comando que falle.

| Comando | Qué hace |
| --- | --- |
| `viewport <ancho> [alto]` | Cambia el tamaño de pantalla |
| `nav <ruta>` | Abre una ruta de la app (o una URL completa) |
| `wait <texto>` | Espera hasta 15 s a que el texto sea visible |
| `fill <selector> \| <valor>` | Escribe en un campo y avisa a React |
| `click <selector>` | Clic en el primer elemento que coincida (selector CSS) |
| `text [selector]` | Imprime el texto visible |
| `eval <js>` | Evalúa una expresión e imprime el resultado |
| `noscroll` | Falla si hay desplazamiento horizontal (RNF-4) |
| `ss <nombre>` | Guarda una captura |
| `errors` | Falla si hubo excepciones o `console.error` |
| `retener <método> <ruta>` | Retiene desde ahora las respuestas de ese método y ruta (sin la consulta `?…`; `*` vale por un segmento) |
| `soltar <método> <ruta>` | Espera hasta 15 s una respuesta retenida (falla si no llega), la entrega y deja de retener |
| `soltar <método> <ruta> perdida` | Igual, pero la pantalla recibe un 502 aunque el servidor ya procesó la petición |

### A medio guardado

`retener` va antes del clic que envía, con la misma ruta en `soltar`:

```
retener PUT /api/admin/datos-cobro/
click button[type=submit]
ss guardando
soltar PUT /api/admin/datos-cobro/
wait Guardamos tus datos de cobro.
errors
```

`soltar` no espera a que la pantalla reaccione: pon un `wait` del resultado antes de `ss` o `errors`.

`nav` carga la página de nuevo: lo retenido hasta ahí se descarta y `soltar` falla si no llega otra respuesta. Para cambiar de pantalla sin perderlo, haz clic en un enlace de la app. El 502 de `perdida` no cuenta para `errors`: comprueba lo que muestra la pantalla. Úsalo con guardados: una lectura la reintenta la app y el reintento ya no se retiene. La página misma (lo que pide `nav`) no se puede retener.

## Sin interfaz

Para ejercitar código del backend dentro del contenedor:

```bash
docker compose exec -T web uv run python manage.py shell -c "from django.conf import settings; print(settings.TIME_ZONE, settings.DATABASES['default']['HOST'])"
```

## Pruebas y cierre

```bash
bash scripts/check
docker compose stop
```

`stop` conserva los datos locales. No uses `down -v`: borra la base y es decisión del dueño.

## Trampas

- Iniciar sesión tiene límite: **5 por minuto y 20 por hora por IP**, y los inicios correctos también cuentan. Inicia sesión una vez por guion. Si aparece el 429, `docker compose restart web` reinicia el contador (está en memoria).

- El driver se colgó una vez en `nav /` justo después de `up`; no se pudo reproducir. Ahora cada llamada al navegador vence a los 30 s y el error nombra la llamada: vuelve a correr el comando. Si se repite, anota cuál fue.

- Tras `up`, Vite responde antes que Django: `/api/admin/sesion/` da **502** mientras el contenedor `web` instala dependencias y migra, y **401** (sin sesión) cuando Django ya está listo. El bucle de arriba espera ese 401 y no usa `-f`, que también falla con 401. Si no sale, `docker compose logs --tail 30 web`.
- `docker compose up` aplica las migraciones a la base local en cada arranque.
- CSS Modules genera nombres de clase cambiantes: selecciona por etiqueta, `name`, `type` o `aria-label`.
- Con `curl` en Git Bash, un cuerpo con acentos escrito en la línea de comandos llega en otra codificación y la API responde 400 «No pudimos leer los datos enviados.». Manda los cuerpos con acentos desde un archivo UTF-8: `curl --data-binary @cuerpo.json`.
- `wait` se cumple con cualquier texto visible, también con el de la pantalla que todavía no se va. Al cambiar de pantalla, espera un texto que solo exista en la de destino: al volver del detalle de un evento a la lista, `wait Duplicar` y no `wait <nombre del evento>`, que también es el título del detalle.
