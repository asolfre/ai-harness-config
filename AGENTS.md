# AGENTS.md

Global AI dev harness configuration for OpenCode, Claude Code, and Antigravity (`agy`): reusable skills, slash commands, plugin installers, and environment checks. No build, no package manager; individual helper scripts carry `--selftest` or `evals/`.

Files here are **copies** of live config unless noted as **linked** below. Project-specific or private skills, commands, plugins, and machine settings live in a separate private companion repository (never here).

## Layout → live location
- `claude/` → `~/.claude/`: `install-statusline.sh` installs `my-statusline.sh` into `~/.claude` and points `settings.json` at it via `jq` (writes with `cat` to keep a symlinked `settings.json` intact).
- `opencode/` → `~/.config/opencode/`: `opencode.json` (reads `STITCH_API_KEY` from the environment), `package.json`, and `commands/` (**linked**, see `install-global.sh`).
- `antigravity/skills/` → **linked** into `~/.gemini/config/skills/` only, for Antigravity-only skills (e.g. bridged commands such as `ask-decisions`).
- `skills/` → hand-authored **global** skills (`dev-lifecycle`, `opencode-relocate`, `plans-management`, `pr-review`), **symlinked** into `~/.agents/skills`, `~/.claude/skills`, and `~/.gemini/config/skills` by `install-global.sh`, so edits here are live. `skills/*-workspace/` are git-ignored skill-creator eval outputs, not skills. Remote third-party skills are installed globally by `skills/install-remote-skills.sh` via `npx skills add` (entries suffixed `|no-claude=<skill>` skip Claude Code when Claude gets that skill from a plugin). Backups created by the scripts go to `~/.agents/skills-backup/` (never inside a skills directory).
- `install-global.sh [--check|--dry-run|--force]` → global linker (`PROJECT=$HOME`): runs `link_local_skills` (`skills/*` → `~/.agents/skills` + `~/.claude/skills`), `link_antigravity_skills` (`~/.gemini/config/skills/*` → `../../../.agents/skills/*` plus direct links for `antigravity/skills/*`), and `link_global_commands` (`~/.config/opencode/commands` → repo `opencode/commands`, `~/.claude/commands` → `../.config/opencode/commands`). Claude Code ignores OpenCode's `agent:` front matter, so `agent: plan` commands are not read-only there.
- `install-plugins.sh [--check|--dry-run]` → installs/updates global user-scope plugins for Claude Code (`claude plugin …`), OpenCode (`opencode plugin …`), and Antigravity (`agy plugin install` plus syncing `~/.gemini/config/rules/ponytail.md` from the installed `ponytail` plugin's `AGENTS.md`). Project-only plugins are installed by `<project>/install-project.sh`.
- `lib/project-skills.sh` → shared helpers sourced by `install-global.sh` and any `<project>/install-project.sh` (`--check`, `--dry-run`, `--force`, optional project dir): `link_local_skills`, `link_project_commands`, `install_claude_plugins`.
- `link-agents-md.sh [root]` → creates sibling `CLAUDE.md -> AGENTS.md` symlinks across a tree (skips `.git/`, `node_modules/`, `build/`, `target/`, `archive/`; never clobbers a differing `CLAUDE.md`). Verify with `./link-agents-md.sh --selftest`.
- `doctor.sh` → read-only health check: `acli`, `gh auth status`, `node`, `npx`, `agy` ≥ 1.5.16, `./install-plugins.sh --check`, `./install-global.sh --check`, plus any executable `./*/install-project.sh --check` auto-discovered next to it.

## Gotchas
- Never commit secrets, tokens, personal paths, or employer/project-specific details to this repository; `.gitignore` guards common local tool state and credential filenames, and never use `git add -A`.
- Always quote shell paths (clones may live in paths containing spaces).
- Naming: project-only skills and commands should carry a project prefix so they never collide with global skills in Claude Code.
- skill-creator's description optimizer (`run_loop` / `run_eval`) registers candidates as project **commands**, which Claude Code 2.1 never offers as skills (0 % recall). Use the patched copy, scratch project, and isolated config documented in `skills/dev-lifecycle/evals/trigger/README.md`.
