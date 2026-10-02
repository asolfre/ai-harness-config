#!/bin/sh
# Installs my-statusline.sh into ~/.claude and points Claude Code's statusLine at it. Safe to re-run.
set -eu
command -v jq >/dev/null || { echo "jq is required (brew install jq)" >&2; exit 1; }

SRC="$(cd "$(dirname "$0")" && pwd)/my-statusline.sh"
DEST="$HOME/.claude/my-statusline.sh"
SETTINGS="$HOME/.claude/settings.json"

mkdir -p "$HOME/.claude"
install -m 755 "$SRC" "$DEST"

[ -f "$SETTINGS" ] || echo '{}' > "$SETTINGS"
BACKUP="$SETTINGS.$(date +%Y%m%d-%H%M%S).bak"
cp "$SETTINGS" "$BACKUP"
tmp=$(mktemp)
jq --arg cmd "$DEST" \
  '.statusLine = {type: "command", command: $cmd, refreshInterval: (.statusLine.refreshInterval // 360)}' \
  "$SETTINGS" > "$tmp"
cat "$tmp" > "$SETTINGS"   # cat, not mv: keeps a symlinked settings.json intact
rm "$tmp"

echo "Installed $DEST; statusLine updated in $SETTINGS (backup: $BACKUP)"
