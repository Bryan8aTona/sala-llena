---
name: arranque
description: Arranque de un proyecto nuevo en cinco fases (0 brief, 1 requerimientos, 2 diseño, 3 andamiaje y harness, 4 backlog). Usar solo cuando el usuario escriba /arranque con el número de fase.
argument-hint: "[0-4]"
disable-model-invocation: true
model: opus
effort: high
---
Ejecuta la fase **$ARGUMENTS** del arranque. Si no hay número, pregunta cuál.
Haz solo esa fase. Al terminar, di qué sigue y recuerda escribir `/clear`.

Reglas para todas las fases:
- Pregunta con AskUserQuestion: opción múltiple, máximo 4 preguntas por ronda, tu recomendación marcada.
- No inventes decisiones de producto: pregunta. Lo que quede sin decidir va a "Preguntas abiertas".
- Nada personal del usuario en archivos, commits, issues ni PRs.
- Commits en Conventional Commits. Nunca push a `main` ni merge.

## Fase 0: brief

1. Verifica `git --version`, `gh auth status` y que estás en la raíz del repo. Si falta algo, detente y di cómo instalarlo.
2. `git switch -c docs/arranque` (o `git switch docs/arranque` si ya existe).
3. Entrevista al usuario por rondas hasta llenar `docs/brief.md`: objetivo, usuario final, alcance mínimo, fuera de alcance, fecha objetivo y la tabla "Decisiones base" completa (dónde vive y quién lo mantiene, stack, entornos, dispositivos, compuertas, assets, tono, irreversibles, licencia).
4. Muestra un resumen del brief y espera aprobación.
5. Commit: `docs: brief del proyecto`.

## Fase 1: requerimientos

1. Lee `docs/brief.md`.
2. Redacta `docs/requerimientos.md`: reglas de negocio `RN-n` y requisitos no funcionales `RNF-n`, cada una verificable con una prueba, con sus casos borde, y la sección "Fuera de alcance" alineada con el brief.
3. Pregunta lo ambiguo; no rellenes huecos con suposiciones.
4. Espera aprobación. Commit: `docs: requerimientos`.

## Fase 2: diseño técnico

1. Si no estás en modo plan, pide al usuario que lo active (Shift+Tab) y espera.
2. Lee el brief y los requerimientos. Presenta el plan: capas, módulos, flujo de datos, modelo de datos, carpetas y las decisiones principales con al menos una alternativa descartada cada una.
3. La lógica de negocio va en su propia capa, separada de la interfaz y de los datos.
4. Tras la aprobación, escribe `docs/arquitectura.md` (con un diagrama Mermaid), `docs/modelo-datos.md` y una ADR por decisión en `docs/decisiones/` desde `0000-plantilla.md`.
5. Commit, `git push -u origin docs/arranque` y PR "docs: brief, requerimientos y diseño" con `gh pr create --body-file`. No hagas merge.

## Fase 3: andamiaje y harness

1. `git switch main && git pull`, luego `git switch -c chore/harness`.
2. Inicializa el proyecto con las herramientas del stack del brief. Si hace falta instalar algo en la máquina (lenguaje, Docker), da el comando exacto y espera a que el usuario diga "listo".
3. Llena `GATES` en `scripts/check` con formato, lint, tipos (si aplica), pruebas y build. Agrega una prueba trivial que pase.
4. Guardia de entornos: el código de pruebas aborta si detecta el entorno real, con su propia prueba. Crea `.env.example` sin valores secretos.
5. CI: en `.github/workflows/ci.yml`, prepara el stack antes de `bash scripts/check`.
6. Harness del stack:
   - En `.claude/settings.json`, agrega a `deny` el comando de despliegue del proveedor.
   - Agrega un hook `PostToolUse` (matcher `Edit|Write`) que formatee el archivo editado, sin depender de `jq`.
   - Si una convención aplica solo a una carpeta, créala en `.claude/rules/` con `paths:`.
7. Si el brief eligió una licencia, crea `LICENSE` con su texto oficial y el año y titular que diga el brief.
8. Corre `/run-skill-generator`. Muestra al usuario las skills que propone y conserva solo las que él apruebe.
9. Propón `AGENTS.md` en sus seis áreas (Comandos, Pruebas, Estructura, Estilo, Flujo de Git, Límites) más Trampas técnicas. Quita todo lo que se deduce del código. Muéstralo y pide al usuario que lo recorte; la meta es unas 80 líneas. Completa también `README.md`.
10. Lee `docs/catalogo.md` y aplica los cinco filtros con el brief, los requerimientos y los manifiestos. Presenta una tabla (módulo, señal, costo, qué pasa si no se activa) y pregunta con opción múltiple. Por cada módulo aprobado, da el comando de instalación que indica el catálogo para que el usuario lo corra en otra terminal; no lo instales tú. Cuando diga "listo", confirma que `.claude/settings.json` lo tiene en `enabledPlugins`.
11. Demostración: muestra la salida de `bash scripts/check` en verde; mete a propósito un error de lint, muestra la salida en rojo y reviértelo.
12. Commit, push y PR "chore: andamiaje y harness". Corre `gh pr checks --watch` y reporta el resultado. No hagas merge.
13. Recuerda al usuario: tras el merge, `/exit` y `claude` para cargar el hook nuevo y los módulos.

## Fase 4: backlog

1. Lee los requerimientos y la arquitectura.
2. Propón el backlog en la conversación, sin crear nada: un issue por cambio observable, con tamaño (S, M o L), criterios de aceptación verificables y las reglas `RN-n` que toca; un issue de discusión por cada decisión de producto abierta; en orden de dependencias. El primero debe ser un S.
3. Tras la aprobación, crea las etiquetas si no existen:
   `gh label create "tamaño: S" --color 0E8A16`, `gh label create "tamaño: M" --color FBCA04`, `gh label create "tamaño: L" --color D93F0B`, `gh label create "discusión" --color 5319E7`.
4. Crea los issues con `gh issue create --body-file` usando las plantillas de `.github/ISSUE_TEMPLATE/`.
5. Muestra `gh issue list` y di cuál es el primer issue S para probar el ciclo con `/issue N`.
