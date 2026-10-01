---
name: opencode-relocate
description: >-
  Diagnose and repair OpenCode's project/session database when sessions go
  missing or end up attached to the wrong project — after moving or renaming a
  repo, squashing or recreating an initial commit, splitting a repo apart, or
  starting work in the wrong directory. Use this whenever someone says their
  OpenCode sessions or chat history vanished, that a project opens empty or
  appears duplicated after a git history rewrite, that they renamed or moved a
  project folder and lost their history, or that they want to move sessions
  from one project to another — even when they never mention a tool by name and
  are only describing the symptom. Also use for any explicit mention of
  opencode-relocate or its relocate / move-sessions / split-project / relink
  subcommands, or for questions about the project and session tables in
  opencode.db. Do not use for ordinary git recovery questions or for OpenCode
  usage questions that don't involve missing or misplaced sessions.
---

# Repairing OpenCode project and session links

OpenCode stores every session in a SQLite database at
`~/.local/share/opencode/opencode.db`, keyed to a project. When that key stops
matching reality, sessions appear to vanish — even though the data is still
there, intact, just attached to something nothing points at any more. This
skill diagnoses which mismatch occurred and produces the exact repair command.

Nearly every case is one of these two facts biting:

**A project's identity is assigned once and then remembered.** The first time
OpenCode opens a directory it derives an ID from the first root commit
(`git rev-list --max-parents=0 HEAD | sort | head -1`), then stores it in the
project row and in `.git/opencode`. On every later open it *reuses* that stored
ID — it does not recompute it. Two clones of one repo start from the same root
commit and so share an identity, and cannot be told apart.

This distinction is the single most important thing to get right. Rewriting
history — squashing, recreating the initial commit, re-initialising the repo —
changes the root commit but does **not** orphan anything, because the stored ID
is what OpenCode keeps using. A project whose ID no longer matches its current
root commit is normal and healthy; on a long-lived machine most projects look
like that. Do not "fix" it. Relinking such a project makes OpenCode restore its
real ID on next launch, silently reverting the change and wasting the user's
time.

Sessions genuinely go missing when the stored identity is **lost** — `.git`
deleted and recreated, or a fresh clone — so OpenCode mints a second identity
for the same directory. The signature is two project rows claiming one worktree,
one holding all the sessions and one empty. That is what `relink` repairs.

**A project's location is a stored absolute path.** Moving or renaming the
directory outside OpenCode leaves that path dangling.

Directories that aren't git repos have no root commit, so their sessions live
under a catch-all project called `global`, separated only by directory path.

## How to operate

**Diagnose, recommend, and hand the command to the user. Do not run mutating
commands yourself.**

This isn't caution for its own sake — it's forced by how the tool works. Every
command that writes ends in `read -rp "Proceed? [y/N] "` with no `--yes` flag,
and the script runs under `set -euo pipefail`. Called from a non-interactive
tool, `read` hits EOF, fails, and the script aborts partway. Piping `y` in to
defeat that would silently strip the one safeguard standing between a typo and
a database holding every session the user has ever had.

So the division of labour is:

- **You run** `diagnose.sh`, `--help`, `--list`, `--dry-run`, and read-only
  `SELECT`s. All are safe and non-interactive.
- **The user runs** `relocate`, `move-sessions`, `split-project`, and `relink`,
  and confirms the prompts, in their own terminal.

Substitute the real absolute path of this skill directory for `$SKILL` in
every command you show — the user must be able to paste it unedited.

## Step 1 — Diagnose

Never map a symptom straight to a command; users describe what they see, which
routinely points at the wrong fix. "My sessions disappeared" is the same
sentence for a moved directory and a rewritten root commit, and those need
opposite repairs. Establish the actual database state first:

```bash
bash "$SKILL/scripts/diagnose.sh" <path>
```

It reports the directory's existence, its current root-commit ID, every project
row claiming that worktree, session counts, the `.git/opencode` cache value,
storage artifacts, and a verdict naming the likely command. It only reads.

With no arguments it lists every project and session count — useful when the
user isn't sure which path is involved, or when a path in the DB has drifted
(a `/private` prefix, a resolved symlink, a Drive or iCloud path).

Read its verdict, but confirm it against the numbers above it. The signal that
matters is **two project rows with the same worktree** — one holding the
sessions, one empty. A single row is healthy no matter what its ID is, even if
that ID bears no relation to the repo's current root commit.

Before recommending any repair, ask what the user actually cannot see. If their
history is present and their sessions open normally, there is nothing to fix,
whatever the IDs look like. Recommending a repair for a cosmetic mismatch costs
them a backup, a restart, and a change that will not stick.

## Step 2 — Pick the command

| What the diagnosis shows | Command |
|---|---|
| **Two** project rows claim this worktree; one holds the sessions, the other is empty | `relink` |
| `.git/opencode` disagrees with the project row in the database | `relink` |
| One project row whose ID differs from the current root commit | **nothing — this is normal** |
| Project row exists, directory is gone from disk | `relocate` — but see the trap below |
| Directory is fine; user wants it at a different path | `relocate` |
| Sessions belong to the wrong project; target already exists in OpenCode | `move-sessions` |
| Sessions belong to the wrong project; target is new, missing, or not a repo | `split-project` |
| Source is a non-git directory (sessions under `global`) | either move command; `global` can only be the source |

