#!/usr/bin/env bash
# Install or update global (user-scope) plugins for Claude Code, OpenCode, and Antigravity (agy). Safe to re-run.
# Usage: install-plugins.sh [--check|--dry-run]
# Project-only plugins are installed by <project>/install-project.sh.
set -euo pipefail

# "<marketplace-name> <source>" (GitHub owner/repo, git URL or path)
MARKETPLACES=(
  "claude-plugins-official anthropics/claude-plugins-official"
  "diagram-design cathrynlavery/diagram-design"
  "ponytail DietrichGebert/ponytail"
  "better-claude midudev/better-claude"
)
CLAUDE_PLUGINS=(diagram-design@diagram-design ponytail@ponytail
  quick-peek@better-claude image-preview@better-claude narrator@better-claude)
OPENCODE_PLUGINS=(@dietrichgebert/ponytail)
# "<plugin-name> <source>"
AGY_PLUGINS=(
  "ponytail https://github.com/DietrichGebert/ponytail"
)

MODE=apply
for arg in "$@"; do
  case "$arg" in
    -n|--dry-run) MODE=dry ;;
    -c|--check) MODE=check ;;
    -h|--help) sed -n '2,4p' "$0"; exit 0 ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done

failed=0
fail() { echo "   !! $*" >&2; failed=1; }
run() { if [[ $MODE == dry ]]; then echo "   [dry-run] $*"; else "$@" >/dev/null || return 1; fi; }
# json_has <json> <python-expr over d (parsed list)> -> exit 0 if true
json_has() { python3 -c "import json,sys; d=json.loads(sys.argv[1]); sys.exit(0 if ($2) else 1)" "$1"; }
# plugin_loaded <package> <`opencode plugin list` output> -> exit 0 if listed with a real ID (not "-")
plugin_loaded() { awk -v p="$1" '$3==p && $1!="-" {f=1} END {exit !f}' <<<"$2"; }

claude_plugins() {
  command -v claude >/dev/null || { fail "claude not found"; return; }
  local mk plugins entry name src id
  mk="$(claude plugin marketplace list --json)"
  for entry in "${MARKETPLACES[@]}"; do
    read -r name src <<<"$entry"
    if json_has "$mk" "any(m['name']=='$name' for m in d)"; then
      if [[ $MODE == check ]]; then echo "   ok      marketplace $name"
      else echo "   update  marketplace $name"; run claude plugin marketplace update "$name" || fail "marketplace update $name"; fi
    elif [[ $MODE == check ]]; then fail "missing marketplace $name"
    else echo "   add     marketplace $name ($src)"; run claude plugin marketplace add "$src" || fail "marketplace add $name"; fi
  done

  plugins="$(claude plugin list --json)"
  for id in "${CLAUDE_PLUGINS[@]}"; do
    if json_has "$plugins" "any(p['id']=='$id' and p.get('scope')=='user' for p in d)"; then
      if [[ $MODE == check ]]; then
        json_has "$plugins" "any(p['id']=='$id' and p.get('enabled') for p in d)" && echo "   ok      $id" || fail "$id installed but disabled"
      else echo "   update  $id"; run claude plugin update "$id" --scope user || fail "update $id"; fi
    elif [[ $MODE == check ]]; then fail "missing plugin $id"
    else echo "   install $id"; run claude plugin install "$id" --scope user -y || fail "install $id"; fi
  done
}

opencode_plugins() {
  command -v opencode >/dev/null || { fail "opencode not found"; return; }
  local cfg="$HOME/.config/opencode/opencode.json" listed pkg
  if ! listed="$(opencode plugin list 2>/dev/null)"; then
    # The OpenCode service often fails the first request after a quiet period; retry once.
    sleep 2
    if ! listed="$(opencode plugin list 2>/dev/null)"; then
      fail "opencode plugin list failed (service unhealthy? try: opencode service restart)"
      return
    fi
  fi
  for pkg in "${OPENCODE_PLUGINS[@]}"; do
    if ! python3 -c "import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if any((p if isinstance(p,str) else p.get('package'))==sys.argv[2] for p in d.get('plugins',[])) else 1)" "$cfg" "$pkg"; then
      if [[ $MODE == check ]]; then fail "not configured: $pkg"
      else echo "   add     $pkg"; run opencode plugin add "$pkg" || fail "add $pkg"; fi
    # A service that was idle answers before its plugins load and lists them with ID "-"; ask once more.
    elif plugin_loaded "$pkg" "$listed" || { sleep 2; listed="$(opencode plugin list 2>/dev/null)" && plugin_loaded "$pkg" "$listed"; }; then
      echo "   ok      $pkg"
    else
      # Still listed with ID "-": configured but not loaded, usually a V1 plugin that does not run in OpenCode V2 yet.
      if [[ $MODE == check ]]; then fail "$pkg configured, not loaded (not V2-compatible yet?)"
      else echo "   warn    $pkg configured, not loaded (not V2-compatible yet?)"; fi
    fi
  done
  if [[ $MODE != check ]]; then echo "   update  outdated package plugins"; run opencode plugin update || fail "opencode plugin update"; fi
}

agy_plugins() {
  command -v agy >/dev/null || { fail "agy not found"; return; }
  local listed entry name src
  listed="$(agy plugin list --json)"
  for entry in "${AGY_PLUGINS[@]}"; do
    read -r name src <<<"$entry"
    if json_has "$listed" "any(p['name']=='$name' for p in d)"; then
      if [[ $MODE == check ]]; then
        json_has "$listed" "any(p['name']=='$name' and p.get('enabled') for p in d)" && echo "   ok      $name" || fail "$name installed but disabled"
      else
        echo "   update  $name"; run agy plugin install "$src" || fail "update $name"
      fi
    elif [[ $MODE == check ]]; then
      fail "missing plugin $name"
    else
      echo "   install $name"; run agy plugin install "$src" || fail "install $name"
    fi
  done
  sync_agy_ponytail_rule
}

sync_agy_ponytail_rule() {
  local src="$HOME/.gemini/config/plugins/ponytail/AGENTS.md"
  local dst="$HOME/.gemini/config/rules/ponytail.md"
  [[ -f "$src" ]] || { fail "ponytail AGENTS.md missing ($src)"; return; }
  if [[ -f "$dst" ]] && cmp -s "$dst" <(printf -- '---\ntrigger: always_on\n---\n\n'; cat "$src"); then
    echo "   ok      $dst"
  elif [[ $MODE == check ]]; then
    fail "missing or outdated $dst (run ./install-plugins.sh)"
  elif [[ $MODE == dry ]]; then
    echo "   [dry-run] write $dst (from $src)"
  else
    echo "   write   $dst"
    mkdir -p "$(dirname "$dst")"
    { printf -- '---\ntrigger: always_on\n---\n\n'; cat "$src"; } > "$dst"
  fi
}

for step in claude_plugins opencode_plugins agy_plugins; do
  echo "==> $step"
  "$step"
done
(( failed )) && echo "problems found"
exit $failed
