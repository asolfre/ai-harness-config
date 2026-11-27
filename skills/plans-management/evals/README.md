# plans-management tests

Both sets run `claude -p` in a scratch config that holds every competing global skill, so the skills that compete for
the same prompts are present. Build it with steps 1 to 3 of `skills/dev-lifecycle/evals/trigger/README.md` under
`/tmp/pm-trigger/`, with two changes: link every `~/.claude/skills/*` except `plans-management` into the scratch config (dev-lifecycle
included), and link any competing project skills (e.g. `<project>/skills/<ticket-skill>`) into
`/tmp/pm-trigger/.claude/skills/`. Run outputs go to `/tmp` or to the git-ignored `skills/plans-management-workspace/`.
`rm -rf` on an absolute path is denied in `~/.claude/settings.json`, so the user removes `/tmp/pm-*` afterwards.

## Behaviour tests (`evals.json`, `behaviour.py`)

Four scratch workspaces in `fixture/`: Set up, a Sort dry run, a "file it" Move, and a workspace whose `AGENTS.md`
holds only the pointer. Each runs with and without the skill, and `grade` checks the file tree and `plans_check.py`:

```
python3 behaviour.py run /tmp/pm-evals/iteration-N --config /tmp/pm-trigger/config --model claude-opus-5-5 \
  --project-skill <competing project skill folder>
python3 behaviour.py grade /tmp/pm-evals/iteration-N
```

2026-11-19, Opus 5.5: all 4 pass with the skill and fail without it, on the first description and again on the
tuned one. In the pointer test the skill loads although the prompt does not name it.

## Trigger tests (`trigger/eval_set.json`)

20 prompts: 10 that should load the skill (adapted from real requests, anonymised) and 10 near misses for
dev-lifecycle, a ticket-filing skill, pr-review and atlassian-cli. One round:

```
cd /tmp/pm-trigger && CLAUDE_CONFIG_DIR=/tmp/pm-trigger/config PYTHONPATH=/tmp/pm-trigger/sc \
  python3 -m scripts.run_eval --eval-set <this folder>/trigger/eval_set.json --skill-path <skill folder> \
  --runs-per-query 3 --num-workers 6 --timeout 90 --model claude-opus-5-5
```

The harness counts a trigger only when the skill is the first tool the model calls, in an empty project with no
`plans/` folder and no pointer; a prompt passes at 2 of 3 runs.

2026-11-19, Opus 5.5:
- the first description: 1 of 10 should-trigger prompts, 0 of 10 near misses;
- skill-creator's `run_loop` (5 rounds, 12 train and 8 held-out prompts): best 6 of 10, opening with the folder
  rather than with what the skill does;
- that description rewritten in the third person (the one in `SKILL.md`): 8 of 10, 0 of 10 near misses. The two
  misses: "what are the tickets we have already opened/updated" and "I filed … as ABC-412, move it" (1 of 3 each).

2026-11-23: the same description plus clauses for those two misses ("which tickets were opened, updated, filed or
posted from these drafts, with their links"; "a draft was filed as a ticket, posted, dropped or is done, so it moves
to its folder"), 986 characters: 6 of 10, 0 of 10 near misses. It caught the first miss but lost "recheck the plans
status" and "review staleness" (0 of 3 each), so `SKILL.md` keeps the 8-of-10 description.
