#!/usr/bin/env bash
# Hook PostToolUse (Edit|Write): formatea el archivo editado con la herramienta de su lado
# (Ruff en backend/, Biome en frontend/). Sin jq: extrae file_path del JSON con sed.
# Nunca bloquea: si algo falla, scripts/check lo detecta después.
entrada="$(cat)"
archivo="$(printf '%s' "$entrada" | sed -n 's/.*"file_path"[[:space:]]*:[[:space:]]*"\(\([^"\\]\|\\.\)*\)".*/\1/p' | head -n 1)"
[ -z "$archivo" ] && exit 0
# El JSON escapa las barras de Windows (C:\\Users\\...); se pasan a barras normales.
archivo="$(printf '%s' "$archivo" | sed 's/\\\\/\//g')"
[ -f "$archivo" ] || exit 0
raiz="${CLAUDE_PROJECT_DIR:-.}"

case "$archivo" in
  */backend/*.py)
    cd "$raiz/backend" || exit 0
    uv run --quiet ruff check --select I --fix --quiet "$archivo" > /dev/null 2>&1
    uv run --quiet ruff format --quiet "$archivo" > /dev/null 2>&1
    ;;
  */frontend/*.ts | */frontend/*.tsx | */frontend/*.js | */frontend/*.json | */frontend/*.css)
    cd "$raiz/frontend" || exit 0
    npx --no-install biome check --write --linter-enabled=false --no-errors-on-unmatched \
      "$archivo" > /dev/null 2>&1
    ;;
esac
exit 0