Two decisions people get wrong:

**`relocate` moves the directory itself.** It is not a way to tell OpenCode
about a move that already happened — it runs the `mv` for you and refuses to
start if the old path is gone. When someone has already renamed the folder, the
fix is to move it back first, then relocate properly:

```bash
mv <new-path> <old-path>
bash "$SKILL/scripts/opencode-relocate" relocate <old-path> <new-path>
```

Moving it back is safe: the database still describes the original path, so this
restores agreement rather than causing further damage.

**`split-project` when in doubt** between it and `move-sessions`. It handles
everything `move-sessions` does, and additionally creates the target project,
directory, and git repo when they don't exist. `move-sessions` fails outright
if the target has never been opened in OpenCode.

For moves, get the session IDs yourself before handing anything over — the
interactive selector needs a TTY and will fail for the user in some setups, and
`--session-ids` is reproducible:

```bash
bash "$SKILL/scripts/opencode-relocate" move-sessions <source> <target> --list
```

Read the **full IDs printed below the table**, not the table itself — those are
truncated to 12 characters and won't match. Use only root session IDs; child
and subagent sessions are rejected and move with their parent automatically.

Read `references/commands.md` for the command you selected before writing the
handoff. It has the exact validation errors, prompt sequence, and side effects
you need in order to describe what will happen accurately.

## Step 3 — Hand it over

Report in this shape. The goal is that the user understands what broke, runs
one command with no editing, isn't surprised by a prompt, and knows the way
back.

```markdown
## What's wrong
<plain-language cause, with the concrete numbers from the diagnosis —
 which IDs, how many sessions, what changed>

## Run this
```bash
<the exact command, absolute paths, quoted if they contain spaces>
```

## What you'll see
<the prompts in order and what to answer; the backup path it prints>

## If it goes wrong
```bash
cp ~/.local/share/opencode/opencode.db.<timestamp>.bak \
   ~/.local/share/opencode/opencode.db
```
```

Lead with `--dry-run` for `relink` — it prints every intended change and writes
nothing, so it costs one command to remove all doubt. Give the real command
immediately after so the user isn't left waiting on a second round trip.

Tell the user to quit OpenCode before running anything that writes, and give
them the check rather than just the instruction. A live instance keeps its own
in-memory view of the current project, so a repair can complete, self-verify,
print every check green — and then be silently undone seconds later when that
instance flushes its stale state back: the old project row reappears, sessions
re-point to it, and `.git/opencode` is rewritten. Nothing looks wrong at the
time, which is exactly why it needs pre-empting rather than detecting after.

Verify with `lsof`, not `pgrep`. `pgrep -f opencode` has been observed returning
zero matches while OpenCode was demonstrably holding the database open, which
hands the user a false all-clear:

```bash
lsof -t ~/.local/share/opencode/opencode.db   # must print nothing
```

`diagnose.sh` runs this check and warns automatically. After `relocate`, restart
from the new path.

## Things that will bite

| Behaviour | Why it matters |
|---|---|
| Mutating commands need an interactive `y`, no `--yes` exists | You cannot run them; hand them over |
| `--list` truncates IDs to 12 chars in its table | Use the full IDs printed underneath |
| Interactive session selector requires a TTY | Always `--list` then `--session-ids` |
| `relocate` performs the `mv` and needs the old path to exist | Already moved? Move it back first |
| Child/subagent session IDs are rejected | Pass root IDs; children follow their parent |
| `split-project` may ask 3 extra `[y/N]` questions | Tell the user, so they don't abort halfway |
| `global` can be a source, never a target | A target needs a real root commit |
| Clones of one repo share a project ID | Sessions can't be moved between them |
| A git repo with zero commits still counts as `global` | `git init` alone isn't enough; it needs a commit |
| An ID that differs from the current root commit is NORMAL | IDs are assigned once, not recomputed; relinking reverts on next launch |
| A running OpenCode can silently revert a completed repair | Check with `lsof` on the db, not `pgrep` — `pgrep` gives false all-clears |
| Undo/redo snapshots don't migrate | Everything else — messages, todos, titles — does |

## What's bundled

`scripts/opencode-relocate` is a pinned copy of the standalone CLI, v1.0.0 at
commit `f4fe420`. It's self-contained and needs only `sqlite3`, `git`, and
optionally `jq`. Invoke it through `bash` rather than relying on its executable
bit, which is lost when a skill is packaged and reinstalled.

`diagnose.sh` checks once a day whether upstream has moved and prints a
re-bundle hint if so. It never downloads or executes remote code — a tool that
rewrites a session database should be auditable and identical on every run,
and should keep working with no network.

Both scripts derive their paths from `$HOME`, so setting `HOME` to a scratch
directory sandboxes them completely for testing.
