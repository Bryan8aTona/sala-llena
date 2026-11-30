---
name: spec
description: Escribe la spec de un issue de tamaño L entrevistando al usuario. Usar solo cuando el usuario escriba /spec con el número de issue.
argument-hint: "[número de issue]"
disable-model-invocation: true
model: opus
effort: high
---
Escribe la spec del issue **#$ARGUMENTS**. No escribas código de producto en esta sesión.

1. **Contexto.** Lee el issue (`gh issue view $ARGUMENTS`), `docs/requerimientos.md`, `docs/arquitectura.md` y las ADR relacionadas. Explora solo el código necesario para entender qué cambia; si la exploración es amplia, delégala a un subagente.
2. **Rama.** `git switch main && git pull`, luego `git switch -c <tipo>/$ARGUMENTS-<slug>` (tipo de Conventional Commits según el issue: `feat`, `fix`, `refactor`…). La spec y la implementación viven en la misma rama y salen en un solo PR.
3. **Entrevista.** Con AskUserQuestion (opción múltiple, máximo 4 preguntas por ronda, tu recomendación marcada), cubre implementación, experiencia de usuario, casos borde, datos, seguridad y riesgos. No preguntes lo obvio ni lo que ya responden los docs.
4. **Spec.** Copia `docs/specs/0000-plantilla.md` a `docs/specs/NNNN-<slug>.md` (siguiente número libre, con cuatro dígitos) y llénala: objetivo, alcance y fuera de alcance, diseño (archivos e interfaces, datos, dependencias nuevas), casos borde y una verificación de punta a punta que se pueda correr. Deja la sección "Progreso" vacía.
5. **Aprobación (control 1).** Muestra un resumen y espera la aprobación explícita. Si el usuario cambia algo, actualiza la spec y vuelve a mostrarla.
6. **Commit.** `docs: spec del issue #$ARGUMENTS` y `git push -u origin <rama>`. No abras PR: lo abre `/issue` con la implementación.
7. **Cierre.** Di al usuario: "Spec lista. Escribe `/clear`, ajusta el esfuerzo con `/effort high` y luego `/issue $ARGUMENTS`."
