---
name: issue
description: Ciclo completo de un issue, de la línea base al PR con evidencia. Usar solo cuando el usuario escriba /issue con el número de issue.
argument-hint: "[número de issue]"
disable-model-invocation: true
---
Lleva el issue **#$ARGUMENTS** hasta un PR listo para revisión. No hagas merge ni despliegues.
El modelo es el de la sesión (con `opusplan`: Opus al planear, Sonnet al implementar).

## 1. Contexto y tamaño

1. Lee el issue: `gh issue view $ARGUMENTS`. Toma el tamaño de su etiqueta (`tamaño: S|M|L`); si no tiene, propón uno y pregunta.
2. Si es L, busca su spec en `docs/specs/` (la que dice "Issue #$ARGUMENTS"). Si no existe, detente: "Este issue es L y no tiene spec. Escribe `/clear` y `/spec $ARGUMENTS`."
3. Si la spec tiene "Progreso" con pasos marcados, es una sesión de continuación: retoma desde "Siguiente paso".
4. Esfuerzo: si es L o es un bug en código existente y el esfuerzo de la sesión es menor que `high`, sugiere `/effort high` y espera. Si es un S trivial (texto, renombre, configuración), sugiere `/effort low`. No lo cambies tú.
5. Señal nueva: si el issue trae la primera pantalla, la primera API o es el último antes de publicar, revisa `docs/catalogo.md` y, si un módulo pasa los cinco filtros, propónlo antes de seguir (no lo instales).

## 2. Rama y línea base

1. Si ya existe una rama para el issue (`git branch -a --list "*/$ARGUMENTS-*"`), cámbiate a ella. Si no: `git switch main && git pull` y `git switch -c <tipo>/$ARGUMENTS-<slug>`.
2. **Línea base:** corre `bash scripts/check` antes de tocar código. Si falla, detente y reporta qué falla: no se mezcla un arreglo ajeno con este issue. Propón abrir un issue aparte.

## 3. Plan (M y L)

1. Entra en modo plan (si no puedes activarlo tú, pide al usuario que pulse Shift+Tab y espera).
2. Explora lo necesario (con un subagente si es amplio) y presenta el plan: archivos, pruebas que vas a escribir y riesgos.
3. **Control 2:** para L, o para M que toque reglas de negocio, datos o seguridad, espera la aprobación. Para los demás M, muestra el plan y continúa salvo objeción.
4. Toda dependencia nueva se declara en el plan y requiere aprobación.

## 4. Implementación

1. Para cada regla de negocio, escribe primero la prueba que falla y después el código.
2. Itera hasta que `bash scripts/check` pase.
3. Si necesitas una decisión de producto, detente y pregunta. Si la respuesta cambia la spec, actualízala antes de seguir.
4. Issues L de varias sesiones: antes de cerrar cada sesión, actualiza "Progreso" en la spec (pasos hechos, siguiente paso, decisiones) y haz commit.

## 5. Verificación

1. `bash scripts/check` en verde y la verificación de punta a punta de la spec (M y L) pasando.
2. Si el cambio tiene comportamiento observable o interfaz, corre `/verify`.
3. Guarda la evidencia para el PR: resumen de la línea base, salida del check, prueba E2E, resultado de `/verify` y capturas si hay interfaz.

## 6. Revisión en dos etapas

1. **M y L:** pide al subagente `revisor` que compare el diff contra la spec o los criterios del issue #$ARGUMENTS. Corrige sus hallazgos y vuelve al paso 5.
2. **Todos los tamaños:** corre `/code-review` y corrige los errores de corrección que reporte (no el estilo).
3. Si el cambio toca autenticación, permisos, datos personales o entradas externas, corre también `/security-review`.

## 7. Docs y PR

1. Actualiza en el mismo PR lo que cambió: `docs/requerimientos.md`, `docs/arquitectura.md` o una ADR nueva.
2. Commit en Conventional Commits y `git push -u origin <rama>`.
3. Escribe el cuerpo en un archivo temporal con `.github/pull_request_template.md` (incluye "Closes #$ARGUMENTS" y la evidencia real) y abre el PR con `gh pr create --body-file <archivo>`. Borra el archivo temporal.
4. `gh pr checks --watch` y reporta el resultado.

## 8. Entrega

Resume en pocas líneas: qué cambió, la evidencia, los hallazgos de la revisión y cómo se resolvieron, y el enlace del PR.
Si hubo una fricción nueva (algo que falló o se repitió), propón el mecanismo más fuerte que la evite: prueba > lint > hook o bloqueo > skill > regla por área > línea en `AGENTS.md`.
Si cambiaste el esfuerzo en el paso 1, recuerda al usuario volver con `/effort medium`.
