#!/usr/bin/env bash
# Install or update remote skills via `npx skills add`. Safe to re-run.
set -euo pipefail

AGENTS=(amp antigravity cline codex cursor droid gemini-cli github-copilot kilo kimi-code-cli opencode warp zed claude-code junie)

# "<source> [-s <skill>...]", optionally "|no-claude=<skill>": skip Claude Code for that skill
# because Claude gets it from a plugin (see install-plugins.sh).
SKILLS=(
  "asolfre/plantuml-rendering-skill"
  "asolfre/atlassian-cli-skill"
  "danyuchn/asd-ste100-skill"
  "vercel-labs/skills -s find-skills"
  "anthropics/skills -s docx pdf pptx frontend-design skill-creator"
  "cathrynlavery/diagram-design|no-claude=diagram-design"
  "cloudflare/security-audit-skill"
)

command -v npx >/dev/null || { echo "npx not found (install Node.js)" >&2; exit 1; }

failed=0
for entry in "${SKILLS[@]}"; do
  spec="${entry%%|*}"
  skip_claude=""
  [[ "$entry" == *"|no-claude="* ]] && skip_claude="${entry##*|no-claude=}"

  agents=()
  for a in "${AGENTS[@]}"; do
    [[ -n "$skip_claude" && $a == claude-code ]] || agents+=("$a")
  done

  echo "==> $spec${skip_claude:+ (not for Claude Code)}"
  # shellcheck disable=SC2086
  npx -y skills add $spec -g -y -a "${agents[@]}" || { echo "!! failed: $spec" >&2; failed=1; continue; }

  # Remove the Claude link an earlier run created, but only if it is exactly that link.
  link="$HOME/.claude/skills/$skip_claude"
  if [[ -n "$skip_claude" && -L "$link" && "$(readlink "$link")" == "../../.agents/skills/$skip_claude" ]]; then
    echo "   unlink  $link (Claude uses the plugin)"
    rm "$link"
  fi
done
exit $failed
