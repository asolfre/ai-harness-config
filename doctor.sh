#!/usr/bin/env bash
# Check environment readiness and that skills/commands/plugins are in place. Read-only.
# For details on a failure, run that script's --check directly.
cd "$(dirname "$0")"
failed=0
check() { if "$@" >/dev/null 2>&1; then echo "ok      $*"; else echo "FAIL    $*"; failed=1; fi; }
agy_min_version() {
  local v; v="$(agy --version 2>/dev/null)" || return 1
  [[ "$(printf '%s\n%s\n' "$1" "$v" | sort -V | head -n1)" == "$1" ]]
}

check command -v acli
check gh auth status
check node --version
check npx --version
check agy_min_version 1.5.16
check ./install-plugins.sh --check
check ./install-global.sh --check
for s in ./*/install-project.sh; do
  [[ -x "$s" ]] && check "$s" --check
done
exit $failed
