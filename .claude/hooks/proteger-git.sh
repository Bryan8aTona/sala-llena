#!/usr/bin/env bash
# Hook PreToolUse (Bash, solo comandos git push): bloquea push forzado,
# push a main o master, y cualquier push hecho estando en main o master.
# Sin jq: extrae el comando del JSON con sed.
entrada="$(cat)"
comando="$(printf '%s' "$entrada" | sed -n 's/.*"command"[[:space:]]*:[[:space:]]*"\(\([^"\\]\|\\.\)*\)".*/\1/p')"
[ -z "$comando" ] && exit 0

tramos="$(printf '%s' "$comando" | grep -oE 'git[[:space:]][^;&|]*push([[:space:]][^;&|]*)?')"
[ -z "$tramos" ] && exit 0

bloquear() {
  echo "Bloqueado por proteger-git.sh: $1" >&2
  echo "Trabaja en una rama <tipo>/<número>-<slug> y entrega por PR; el merge lo hace el dueño." >&2
  exit 2
}

while IFS= read -r tramo; do
  if printf '%s' "$tramo" | grep -qE -- '--force|--force-with-lease|[[:space:]]-[a-zA-Z]*f([[:space:]]|$)|[[:space:]]\+[^[:space:]]+'; then
    bloquear "push forzado."
  fi
  if printf '%s' "$tramo" | grep -qE '[[:space:]:](main|master)([[:space:]]|$)'; then
    bloquear "push a main o master."
  fi
done <<< "$tramos"

cd "${CLAUDE_PROJECT_DIR:-.}" 2> /dev/null
rama="$(git rev-parse --abbrev-ref HEAD 2> /dev/null)"
if [ "$rama" = "main" ] || [ "$rama" = "master" ]; then
  bloquear "estás en la rama $rama."
fi
exit 0
