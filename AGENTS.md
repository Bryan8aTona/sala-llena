# [Proyecto]
[Qué es en 2 frases. Usuario final.]

<!-- Plantilla de taller. /arranque 3 la completa y tú la recortas a unas 80 líneas.
     Borra este comentario al terminar. -->

## Comandos
- Verificar todo: `bash scripts/check`
- Desarrollo: [comando]
- Pruebas de un archivo: [comando]

## Pruebas
- [Framework y dónde viven las pruebas]
- Cada regla de negocio tiene prueba; se escribe antes que el código.
- Las pruebas nunca tocan el entorno real: [cómo se aísla y qué guardia lo impide].

## Estructura
- [Capas y dónde vive la lógica de negocio, en 3–5 líneas]
- Fuente de verdad: `docs/requerimientos.md` (reglas con ID). Decisiones: `docs/decisiones/`. Specs: `docs/specs/`.

## Estilo
- [Solo lo que el formateador y el lint no cubren; un ejemplo corto vale más que una descripción]

## Flujo de Git
- issue → rama `<tipo>/<número>-<slug>` → PR con "Closes #N" → CI verde → merge del dueño.
- Conventional Commits en [idioma]; cuerpo con qué y por qué.

## Límites
- Siempre: correr `bash scripts/check` antes de dar algo por terminado; en issues, PRs y commits hablar del producto, nunca de la persona.
- Preguntar antes: agregar una dependencia; cambiar el modelo de datos o una regla de negocio; tocar la CI o `.claude/`.
- Nunca: push a `main`, merge de un PR, desplegar, leer o editar `.env`, borrar datos. Para lo irreversible, da el comando exacto y deja que lo ejecute el dueño.

## Trampas técnicas
- [Solo lo que no se pudo convertir en prueba o lint, con su porqué]
