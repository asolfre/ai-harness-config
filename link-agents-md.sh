#!/usr/bin/env bash
# Point a sibling CLAUDE.md at every AGENTS.md in the tree, at every level, so Claude Code
# picks up the same guidance without a second copy drifting out of sync.
#
#   ./link-agents-md.sh [root]     # default root: .
#   ./link-agents-md.sh --selftest
#
# Symlinks, not hardlinks: editors that save via create-and-rename break a hardlink silently,
# leaving two files that diverge without anyone noticing.
#
# Idempotent. Never clobbers a CLAUDE.md that is a regular file with content of its own.
set -euo pipefail

link_tree() {
  local root=$1 linked=0 ok=0 kept=0 agents dir claude

  while IFS= read -r -d '' agents; do
    dir=$(dirname "$agents")
    claude="$dir/CLAUDE.md"

    if [ -L "$claude" ] && [ "$(readlink "$claude")" = "AGENTS.md" ]; then
      ok=$((ok + 1))
      continue
    fi

    # A real file with different content is somebody's work, not our link. Leave it.
    if [ -f "$claude" ] && [ ! -L "$claude" ] && ! cmp -s "$claude" "$agents"; then
      printf 'KEPT    %s  (regular file, differs from AGENTS.md — merge by hand)\n' "$claude"
      kept=$((kept + 1))
      continue
    fi

    ln -sfn AGENTS.md "$claude"
    printf 'LINKED  %s -> AGENTS.md\n' "$claude"
    linked=$((linked + 1))
  # -print0 / read -d '': paths here contain spaces, and a plain `for` over $(find) splits on them.
  done < <(find "$root" \
    \( -name .git -o -name node_modules -o -name build -o -name target -o -name archive \) -prune \
    -o -name AGENTS.md -print0)

  printf '%d linked, %d already correct, %d kept\n' "$linked" "$ok" "$kept"
  [ "$kept" -eq 0 ]
}

selftest() {
  local t
  t=$(mktemp -d)
  trap 'rm -rf "$t"' RETURN

  mkdir -p "$t/fresh" "$t/nested/deep" "$t/dup" "$t/conflict" "$t/with space" "$t/archive"
  for d in fresh "nested/deep" dup conflict "with space" archive; do echo "guidance" >"$t/$d/AGENTS.md"; done
  echo "guidance" >"$t/dup/CLAUDE.md"          # identical copy -> safe to replace
  echo "MY OWN NOTES" >"$t/conflict/CLAUDE.md" # unique content -> must survive

  link_tree "$t" >/dev/null || true

  [ "$(readlink "$t/fresh/CLAUDE.md")" = "AGENTS.md" ]        || { echo "FAIL: fresh"; return 1; }
  [ "$(readlink "$t/nested/deep/CLAUDE.md")" = "AGENTS.md" ]  || { echo "FAIL: nested"; return 1; }
  [ "$(readlink "$t/dup/CLAUDE.md")" = "AGENTS.md" ]          || { echo "FAIL: identical copy"; return 1; }
  [ "$(readlink "$t/with space/CLAUDE.md")" = "AGENTS.md" ]   || { echo "FAIL: path with space"; return 1; }
  [ ! -L "$t/conflict/CLAUDE.md" ]                            || { echo "FAIL: clobbered unique file"; return 1; }
  grep -q "MY OWN NOTES" "$t/conflict/CLAUDE.md"              || { echo "FAIL: lost unique content"; return 1; }
  [ ! -e "$t/archive/CLAUDE.md" ]                             || { echo "FAIL: did not prune archive"; return 1; }

  link_tree "$t" >/dev/null || true                            # idempotent: second run changes nothing
  [ "$(readlink "$t/fresh/CLAUDE.md")" = "AGENTS.md" ]        || { echo "FAIL: not idempotent"; return 1; }

  echo "selftest OK"
}

if [ "${1:-}" = "--selftest" ]; then selftest; else link_tree "${1:-.}"; fi
