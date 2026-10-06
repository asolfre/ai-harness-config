# Shared helpers for install scripts that link skills/commands into a project (or $HOME).
# Sourced by install-global.sh and <project>/install-project.sh. Each script sets DEFAULT_PROJECT, SKILLS_SRC, STEPS and
# optionally COMMANDS_SRC and CLAUDE_PROJECT_PLUGINS, defines any extra step functions, then calls: project_skills_main "$@"
#
# Modes: default = apply (asks before replacing), --force = apply without asking,
#        --dry-run = print actions only, --check = read-only report, exit 1 if anything is off.

MODE=apply
FORCE=0
CHECK_FAIL=0

run() { if [[ $MODE == dry ]]; then echo "   [dry-run] $*"; else "$@"; fi; }

confirm() {
  (( FORCE )) && return 0
  [[ $MODE == dry ]] && return 0
  [[ -t 0 ]] || { echo "   skipped (no TTY; use --force)"; return 1; }
  read -r -p "   $1 [y/N] " ans
  [[ "$ans" =~ ^[Yy]$ ]]
}

_is_empty_dir() {
  [[ -d "$1" && ! -L "$1" ]] || return 1
  [[ -z "$(find "$1" -mindepth 1 -not -name .DS_Store -print -quit)" ]]
}

# link <target-path> <link-value> <source-path-for-diff>
link() {
  local dest="$1" want="$2" src="$3"
  if [[ $MODE == check ]]; then
    if [[ -L "$dest" ]]; then
      if [[ "$(readlink "$dest")" != "$want" ]]; then
        echo "   wrong   $dest -> $(readlink "$dest") (expected $want)"; CHECK_FAIL=1
      elif [[ ! -e "$dest" ]]; then
        echo "   broken  $dest -> $want (target missing)"; CHECK_FAIL=1
      else
        echo "   ok      $dest"
      fi
    elif [[ -e "$dest" ]]; then
      if diff -rq -x .DS_Store -x __pycache__ "$dest" "$src" >/dev/null 2>&1; then
        echo "   copy    $dest (identical to source, not linked)"
      else
        echo "   copy    $dest (DIVERGED from $src)"
      fi
      CHECK_FAIL=1
    else
      echo "   missing $dest"; CHECK_FAIL=1
    fi
    return 0
  fi

  if [[ -L "$dest" ]]; then
    if [[ "$(readlink "$dest")" == "$want" ]]; then echo "   ok      $dest"; return 0; fi
    echo "   relink  $dest ($(readlink "$dest") -> $want)"
    confirm "Replace existing symlink?" || return 0
    run ln -sfn "$want" "$dest"
  elif _is_empty_dir "$dest"; then
    echo "   link    $dest -> $want (replacing empty dir)"
    run rm -rf "$dest"
    run ln -s "$want" "$dest"
  elif [[ -e "$dest" ]]; then
    echo "   exists  $dest (real dir/file)"
    confirm "Move it to $BACKUP_DIR and link?" || return 0
    run mkdir -p "$BACKUP_DIR"
    run mv "$dest" "$BACKUP_DIR/$(basename "$dest")-$STAMP"
    run ln -s "$want" "$dest"
  else
    echo "   link    $dest -> $want"
    run ln -s "$want" "$dest"
  fi
}

