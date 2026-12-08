#!/usr/bin/env bash
# Hook Stop: impide cerrar el turno si hay cambios de código y scripts/check falla.
# - Ignora cambios solo en docs/ o en archivos .md.
# - No repite el check si el estado del repo no cambió desde el último verde.
# - Después de 3 bloqueos seguidos devuelve el control al humano con un aviso.
# - Si el pre-push instalado no es el de origin/main, lo dice siempre: con el check
#   en verde, en rojo u omitido.
# - Detenerse a preguntar o reportar no es terminar: el agente lo declara con
#   "--detenerse <motivo>" y el siguiente cierre pasa sin correr el check, con el
#   motivo a la vista. Vale una vez y solo si el repo no cambió desde que se declaró.
#   Es solo del agente principal: la marca de un subagente la usaría el cierre de aquel.
cd "${CLAUDE_PROJECT_DIR:-.}" || exit 0
git rev-parse --git-dir > /dev/null 2>&1 || exit 0

GIT_DIR="$(git rev-parse --git-dir)"
MARCA_OK="$GIT_DIR/claude-check-ok"
CONTADOR="$GIT_DIR/claude-check-bloqueos"
DETENIDO="$GIT_DIR/claude-detenido"
FILTRO='^docs/|\.md$'

estado_actual() {
  {
    git rev-parse HEAD 2> /dev/null
    git diff HEAD 2> /dev/null
    # -z: sin él git escapa los nombres con acentos o eñe y no se pueden leer.
    git ls-files -z --others --exclude-standard | while IFS= read -r -d '' f; do
      echo "$f"; git hash-object -- "$f" 2> /dev/null
    done
  } | git hash-object --stdin
}

if [ "${1:-}" = "--detenerse" ]; then
  motivo="${*:2}"
  if [ -z "${motivo//[[:space:]]/}" ]; then
    echo "Falta el motivo: bash .claude/hooks/verificar-al-terminar.sh --detenerse 'qué preguntas o reportas' (sin apóstrofos)" >&2
    exit 1
  fi
  # Sin estado, el cierre no reconocería la marca: no se escribe.
  if estado="$(estado_actual)" && printf '%s\n' "$estado" "$motivo" > "$DETENIDO"; then
    echo "Detención anotada. Cierra el turno ahora, con la pregunta o el reporte y sin tocar más archivos."
    exit 0
  fi
  # Ni una marca a medias ni la de antes: la usaría el cierre.
  rm -f "$DETENIDO" 2> /dev/null
  efecto="el cierre actuará como si no la hubieras declarado"
  [ -f "$DETENIDO" ] && efecto="la marca anterior sigue ahí y el cierre puede usarla"
  echo "No se pudo guardar la detención en $DETENIDO: $efecto. Dilo en tu reporte." >&2
  exit 1
fi

cat > /dev/null   # consume el JSON de entrada; no se necesita

# La detención declarada se consume en este cierre, se use o no.
detenido_en="" motivo=""
if [ -f "$DETENIDO" ]; then
  { IFS= read -r detenido_en; motivo="$(cat)"; } < "$DETENIDO"
  rm -f "$DETENIDO"
fi

# Se consulta después del check, que es quien instala la copia.
aviso() { [ -f scripts/activar-hooks ] && bash scripts/activar-hooks --avisar 2>&1; }

json_texto() {
  local t="${1//\\/\\\\}" cr=$'\r' tab=$'\t' nl=$'\n'
  t="${t//\"/\\\"}"
  t="${t//$cr/}"
  t="${t//$tab/\\t}"
  t="${t//$nl/\\n}"
  printf '%s' "${t//[[:cntrl:]]/}"   # cualquier otro control invalida el JSON
}

# Deja cerrar el turno; lo que haya que decir (y el aviso) lo ve el humano.
cerrar() { # [mensaje]
  local mensaje="${1:-}" del_hook
  del_hook="$(aviso)"
  if [ -n "$del_hook" ]; then
    [ -n "$mensaje" ] && mensaje+=$'\n'
    mensaje+="$del_hook"
  fi
  [ -n "$mensaje" ] && printf '{"systemMessage": "%s"}\n' "$(json_texto "$mensaje")"
  exit 0
}

base=""
for ref in origin/main main; do
  if git rev-parse --verify --quiet "$ref" > /dev/null; then
    base="$(git merge-base HEAD "$ref" 2> /dev/null)"
    break
  fi
done

# -z por lo mismo que arriba: un nombre escapado no coincide con el filtro.
# LC_ALL=C: en UTF-8, grep no imprime los nombres que no lo son (Latin-1) y se omitirían.
# --no-renames: si no, un renombre lista solo el destino y el código pasado a .md se omite.
cambios="$( export LC_ALL=C; {
  git diff -z --no-renames --name-only HEAD 2> /dev/null
  git ls-files -z --others --exclude-standard
  [ -n "$base" ] && git diff -z --no-renames --name-only "$base" HEAD 2> /dev/null
} | tr '\0' '\n' | grep -Ev "$FILTRO" | sort -u )"

if [ -z "$cambios" ]; then
  rm -f "$CONTADOR"
  cerrar
fi

estado="$(estado_actual)"

if [ -f "$MARCA_OK" ] && [ "$(cat "$MARCA_OK")" = "$estado" ]; then
  rm -f "$CONTADOR"
  cerrar
fi

if [ "$detenido_en" = "$estado" ]; then
  rm -f "$CONTADOR"
  cerrar "El agente se detuvo sin dar el trabajo por terminado (el cierre no corrió scripts/check): $motivo"
fi

salida="$(bash scripts/check 2>&1)"
if [ $? -eq 0 ]; then
  echo "$estado" > "$MARCA_OK"
  rm -f "$CONTADOR"
  cerrar
fi

n=$(( $(cat "$CONTADOR" 2> /dev/null || echo 0) + 1 ))
echo "$n" > "$CONTADOR"
if [ "$n" -gt 3 ]; then
  rm -f "$CONTADOR"
  cerrar "scripts/check sigue en rojo tras 3 intentos. Revisa el error y decide: corregirlo tú, dar una pista o partir el issue."
fi

# El aviso va primero: del check solo se muestran las últimas líneas.
{
  aviso
  echo "scripts/check falla (bloqueo $n de 3). Corrige antes de terminar el turno:"
  echo "$salida" | tail -n 40
} >&2
exit 2
