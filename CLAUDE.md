@AGENTS.md

## Solo para Claude Code
- Procedimientos: `/arranque` (fases 0–4), `/spec N` (spec de un issue L) e `/issue N` (ciclo completo de un issue).
- Antes de abrir un PR de tamaño M o L, usa el subagente `revisor` (compara contra la spec) y después `/code-review`.
- La metodología completa está en `docs/metodologia.md`. Léela solo cuando una skill lo indique o haya una duda de proceso; no la cargues por defecto.
- Módulos opcionales: `docs/catalogo.md`. Nunca instales un módulo por tu cuenta: propónlo y da el comando.
- Al compactar, conserva siempre: el número del issue, la rama, la lista de archivos modificados, el estado de `bash scripts/check` y las decisiones tomadas en la sesión.
