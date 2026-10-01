#!/usr/bin/env bash
# diagnose.sh — READ-ONLY inspector for OpenCode project/session state.
#
# Answers the question "what is actually wrong?" before any repair command is
# chosen. Performs only SELECTs and git reads; it never writes to the database,
# never moves files, and never runs a mutating opencode-relocate subcommand.
#
# Usage: bash diagnose.sh <path> [<path2> ...]
#        bash diagnose.sh --list-projects
#
# Honours $HOME, so it can be pointed at a sandbox via HOME=/tmp/sandbox.

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

OPENCODE_DATA="${HOME}/.local/share/opencode"
OPENCODE_DB="${OPENCODE_DATA}/opencode.db"
OPENCODE_PROJECTS_DIR="${OPENCODE_DATA}/storage/project"

# Provenance of the bundled CLI. Update both when re-bundling.
BUNDLED_COMMIT="f4fe42077f3ec438dc6db2793d95e2273a840f3c"
UPSTREAM_REPO="asolfre/opencode-relocate-cli"
UPSTREAM_FILE="opencode-relocate"

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
CYAN='\033[0;36m'; BOLD='\033[1m'; DIM='\033[2m'; NC='\033[0m'

info() { echo -e "${CYAN}[INFO]${NC}  $*"; }
warn() { echo -e "${YELLOW}[WARN]${NC}  $*"; }
ok()   { echo -e "${GREEN}[ OK ]${NC}  $*"; }
err()  { echo -e "${RED}[ERR]${NC}   $*" >&2; }
hdr()  { echo -e "\n${BOLD}$*${NC}"; }

sql_esc() { printf '%s' "${1//\'/\'\'}"; }
sql()     { sqlite3 "$OPENCODE_DB" "$1" 2>/dev/null || true; }

# ── Pre-flight ───────────────────────────────────────────────────────────────

command -v sqlite3 >/dev/null 2>&1 || { err "sqlite3 not found in PATH."; exit 1; }
[[ -f "$OPENCODE_DB" ]] || { err "OpenCode database not found: ${OPENCODE_DB}"; exit 1; }

# ── Live-instance check ──────────────────────────────────────────────────────
# A running OpenCode holds the database open and keeps its own in-memory view of
# the current project. A repair that completes successfully can therefore be
# undone seconds later, when that instance flushes its stale state back: the old
# project row reappears, sessions are re-pointed to it, and .git/opencode is
# rewritten. The command reports success and the change silently evaporates.
#
# Detection uses lsof on the database file. `pgrep -f opencode` is NOT reliable
# here - it has been observed returning zero matches while lsof correctly showed
# the process holding the file, which would give a false all-clear.
check_live_instance() {
  command -v lsof >/dev/null 2>&1 || return 0
  local pids
  pids="$(lsof -t "$OPENCODE_DB" 2>/dev/null)"
  [[ -z "$pids" ]] && return 0
  echo ""
  warn "OpenCode is RUNNING and holding the database open:"
  local p
  while IFS= read -r p; do
    [[ -z "$p" ]] && continue
    echo -e "       ${DIM}pid ${p}  $(ps -p "$p" -o comm= 2>/dev/null)${NC}"
  done <<< "$pids"
  echo "       Quit it completely before running any repair. A repair that runs"
  echo "       now can appear to succeed and then be silently reverted."
  echo -e "       ${DIM}Re-check with: lsof -t \"${OPENCODE_DB}\"${NC}"
  LIVE_INSTANCE=1
}
LIVE_INSTANCE=0

# ── Staleness check (non-blocking, never downloads) ──────────────────────────
# Compares the bundled commit against upstream and prints a hint if it moved.
# Result cached 24h to stay under GitHub's 60/hr unauthenticated limit.
# Any failure (offline, rate-limited, no curl) is silently ignored: this is a
# convenience, never a gate on the diagnosis.