# $SKILLS_SRC/<name>/SKILL.md -> <project>/.agents/skills/<name> + .claude/skills/<name>
link_local_skills() {
  local dir name
  for dir in "$SKILLS_SRC"/*/; do
    [[ -f "$dir/SKILL.md" ]] || continue
    name="$(basename "$dir")"
    [[ "$name" == *-workspace ]] && continue
    link "$AGENTS_DIR/$name" "$SKILLS_SRC/$name" "$SKILLS_SRC/$name"
    link "$CLAUDE_SKILLS/$name" "../../.agents/skills/$name" "$SKILLS_SRC/$name"
  done
}

# Whole folder: <project>/.opencode/commands -> $COMMANDS_SRC, .claude/commands -> ../.opencode/commands
link_project_commands() {
  [[ -n "${COMMANDS_SRC:-}" && -d "$COMMANDS_SRC" ]] || { echo "   no COMMANDS_SRC; nothing to do"; return 0; }
  [[ $MODE == check ]] || run mkdir -p "$PROJECT/.opencode" "$PROJECT/.claude"
  link "$PROJECT/.opencode/commands" "$COMMANDS_SRC" "$COMMANDS_SRC"
  link "$PROJECT/.claude/commands" "../.opencode/commands" "$COMMANDS_SRC"
}

# Claude Code plugins at project scope (written to <project>/.claude/settings.json, enabled only there).
# CLAUDE_PROJECT_PLUGINS entries: "<plugin>@<marketplace>|<marketplace source>"
install_claude_plugins() {
  [[ -n "${CLAUDE_PROJECT_PLUGINS[*]:-}" ]] || { echo "   no CLAUDE_PROJECT_PLUGINS; nothing to do"; return 0; }
  command -v claude >/dev/null || { echo "claude not found" >&2; return 1; }
  local entry id src mk listed rc=0 real
  real="$(cd "$PROJECT" && pwd -P)"
  for entry in "${CLAUDE_PROJECT_PLUGINS[@]}"; do
    id="${entry%%|*}"; src="${entry#*|}"; mk="${id#*@}"
    listed="$(cd "$PROJECT" && claude plugin list --json)" || return 1
    if python3 -c 'import json,sys,os; d=json.loads(sys.argv[1]); sys.exit(0 if any(p["id"]==sys.argv[2] and p.get("scope")=="project" and os.path.realpath(p.get("projectPath") or "")==sys.argv[3] for p in d) else 1)' "$listed" "$id" "$real"; then
      if [[ $MODE == check ]]; then echo "   ok      $id (project)"
      else
        echo "   update  $id (project)"
        run bash -c 'cd "$1" && claude plugin marketplace update "$2" >/dev/null && claude plugin update "$3" --scope project -y >/dev/null' _ "$PROJECT" "$mk" "$id" || { echo "   !! update $id failed" >&2; rc=1; }
      fi
    elif [[ $MODE == check ]]; then
      echo "   missing $id (project)"; CHECK_FAIL=1
    else
      echo "   install $id (project)"
      run bash -c 'cd "$1" && claude plugin marketplace add "$2" --scope project >/dev/null && claude plugin install "$3" --scope project -y >/dev/null' _ "$PROJECT" "$src" "$id" || { echo "   !! install $id failed" >&2; rc=1; }
    fi
  done
  return $rc
}

project_skills_main() {
  PROJECT="$DEFAULT_PROJECT"
  local arg
  for arg in "$@"; do
    case "$arg" in
      -f|--force) FORCE=1 ;;
      -n|--dry-run) MODE=dry ;;
      -c|--check) MODE=check ;;
      -h|--help) echo "Usage: $(basename "$0") [--check|--dry-run|--force] [project-dir]   (default: $DEFAULT_PROJECT)"; exit 0 ;;
      -*) echo "unknown option: $arg" >&2; exit 2 ;;
      *) PROJECT="$arg" ;;
    esac
  done
  if [[ $MODE == check ]] && (( FORCE )); then echo "--check and --force are mutually exclusive" >&2; exit 2; fi

  [[ -d "$PROJECT" ]] || { echo "project dir not found: $PROJECT" >&2; exit 1; }
  PROJECT="$(cd "$PROJECT" && pwd)"
  AGENTS_DIR="$PROJECT/.agents/skills"
  CLAUDE_SKILLS="$PROJECT/.claude/skills"
  CLAUDE_AGENTS="$PROJECT/.claude/agents"
  BACKUP_DIR="$HOME/.agents/skills-backup"
  STAMP="$(date +%Y%m%d-%H%M%S)"

  echo "Project: $PROJECT (mode: $MODE)"
  [[ $MODE == check ]] || run mkdir -p "$AGENTS_DIR" "$CLAUDE_SKILLS"

  local step failed=0
  for step in "${STEPS[@]}"; do
    echo "==> $step"
    "$step" || { echo "!! failed: $step" >&2; failed=1; }
  done
  if [[ $MODE == check ]] && (( CHECK_FAIL )); then echo "check: problems found"; failed=1; fi
  exit $failed
}
