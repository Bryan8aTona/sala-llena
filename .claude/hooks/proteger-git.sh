#!/usr/bin/env bash
# Hook PreToolUse (Bash). Quien decide qué se puede subir es .githooks/pre-push;
# este hook solo se asegura, antes de un push, de que la copia que git ejecuta
# (.git/hooks/pre-push) sea igual a la versionada. La instala si no hay ninguna.
# El filtro "if" de settings.json no basta para saber si el comando es un push:
# también dispara el hook con $(), comillas invertidas o $VAR. Por eso en un clon
# sano nunca bloquea.
entrada="$(cat)"

cd "${CLAUDE_PROJECT_DIR:-.}" 2> /dev/null &&
  motivo="$(bash scripts/activar-hooks --antes-del-push 2>&1)" && exit 0

# Algo falla: solo entonces se mira el comando, para frenar los push.
# Los demás campos del JSON (carpeta, descripción) no cuentan; si no se logra
# aislar el comando, se mira todo.
comando="$(printf '%s' "$entrada" | sed -nE 's/.*"command"[[:space:]]*:[[:space:]]*"(([^"\\]|\\.)*)".*/\1/p')"
case "${comando:-$entrada}" in
  *push*) ;;
  *) exit 0 ;;
esac
echo "Bloqueado por proteger-git.sh: el hook pre-push no está al día en este clon." >&2
[ -n "${motivo:-}" ] && echo "$motivo" >&2
exit 2
