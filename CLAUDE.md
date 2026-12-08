@AGENTS.md

## Solo para Claude Code
- Procedimientos: `/taller:arranque` (fases 0–4), `/taller:spec N` (spec de un issue L) e `/taller:issue N` (ciclo completo de un issue).
- Antes de abrir un PR de tamaño M o L, usa el subagente `taller:revisor` (compara contra la spec) y después `/code-review medium`. Si el plugin `taller` no está activo, haz esa misma comparación contra la spec tú, en contexto limpio: ninguna regla depende del plugin.
- Si te detienes a preguntar o reportar con el check en rojo o sin correr: como último comando, `bash .claude/hooks/verificar-al-terminar.sh --detenerse 'motivo'`, con comillas simples y sin apóstrofos. Nunca para dar algo por terminado. Es solo del agente principal: un subagente reporta sin declararla.
- Módulos opcionales: los propone `/taller:arranque 3` con su catálogo. Instala un módulo solo si es del marketplace oficial y el usuario lo aprobó en esta sesión: `claude plugin install <nombre>@claude-plugins-official --scope project`, en una rama `chore(harness)`. El comando pide una confirmación técnica al usuario. Nunca agregues marketplaces ni copies skills de terceros sin su aprobación tras leerlas.
- Al compactar, conserva siempre: el número del issue, la rama, la lista de archivos modificados, el estado de `bash scripts/check` y las decisiones tomadas en la sesión.
