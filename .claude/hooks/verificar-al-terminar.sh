#!/usr/bin/env bash
# Hook Stop: impide cerrar el turno si hay cambios de código y scripts/check falla.
# - Ignora cambios solo en docs/ o en archivos .md.
# - No repite el check si el estado del repo no cambió desde el último verde.
# - Después de 3 bloqueos seguidos devuelve el control al humano con un aviso.
cat > /dev/null   # consume el JSON de entrada; no se necesita
cd "${CLAUDE_PROJECT_DIR:-.}" || exit 0
git rev-parse --git-dir > /dev/null 2>&1 || exit 0

GIT_DIR="$(git rev-parse --git-dir)"
MARCA_OK="$GIT_DIR/claude-check-ok"
CONTADOR="$GIT_DIR/claude-check-bloqueos"
FILTRO='^docs/|\.md$'

base=""
for ref in origin/main main; do
  if git rev-parse --verify --quiet "$ref" > /dev/null; then
    base="$(git merge-base HEAD "$ref" 2> /dev/null)"
    break
  fi
done

cambios="$( {
  git diff --name-only HEAD 2> /dev/null
  git ls-files --others --exclude-standard
  [ -n "$base" ] && git diff --name-only "$base" HEAD 2> /dev/null
} | grep -Ev "$FILTRO" | sort -u )"

if [ -z "$cambios" ]; then
  rm -f "$CONTADOR"
  exit 0
fi

estado="$( {
  git rev-parse HEAD 2> /dev/null
  git diff HEAD 2> /dev/null
  git ls-files --others --exclude-standard | while IFS= read -r f; do
    echo "$f"; git hash-object "$f" 2> /dev/null
  done
} | git hash-object --stdin )"

if [ -f "$MARCA_OK" ] && [ "$(cat "$MARCA_OK")" = "$estado" ]; then
  rm -f "$CONTADOR"
  exit 0
fi

salida="$(bash scripts/check 2>&1)"
if [ $? -eq 0 ]; then
  echo "$estado" > "$MARCA_OK"
  rm -f "$CONTADOR"
  exit 0
fi

n=$(( $(cat "$CONTADOR" 2> /dev/null || echo 0) + 1 ))
echo "$n" > "$CONTADOR"
if [ "$n" -gt 3 ]; then
  rm -f "$CONTADOR"
  echo '{"systemMessage": "scripts/check sigue en rojo tras 3 intentos. Revisa el error y decide: corregirlo tú, dar una pista o partir el issue."}'
  exit 0
fi

{
  echo "scripts/check falla (bloqueo $n de 3). Corrige antes de terminar el turno:"
  echo "$salida" | tail -n 40
} >&2
exit 2
