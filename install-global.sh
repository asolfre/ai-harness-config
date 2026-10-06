#!/usr/bin/env bash
# Link global skills and commands into $HOME for all agents, Antigravity, and Claude Code. Safe to re-run.
#   skills/<name>/              -> ~/.agents/skills/<name>, ~/.claude/skills/<name>, ~/.gemini/config/skills/<name>
#   antigravity/skills/<name>/  -> ~/.gemini/config/skills/<name>  (Antigravity-only skills)
#   opencode/commands/          -> ~/.config/opencode/commands, ~/.claude/commands
# Usage: install-global.sh [--check|--dry-run|--force]
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
DEFAULT_PROJECT="$HOME"
SKILLS_SRC="$HERE/skills"
AGY_SKILLS_SRC="$HERE/antigravity/skills"
COMMANDS_SRC="$HERE/opencode/commands"
STEPS=(link_local_skills link_antigravity_skills link_global_commands)
# shellcheck source=lib/project-skills.sh
source "$HERE/lib/project-skills.sh"

link_antigravity_skills() {
  local ag_skills="$HOME/.gemini/config/skills" dir name
  [[ $MODE == check ]] || run mkdir -p "$ag_skills"
  for dir in "$SKILLS_SRC"/*/; do
    [[ -f "$dir/SKILL.md" ]] || continue
    name="$(basename "$dir")"
    [[ "$name" == *-workspace ]] && continue
    link "$ag_skills/$name" "../../../.agents/skills/$name" "$SKILLS_SRC/$name"
  done
  if [[ -d "$AGY_SKILLS_SRC" ]]; then
    for dir in "$AGY_SKILLS_SRC"/*/; do
      [[ -f "$dir/SKILL.md" ]] || continue
      name="$(basename "$dir")"
      [[ "$name" == *-workspace ]] && continue
      link "$ag_skills/$name" "$AGY_SKILLS_SRC/$name" "$AGY_SKILLS_SRC/$name"
    done
  fi
}

link_global_commands() {
  [[ $MODE == check ]] || run mkdir -p "$HOME/.config/opencode" "$HOME/.claude"
  link "$HOME/.config/opencode/commands" "$COMMANDS_SRC" "$COMMANDS_SRC"
  link "$HOME/.claude/commands" "../.config/opencode/commands" "$COMMANDS_SRC"
}

project_skills_main "$@"