check_staleness() {
  command -v curl >/dev/null 2>&1 || return 0
  local cache="${TMPDIR:-/tmp}/.opencode-relocate-skill-version-check"
  local latest=""

  if [[ -f "$cache" ]]; then
    local age now mtime
    now="$(date +%s)"
    mtime="$(stat -f %m "$cache" 2>/dev/null || stat -c %Y "$cache" 2>/dev/null || echo 0)"
    age=$(( now - mtime ))
    if (( age < 86400 )); then
      latest="$(cat "$cache" 2>/dev/null)"
    fi
  fi

  if [[ -z "$latest" ]]; then
    latest="$(curl -sm 2 \
      "https://api.github.com/repos/${UPSTREAM_REPO}/commits?path=${UPSTREAM_FILE}&per_page=1" \
      2>/dev/null | sed -n 's/.*"sha"[[:space:]]*:[[:space:]]*"\([a-f0-9]\{40\}\)".*/\1/p' | head -1)"
    [[ -n "$latest" ]] && printf '%s' "$latest" > "$cache" 2>/dev/null
  fi

  [[ -z "$latest" || "$latest" == "$BUNDLED_COMMIT" ]] && return 0

  warn "Bundled CLI is @ ${BUNDLED_COMMIT:0:7}; upstream is now @ ${latest:0:7}."
  echo -e "       ${DIM}Re-bundle: cp <repo>/opencode-relocate \"${SCRIPT_DIR}/opencode-relocate\"${NC}"
  echo -e "       ${DIM}Then update BUNDLED_COMMIT in this script.${NC}"
}

# ── Helpers ──────────────────────────────────────────────────────────────────

resolve_path() {
  local p="$1"
  [[ "$p" == "~"* ]] && p="${HOME}${p:1}"
  if [[ -e "$p" ]]; then
    realpath "$p"
  else
    local parent; parent="$(dirname "$p")"
    if [[ -d "$parent" ]]; then echo "$(cd "$parent" && pwd)/$(basename "$p")"; else echo "$p"; fi
  fi
}

# The database stores whatever path OpenCode saw, which is not necessarily the
# canonical one: symlinked project directories, and macOS's /var -> /private/var,
# both make realpath disagree with the stored string. Lookups therefore try the
# canonical form, the literal form, and the /private-stripped form, or an
# affected project looks like it has no rows at all.
path_candidates_sql() {
  local canon="$1" literal="$2" list="" seen=""
  local c
  for c in "$canon" "$literal" "${canon#/private}" "${literal#/private}"; do
    [[ -z "$c" ]] && continue
    case " $seen " in *" $c "*) continue;; esac
    seen="$seen $c"
    list="${list:+$list,}'$(sql_esc "$c")'"
  done
  printf '%s' "$list"
}

# Mirrors resolve_project_id_from_git() in opencode-relocate:144.
# The project ID is the FIRST root commit hash, sorted, so repos with multiple
# root commits (grafts, merged histories) resolve deterministically.
derive_project_id() {
  local dir="$1" result
  result="$(git -C "$dir" rev-list --max-parents=0 HEAD 2>/dev/null | sort | head -1)" || true
  [[ -z "$result" ]] && echo "global" || echo "$result"
}

session_count()      { sql "SELECT COUNT(*) FROM session WHERE project_id = '$(sql_esc "$1")';"; }
root_session_count() { sql "SELECT COUNT(*) FROM session WHERE project_id = '$(sql_esc "$1")' AND (parent_id IS NULL OR parent_id = '');"; }

# ── Reporting ────────────────────────────────────────────────────────────────

list_projects() {
  hdr "All OpenCode projects"
  sqlite3 -header -column "$OPENCODE_DB" "
    SELECT p.id AS id, p.worktree AS worktree,
           (SELECT COUNT(*) FROM session s WHERE s.project_id = p.id) AS sessions
    FROM project p
    ORDER BY sessions DESC;" 2>/dev/null
}

