# dev-lifecycle trigger tuning

`eval_set.json`: 31 prompts (15 should trigger, 16 near misses). The original work-specific version
of these 31 prompts was used on 2026-10-07 to tune the description with skill-creator's `run_loop`:
held-out prompts went from 7/12 with the old description to 10/12 with the tuned one, and 19/31 to
26/31 across all 31 prompts (0 near-miss triggers in any round). The prompts here were later rewritten
to a generic orders/billing domain for public publication and have not been re-measured since.

## Why `run_eval.patch`

skill-creator's `scripts/run_eval.py` registers each candidate description as a project **command**
(`.claude/commands/<name>.md`). Claude Code 2.1 lists project commands as slash commands, not as skills,
so the model can never pick the candidate and every run scores 0 % recall. The patch registers a
project **skill** (`.claude/skills/<name>/SKILL.md`) instead, and counts a pick of any parallel copy as
a trigger: the workers run the same description under different ids at the same time.

## Run it again

1. **Scratch project with a real `.claude/`.** The harness writes into the nearest `.claude/` above the
   working directory; if a workspace's `.claude/commands/` links back into this repo, test files would
   reach every live session. `mkdir -p /tmp/dlc-trigger/.claude/skills`, then link any project skills
   that compete for the same prompts (e.g. a project's ticket-filing skill).
2. **Scratch config without the installed skill**, so it cannot compete with the candidate:
   `/tmp/dlc-trigger/config/` with links to `settings.json`, `plugins`, `commands` and `agents` from
   `~/.claude`, and a `skills/` folder linking every `~/.claude/skills/*` except `dev-lifecycle`.
   Auth keeps working from the linked `settings.json`.
3. **Patched harness:** copy `~/.claude/skills/skill-creator/scripts` to `/tmp/dlc-trigger/sc/scripts`,
   then `patch -p1 -d /tmp/dlc-trigger/sc -i <this folder>/run_eval.patch`.
4. **Run from the scratch project:**
   `cd /tmp/dlc-trigger && CLAUDE_CONFIG_DIR=/tmp/dlc-trigger/config PYTHONPATH=/tmp/dlc-trigger/sc
   python3 -m scripts.run_loop --eval-set <this folder>/eval_set.json --skill-path <skill folder>
   --model <this session's model> --max-iterations 5 --timeout 60 --verbose
   --results-dir <skill folder>-workspace/trigger-eval/results`.

Cost: 31 prompts × 3 runs × up to 6 rounds, about 560 `claude -p` calls and 15 minutes.
Check one round's recall before letting it finish: 0 % on every prompt means the harness, not the
description. `rm -rf` on an absolute path is denied in `~/.claude/settings.json`, so the user removes
`/tmp/dlc-trigger` afterwards.

## Testing another skill

Keep dev-lifecycle in the scratch config when the skill under test is another one: it competes for plan and ticket
prompts. One round is `python3 -m scripts.run_eval --eval-set … --skill-path … --runs-per-query 3`; `run_loop` tunes
over up to 6 rounds. The harness counts a trigger only when the skill is the first tool the model calls, in an empty
project, so an accurate description can still score near zero: plans-management went from 1 to 6 of 10 prompts with
`run_loop`, and to 8 of 10 once rewritten to open with what the skill does (2026-11-19,
`skills/plans-management/evals/README.md`). Measure a hand rewrite again before keeping it.
