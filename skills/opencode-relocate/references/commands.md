# opencode-relocate — command reference

Detail for each subcommand: arguments, flags, the interactive prompts you will
hit, validation errors, and exactly what gets touched. Read the section for the
command you selected in SKILL.md; you do not need the others.

Line references point into `scripts/opencode-relocate` (bundled v1.0.0).

## Contents

- [Shared behaviour](#shared-behaviour)
- [relocate](#relocate)
- [move-sessions](#move-sessions)
- [split-project](#split-project)
- [relink](#relink)
- [Restoring from backup](#restoring-from-backup)

---

## Shared behaviour

**Invocation.** Always `bash "$SKILL_DIR/scripts/opencode-relocate" <cmd> ...`.
Calling through `bash` avoids depending on the executable bit, which is lost
when a skill is packaged and reinstalled.

**Backups.** Every mutating command copies `opencode.db` plus its `-wal` and
`-shm` sidecars to a timestamped `.bak` before writing (`:65`):

```
~/.local/share/opencode/opencode.db.20260828_143022.bak
```

**Confirmation.** Each mutating command ends with `read -rp "Proceed? [y/N] "`
(`:1028`, `:1420`, `:1867`, `:2152`). Only a literal `y`/`Y` proceeds; anything
else exits 0 with "Aborted." There is no `--yes`/`--force` flag. Because the
script runs under `set -euo pipefail`, a closed stdin makes `read` fail and the
script aborts — which is why these commands are handed to the user rather than
run by the agent.

**Paths.** Arguments are tilde-expanded and resolved to absolute paths (`:86`),
so `~/Projects/x` and a relative path both work. Paths with spaces must be
quoted — this matters on macOS with Google Drive or iCloud paths.

**Preserved:** messages, tool calls, parts, todos, titles, timestamps,
summaries, and parent/child session relationships.
**Not preserved:** undo/redo snapshots, which are stored per-project rather
than per-session and cannot follow a session to a new project.

---

## relocate

```
opencode-relocate relocate <old-path> <new-path>
```

Moves a project directory on disk and updates every OpenCode reference to it.

### The critical misconception

`relocate` performs the `mv` **itself** (`:1049`). It is not a "tell OpenCode
where I already put it" command. It validates that `<old-path>` still exists
(`:959`) and aborts otherwise.

So when a user says "I already renamed the folder and now my sessions are
gone", `relocate` cannot be run as-is. They must move the directory back to its
original path first, then run `relocate` to do the move properly:

```bash
mv ~/Projects/new-name ~/Projects/old-name
bash .../opencode-relocate relocate ~/Projects/old-name ~/Projects/new-name
```

Moving it back is safe: OpenCode's records still describe the original path, so
this restores consistency rather than breaking anything further.

### Validation, in order

| Check | Error | Line |
|---|---|---|
| `<old-path>` exists | `Old project path does not exist` | `:959` |
| paths differ | `Old and new paths are identical` | `:964` |
| parent of `<new-path>` exists | `Parent directory of new path does not exist` | `:971` |
| `<new-path>` does not exist | `New path already exists` | `:976` |
| a project row has this worktree | `No OpenCode project found with worktree` — then prints all known projects | `:984` |

That last error is a useful diagnostic in itself: it dumps `id, worktree` for
every project, which reveals whether the path is off by a symlink or a
`/private` prefix.

### What it changes

1. Backs up the DB and the project JSON
2. `mv <old-path> <new-path>`
3. `project.worktree` in SQLite
4. `session.directory` for every session in the project
5. `worktree` inside `storage/project/<id>.json`, when present
6. Verifies each change

The project ID does **not** change — it is derived from the root commit, which
a move does not affect.

### Afterwards

Any running OpenCode session for that project is now pointing at a path that no
longer exists; restart from the new location:

```bash
cd <new-path> && opencode
```

---

## move-sessions

```
opencode-relocate move-sessions <source-path> <target-path> [--list] [--session-ids IDS]
```

Reassigns selected sessions from one project to another. **Both projects must
already exist** in OpenCode — the target must have been opened at least once.
If it hasn't, use `split-project` instead.

### Always use --list then --session-ids

The default interactive checkbox selector requires a TTY and hard-errors
without one (`:531`):

```
[ERR]   Interactive mode requires a terminal (stdin is not a TTY).
[ERR]   Use --session-ids to provide session IDs non-interactively.
```

So the reliable two-step is: `--list` to read the session IDs, then
`--session-ids` to act on the chosen ones.

### Reading --list output

The table truncates IDs to 12 characters plus an ellipsis (`:457`) — those
values are **not usable**. Below the table the command prints the full,
untruncated IDs (`:1355`); use those:

```
  #    ID             Title                          Created
  1    ses_abc123def...  Refactor the parser          2026-08-01 10:22

  Total: 2 root session(s)

  1. ses_abc123def456789
  2. ses_def456abc123789      <- copy these
```

### Session ID rules

- Must match exactly — no prefix matching (`:1388`).
- Must belong to the source project, else
  `Session <id> does not belong to the source project` (`:1394`).
- Must be **root** sessions. Passing a child/subagent ID is rejected (`:1398`):
  `Session <id> is a child/subagent session (parent: <id>)`.
  Children move automatically with their parent (`:795`), so you only ever list
  the parent.

### Non-git sources

If the source is not a git repo, its sessions live under the `global` project.
The command filters `global` by directory prefix (`:352`) so you see only the
sessions for that path, not every global session everywhere.

`global` can never be a **target** — a target needs a stable root-commit ID.

---

## split-project

```
opencode-relocate split-project <source-path> <target-path> [--list] [--session-ids IDS]
```

Same as `move-sessions`, except the target does not need to be an existing
OpenCode project — the entry is created if missing.

### Choosing between the two

| Situation | Command |
|---|---|
| Target already opened in OpenCode | either |
| Target never opened in OpenCode | `split-project` |
| Target directory does not exist | `split-project` |
| Target is not a git repo / has no commits | `split-project` |
| Source is a non-git directory | either |

When unsure, `split-project` is the safe choice: it handles the
already-exists case identically.

### Extra prompts

Beyond the final `Proceed? [y/N]`, this command can ask up to three more
questions, each requiring a `y`. Warn the user so they aren't caught out:

1. **Create target directory?** (`:1614`) when it doesn't exist → `mkdir -p`
2. **Initialize git in target directory?** (`:1658`) when it isn't a repo → `git init`
3. **Create initial commit?** (`:1690`) → `git commit --allow-empty -m "init"`

Prompt 3 is deliberately separate from prompt 2, and prints the repo's current
`user.name` / `user.email` first (`:1678`). This is so the user can answer `N`
and set credentials before the commit is authored — the initial commit is what
determines the project ID permanently, so it is worth getting the author right.

A git repo with no commits still resolves to `global` (`:148`), which is why a
commit — not just `git init` — is required.

### Constraint: clones share an ID

The project ID is the root commit hash, so two clones of one repository have
the same ID. You cannot split or move sessions between them; the tool cannot
tell them apart. The exception is when the source is `global`, where sessions
are distinguished by directory instead.

---

## relink

```
opencode-relocate relink <path> [--dry-run] [--old-id ID] [--new-id ID]
```

Repairs a project whose root commit changed. This is the fix for "my sessions
vanished after I squashed/reset/rebuilt history".

### Why this happens

OpenCode identifies a project by the hash of its first root commit
(`git rev-list --max-parents=0 HEAD | sort | head -1`, `:148`). Anything that
rewrites that commit — squashing all history, `git update-ref -d HEAD` followed
by a fresh commit, re-initializing a repo — produces a new hash. OpenCode then
sees an unfamiliar project and shows no history, while the old project row and
all its sessions remain in the database, orphaned but intact.

Nothing is lost; the sessions are simply attached to an ID nothing points at
any more.

### Always preview first

`--dry-run` prints every intended change and writes nothing. Recommend it as
the first command, then the same command without the flag.

### ID auto-detection

- **New ID** — derived from the repo's current root commit. Fails with
  `Could not derive a project ID from git` if the repo has no commits (`:2039`).
- **Old ID** — the project row whose `worktree` matches `<path>` but whose ID
  differs from the new one, tie-broken by session count (`:2054`); failing
  that, the value cached in `.git/opencode` if it exists in the DB (`:2056`).

Pass `--old-id` / `--new-id` only when auto-detection picks wrong, which mainly
happens when several project rows share a worktree.

### Merge vs. create

If a project row for the new ID already exists — the usual case, because
reopening OpenCode after the reset creates one — the old sessions are **merged**
into it and the old row is deleted. Otherwise the old row is copied to the new
ID. Either way you end with one project holding all the sessions.

### What it changes

1. Backs up the database
2. Re-points `session`, `workspace`, and `permission` rows to the new ID
3. Creates or merges the `project` row, then deletes the old one
4. Migrates `storage/project/<id>.json` and `storage/session/<id>/`
5. Rewrites the `.git/opencode` cache to the new ID
6. Verifies the migration

Session `directory` values are untouched — only the project ID changes. If the
directory *also* moved, that is a separate `relocate`.

### Already-linked case

If the DB is already on the new ID, the command reports
`Project is already linked to <id>` and still repairs a stale `.git/opencode`
cache if one is present (`:2073`). Running it when nothing is wrong is
therefore harmless.

---

## Restoring from backup

Every mutating run prints its backup path. To roll back, stop OpenCode, then:

```bash
cp ~/.local/share/opencode/opencode.db.20260828_143022.bak \
   ~/.local/share/opencode/opencode.db
```

If `-wal` / `-shm` backups were made alongside it, restore or delete them to
match — a stale WAL against a restored DB can reintroduce the changes you were
trying to undo.

Note that restoring the database does **not** undo a `relocate`'s directory
move; reverse that with `mv`.