diagnose_path() {
  local raw="$1" path literal paths
  path="$(resolve_path "$raw")"
  literal="$raw"
  [[ "$literal" == "~"* ]] && literal="${HOME}${literal:1}"
  [[ "$literal" != /* ]] && literal="$(cd "$(dirname "$literal")" 2>/dev/null && pwd)/$(basename "$literal")"
  paths="$(path_candidates_sql "$path" "$literal")"

  hdr "═══ ${path}"
  [[ "$path" != "$literal" ]] && echo -e "  ${DIM}(also matching as: ${literal})${NC}"

  # ── Filesystem ─────────────────────────────────────────────────
  local exists="false"
  if [[ -d "$path" ]]; then exists="true"; ok "Directory exists on disk."
  else warn "Directory does NOT exist on disk."; fi

  # ── Git state ──────────────────────────────────────────────────
  local is_git="false" derived_id="global" commit_count="0"
  if [[ "$exists" == "true" ]] && git -C "$path" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    is_git="true"
    commit_count="$(git -C "$path" rev-list --count HEAD 2>/dev/null || echo 0)"
    derived_id="$(derive_project_id "$path")"
  fi

  echo ""
  echo "  Git repo:        ${is_git}"
  if [[ "$is_git" == "true" ]]; then
    echo "  Commits:         ${commit_count}"
    if [[ "$derived_id" == "global" ]]; then
      warn "Repo has no commits — OpenCode cannot derive a stable project ID."
      echo -e "       ${DIM}relink and split-project both require at least one commit.${NC}"
    else
      echo "  Current root-commit ID:  ${derived_id}"
    fi
  fi

  # ── .git/opencode cache ────────────────────────────────────────
  local cached=""
  if [[ -f "${path}/.git/opencode" ]]; then
    cached="$(tr -d '[:space:]' < "${path}/.git/opencode")"
    echo "  .git/opencode cache:     ${cached}"
  fi

  # ── Project rows matching this worktree ────────────────────────
  local rows
  rows="$(sql "SELECT id FROM project WHERE worktree IN (${paths});")"

  hdr "  Project rows with worktree = this path"
  if [[ -z "$rows" ]]; then
    echo "  (none)"
  else
    while IFS= read -r pid; do
      [[ -z "$pid" ]] && continue
      local total roots marker=""
      total="$(session_count "$pid")"
      roots="$(root_session_count "$pid")"
      [[ "$pid" == "$derived_id" ]] && marker="  <- matches current root commit"
      printf "  %s  sessions=%s (root=%s)%s\n" "$pid" "$total" "$roots" "$marker"
    done <<< "$rows"
  fi

  # ── Sessions living under this directory, whatever project owns them ──
  hdr "  Sessions whose directory is under this path (any project)"
  local by_dir
  by_dir="$(sql "
    SELECT project_id, COUNT(*)
    FROM session
    WHERE directory IN (${paths})
       OR directory LIKE '$(sql_esc "$path")/%' OR directory LIKE '$(sql_esc "$literal")/%'
    GROUP BY project_id
    ORDER BY COUNT(*) DESC;")"
  if [[ -z "$by_dir" ]]; then
    echo "  (none)"
  else
    while IFS='|' read -r pid cnt; do
      [[ -z "$pid" ]] && continue
      local wt; wt="$(sql "SELECT worktree FROM project WHERE id = '$(sql_esc "$pid")';")"
      printf "  %-45s %5s session(s)   worktree=%s\n" "$pid" "$cnt" "${wt:-(no project row)}"
    done <<< "$by_dir"
  fi

  # ── Storage artifacts ──────────────────────────────────────────
  if [[ -n "$rows" || "$derived_id" != "global" ]]; then
    hdr "  Storage artifacts"
    local seen=""
    for pid in $rows $derived_id; do
      [[ -z "$pid" || "$pid" == "global" ]] && continue
      case " $seen " in *" $pid "*) continue;; esac
      seen="$seen $pid"
      local jf="${OPENCODE_PROJECTS_DIR}/${pid}.json"
      if [[ -f "$jf" ]]; then echo "  present  ${jf}"; else echo "  absent   ${jf}"; fi
    done
  fi

  # ── Verdict ────────────────────────────────────────────────────
  hdr "  Verdict"

  # A project's ID is assigned ONCE, when OpenCode first opens the directory,
  # and is then persisted in the project row and in .git/opencode. It is NOT
  # recomputed from the root commit on later opens. So a single project row
  # whose ID no longer equals the current root commit is entirely NORMAL after
  # a history rewrite: OpenCode keeps using the established ID, every session
  # stays reachable, and nothing needs repairing. Treating that as an orphan
  # produces a false alarm, and "fixing" it fights OpenCode, which simply
  # restores its own ID on next launch and reverts the change.
  #
  # A genuine orphan looks different: TWO project rows claiming one worktree.
  # That happens when the established ID was lost (.git deleted and recreated,
  # a fresh clone) so OpenCode minted a second identity, stranding the sessions
  # on the first. That, and only that, is what relink repairs.
  local row_count orphan_id=""
  row_count="$(printf '%s' "$rows" | grep -c . || true)"
  if [[ "$row_count" -gt 1 && "$derived_id" != "global" ]]; then
    orphan_id="$(sql "
      SELECT id FROM project p
      WHERE worktree IN (${paths}) AND id != '$(sql_esc "$derived_id")'
      ORDER BY (SELECT COUNT(*) FROM session s WHERE s.project_id = p.id) DESC
      LIMIT 1;")"
  fi

  # The ID OpenCode will actually resolve for this directory.
  local effective_id=""
  [[ -n "$rows" ]] && effective_id="$(printf '%s' "$rows" | head -1)"

  if [[ "$exists" == "false" ]]; then
    local moved_from
    moved_from="$(sql "SELECT id FROM project WHERE worktree IN (${paths});")"
    if [[ -n "$moved_from" ]]; then
      warn "A project row points here but the directory is gone."
      echo "       The directory was likely moved or deleted outside OpenCode."
      echo "       NOTE: 'relocate' performs the mv itself and requires the OLD path"
      echo "       to still exist, so it cannot be used as-is. Move the directory"
      echo "       back to this path first, then run relocate."
    else
      echo "  Path does not exist and no project references it. Check the path."
    fi
  elif [[ -n "$orphan_id" ]]; then
    warn "ORPHANED PROJECT DETECTED -> relink"
    echo "       Two project rows claim this worktree, which means the established"
    echo "       project ID was lost and OpenCode minted a new one."
    echo "       holds the sessions: ${orphan_id}  (sessions=$(session_count "$orphan_id"))"
    echo "       currently resolved: ${derived_id}  (sessions=$(session_count "$derived_id"))"
    echo "       Preview with:  relink \"${path}\" --dry-run"
  elif [[ -n "$rows" && -n "$cached" && "$effective_id" != "$cached" ]]; then
    warn "Cache disagrees with the database -> relink will reconcile it."
    echo "       .git/opencode: ${cached}"
    echo "       project row:   ${effective_id}"
  elif [[ -n "$rows" ]]; then
    ok "Project is consistently linked. No repair needed for this path."
    echo "       resolved id: ${effective_id}  (sessions=$(session_count "$effective_id"))"
    if [[ "$derived_id" != "global" && "$effective_id" != "$derived_id" ]]; then
      echo -e "       ${DIM}This ID differs from the current root commit (${derived_id}),${NC}"
      echo -e "       ${DIM}which is normal after a history rewrite. The ID is assigned once${NC}"
      echo -e "       ${DIM}and reused; do NOT relink to 'fix' it — OpenCode would revert it.${NC}"
    fi
  elif [[ "$derived_id" != "global" ]]; then
    echo "  Git repo with no project row yet — OpenCode has never been opened here."
    echo "  It can still be a split-project TARGET."
  else
    echo "  Non-git directory: any sessions here live under the 'global' project."
    echo "  It can be a move-sessions / split-project SOURCE, never a target."
  fi
}

# ── Main ─────────────────────────────────────────────────────────────────────

echo -e "${BOLD}OpenCode state diagnosis${NC} ${DIM}(read-only)${NC}"
echo -e "${DIM}db: ${OPENCODE_DB}${NC}"
check_staleness
check_live_instance

if [[ $# -eq 0 || "${1:-}" == "--list-projects" ]]; then
  list_projects
  [[ $# -eq 0 ]] && echo -e "\n${DIM}Pass a path for a detailed diagnosis: bash diagnose.sh <path>${NC}"
  exit 0
fi

for target in "$@"; do
  diagnose_path "$target"
done

if [[ "$LIVE_INSTANCE" == "1" ]]; then
  echo ""
  warn "Reminder: OpenCode is running. Quit it before running any repair,"
  echo "       or the repair will report success and then be reverted."
fi

echo ""
