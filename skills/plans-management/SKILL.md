---
name: plans-management
description: >-
  Sets up and maintains a workspace's plans/ folder (plans, handovers, Jira ticket and comment drafts), where the
  folder a file sits in is its status and file names follow a fixed pattern. Load it first for any task that
  checks or changes those files, even a one-line ask: is a plan stale; re-check plans or pending tickets against
  Jira, the code or merged PRs, also after a review of develop or recent merges; after a merge, which plans,
  drafts or AGENTS.md notes need updating; before drafting a ticket, spike or plan, does one already exist; what
  was filed or posted; mark a draft filed, posted, dropped or done; sort loose plan, ticket or comment files into
  plans/, dry run included; set up the layout or run its check. Not for writing, challenging or implementing a
  plan (dev-lifecycle), filing or posting to Jira (a project ticket-filing skill, atlassian-cli), or reviewing a PR
  (pr-review).
---

# Plans management

A workspace keeps its plans, handovers, Jira drafts and PR-comment drafts in `plans/`. Where a file sits says what
state it is in, because a draft's own "draft, not filed" header goes stale. This skill sets the layout up, sorts
loose files into it, finds existing drafts before new ones are written, re-checks open files against Jira and the
code, and moves a file when it is filed, posted, dropped or done.

After any change, run the check from the workspace root:
`python3 <this skill's folder>/scripts/plans_check.py` (Check, below).

Outward actions stay the user's: nothing here files, posts, comments, transitions or commits. Live Jira and GitHub
reads need the user's OK once per session.

## The rules

- `plans/` holds plans, handovers, Jira drafts and PR-comment drafts. **The folder is the status:** a draft's own
  "draft, not filed" header goes stale, so trust the folder, and check Jira before trusting either.
- **Naming:** `<KEY>-<kind>-<slug>.md` when the file belongs to a ticket (its *current* key, so
  `find plans -name '<KEY>-*'` finds everything on it), else `<kind>-<slug>.md`; lowercase, hyphens, no spaces.
  The slug is required and says what the file is about in 2 to 5 words. Kinds: `plan`, `handover`, `followups`,
  `ticket`, `comment`, `update`, `review`, `reply`, `description`. PR files insert the PR number:
  `<KEY>-pr<n>-<kind>-<slug>.md`. A companion file (a script, a test, a deck) starts with its draft's name,
  `<draft>-<what>.<ext>`, and moves with it.
- `plans/*.md`: **open** plans, handovers and message drafts, each with a dated status line near the top
  (`**Status (checked <date>):** …`). Re-check it before trusting it.
- `plans/done/`: plans whose work shipped or was superseded. A plan moves here once nothing in it is left to do;
  split any leftover into its own open plan first.
- `plans/jira-tickets/{pending,created,dropped}/`: drafts of **new** tickets (`ticket-<slug>.md`). Once the ticket
  exists, the draft moves to `created/`, renamed `<KEY>-ticket-<slug>.md`, with the first line
  `Filed <date> as <KEY>`. A draft that will never be filed moves to `dropped/` unrenamed, with the first line
  `Dropped <date>, never filed: <why>`.
- `plans/jira-updates/{pending,posted,dropped}/`: comments and field edits on **existing** tickets,
  `<KEY>-<comment|update>-<slug>.md` (`update` if any field changes). Once on the ticket, the file moves to
  `posted/` with the first line `Posted <date> on <KEY> as comment <id>` or `Applied <date> to <KEY>: <field>`. A
  draft overtaken before posting moves to `dropped/`: `Dropped <date>, never posted: <why>`.
- `plans/pr-comments/`: PR review drafts, replies and PR descriptions, `<KEY>-pr<n>-<kind>-<slug>.md`, one folder;
  later review rounds append to the same file. Once settled, the first line says `Posted <date> as <link>` or
  `Never posted (<date>): <why>`.
- **Several sessions edit these files at the same time.** Check a file's mtime right before editing it, re-read it
  if it changed, and leave a file another session is working on to that session. After moving or renaming a file,
  fix every pointer to its old name; a history mention keeps the old name and gains "(filed as <KEY>)" or
  "(now `<new path>`)". Then run the check.

## The pointer

A workspace's `AGENTS.md` (or `CLAUDE.md`) gets only these lines, never a copy of the rules:

```markdown
- `plans/` (plans, handovers, Jira and PR-comment drafts; its folders are their status): load the
  `plans-management` skill before creating, moving or renaming anything there, and follow it.
- Before drafting a ticket or plan, search `plans/` and Jira for one that already covers it; update that one.
- Leave a file another session is editing to that session: check its mtime first; report what is stale in it.
```

## Set up (a workspace without the layout)

1. The root is the folder agents start in, not a repository under it. The guidance file is the root `AGENTS.md`
   (edit it, not a `CLAUDE.md` that links to it), else `CLAUDE.md`. With neither, ask; offer a new `AGENTS.md`
   and, in the root only, `[ -e CLAUDE.md ] || ln -s AGENTS.md CLAUDE.md`. Never run a script that links every
   `AGENTS.md` below the root.
2. In a git root, append `/plans/` to the file `git rev-parse --git-path info/exclude` names, unless the user says
   to commit plans.
3. `mkdir -p plans/{done,jira-tickets/{pending,created,dropped},jira-updates/{pending,posted,dropped},pr-comments}`
4. Add the pointer to the guidance file.
5. Offer `JIRA_TICKETS.md` from the index skeleton below; Recheck keeps it current.
6. Run the check; if it lists strays (W1), offer Sort. Gate: what was created, and the check output, clean.

## Sort (loose files into the layout)

1. Candidates: the check's strays, plus folders that hold plans under another name (`reviews/`, `docs/plans/`).
   Read only each file's first lines; credential files can sit nearby.
2. Classify each: its kind; a key only where the file's own header names its ticket; its state from Jira, never
   from its header (a ticket draft: search for the ticket; a comment: read the ticket's comments; a plan: its
   ticket's status, merged PRs and the code on the integration branch).
3. Dry run, then stop for "apply":
   - one tree with the final names, `old → new` with the evidence per file (`→ ABC-123, filed 2026-08-20`), and
     deletions (empty files, duplicates after a diff);
   - every reference each move breaks, from a grep of the whole workspace for each old path and bare name, with
     the check's skip list and binary files skipped (`grep -rnIF`). Mark each hit a pointer (fix it), a history
     mention (append "(filed as <KEY>)" or "(now `<new path>`)") or content to ask about (a document for others,
     a deck's source);
   - companion files move with their draft; folders of non-text artifacts (`.venv`, PDFs, per-ticket folders)
     stay unless the user asks.
4. Apply: `mv -n` per file; fix the pointers and annotate the history mentions; replace stale headers with a
   dated stamp checked against Jira today; run the check, expecting it clean. Gate: counts moved, renamed and
   deleted, pointers fixed, the check output, decisions left.

## Recheck (the whole folder, one file, or the files naming a PR number or ticket key)

1. **Owners.** Ask which files other sessions are working on, and note the start time. Those files, and any file
   changed after the start, are not edited; their stale points go to the report and the handover.
2. **Facts, once.** The baseline is the previous sweep's "Facts as of <date>" in its handover, else the newest
   status date. Establish what changed since: the integration branch head (after `git fetch`), the PRs merged,
   and the tickets created, closed or moved (`acli jira workitem search --jql "key in (…)" --fields
   key,status,summary,assignee --csv`; check that the first line is the CSV header, since a failed call prints
   one error line). `plans_check.py --list` gives every file's key and stamp. Write the facts as one block.
3. **Snapshot.** `S=$(mktemp -d) && cp -Rp plans "$S/"`; before reporting, review every edit with
   `diff -ru "$S/plans" plans`. macOS clears `/tmp` on reboot, so the review happens in the same session.
4. **Open plans in scope.** Header claim vs Jira vs merged PR vs code gives shipped, waiting on someone, partly
   done, not started or superseded; a plan's own end condition ("move to done after the demo") counts. Re-date
   every file verified: `**Status (checked <today>):** <one line>`, and in the same edit bring the plan's item
   list and its "Next" line in step with that line, so the plan never contradicts itself. Shipped or superseded:
   split the leftovers into a new open plan, then move it to `done/`.
5. **Pending drafts.** Filed meanwhile, by anyone: move to `created/` with `Filed <date> as <KEY> (by <who>, not
   from this draft)`. Overtaken: `dropped/`. A draft that waited on a merge that happened is ready to file; say so.
   Pending updates already on the ticket go to `posted/` with the comment id.
6. **Facts a draft cites** (branch heads, versions, environment state): re-check and fix in place, dated. P1
   findings: fix each pointer; append "(filed as <KEY>)" to a history mention. Decisions are not changed; they go
   to the user.
7. **`JIRA_TICKETS.md`**, if present: two queries, `reporter = currentUser() ORDER BY created DESC` and the same
   for `assignee`, each with `--paginate`; keep the topic groups; write the new snapshot date.
8. **Large sweeps** use parallel agents, each given the facts block ("use these facts, do not re-derive them")
   and one contract:
   - a **read-only checker**: no edits, no git state change, no posting;
   - a **sole editor of one file**: only that file; it checks the file's mtime is still the value given, and stops
     if it changed;
   - a **group editor**: only its listed files; it skips and reports any file changed after the start.

   When an agent calls another agent's file stale, re-read the file before acting.
9. **Gate.** Report the integration branch's status, a table per class, the files skipped with their stale
   points, and the actions that are the user's (ticket transitions, merges). Then ask the decisions and open
   items as questions with context, up to 4 per round, and apply the answers through agents given only their own
   decisions. A sweep that spans sessions keeps a handover: facts as of the date, what the session did, decisions
   applied, open work in order.

## Find (before drafting anything new, and for lookups)

1. By key: `find plans -name '<KEY>-*'` lists a ticket's plan, drafts, updates and PR files.
2. By topic: `grep -rliE '<topic words>' plans` over open, pending, created and dropped files; read the hits'
   headers. Search for the subject's own terms (the class, endpoint or error), not only file names: whoever wrote
   a draft chose its slug.
3. In Jira: search by summary words and recent dates.
4. Report the matches. When a pending draft or a ticket covers the subject, update that one instead of starting
   another.
5. "What did we file or post": `plans_check.py --list`, the `jira-tickets/created` and `jira-updates/posted` rows,
   newest first; build links from each row's key and its stamp's comment id
   (`https://<site>/browse/<KEY>?focusedCommentId=<id>`).

## Move (one transition, after "file it", "post it", "drop it" or "it's done")

| Event | From | To | Rename | First line |
|---|---|---|---|---|
| Ticket filed | `jira-tickets/pending/ticket-<slug>.md` | `jira-tickets/created/` | `<KEY>-ticket-<slug>.md` | `Filed <date> as <KEY>` |
| Comment posted, field applied | `jira-updates/pending/` | `jira-updates/posted/` | none | `Posted <date> on <KEY> as comment <id>`, `Applied <date> to <KEY>: <field>` |
| Never to be filed or posted | `…/pending/` | `…/dropped/` | none | `Dropped <date>, never filed\|posted: <why>` |
| PR comment settled | `pr-comments/` | stays | none | `Posted <date> as <link>`, `Never posted (<date>): <why>` |
| Nothing left in a plan | `plans/` | `plans/done/` | none | the status line: the merged PR and date, or what superseded it |
| Ticket renumbered | anywhere | stays | the new key | none |

A companion (`<draft>-<what>.<ext>`) moves and renames with its draft. Every stamp keeps the ticket key and, for a
comment, its id. Then grep the guidance file and `plans/` for the old name
(`grep -rnF '<old name>' <guidance file> plans`), fix each pointer, append "(filed as <KEY>)" or
"(now `<new path>`)" to each history mention, and run the check.

## Check

`python3 <this skill's folder>/scripts/plans_check.py [root]` prints one finding per line, each with its fix, and
exits 1 on an error. **Clean** means no error and no T1, B1 or P1. `--list` prints the inventory (state, key,
kind, checked date, stamp, path); `--selftest` runs the script's own cases.

| Code | Level | Finds |
|---|---|---|
| T1 | warn | a folder of the tree is missing |
| N1 | error | a `.md` under `plans/` whose name breaks the rule |
| N2 | warn | a non-`.md` file not named after a draft in its folder |
| K1 | error | a file in `created/` or `jira-updates/` without a key (warn: a key on a pending ticket draft) |
| S1 | error | a pending file holding a stamp |
| S2 | warn | a `created/`, `posted/` or `dropped/` file without a stamp in its first 10 lines |
| D1 | warn | an open file whose newest date is more than 14 days old, or that holds none |
| P1 | warn | a pointer to a file that moved, unless its paragraph already names the new path or the key it gained |
| W1 | warn | a plans-like file at the workspace root |
| B1 | warn | a guidance file without the pointer |

A stamp is a line, after leading `>`, `#`, `*`, `_` and spaces, that starts with `Filed <date>`, `Filed as <KEY>`,
`Posted <date>`, `Posted on <KEY>`, `Applied <date>`, `Applied to <KEY>`, `Applied: <KEY>`, `Dropped <date>`,
`Never posted` or `Not filed from this draft`, in any case.

## Index skeleton

`JIRA_TICKETS.md` at the workspace root, offered at Set up:

```markdown
# Jira tickets

Live lists: [Reported by me](https://<site>/issues/?filter=-2) · [My open issues](https://<site>/issues/?filter=-1).
Statuses below are a snapshot from **<date>**; the filters are live.
Local plans and drafts for a ticket: `find plans -name '<KEY>-*'`.

## Reported by me
### <topic>
| Ticket | Summary | Status |
|---|---|---|

## Assigned to me, reported by others
```

## Gotchas

- Trust Jira over a header, and the folder over both.
- A grep with no output is not clean until its exit status and stderr say so; a grep over a missing path looks the
  same as one that found nothing.
- zsh: pass path lists as arrays (`F=(a b); mv -n -- "${F[@]}" …`), quote paths with spaces, and write `${VAR}`
  before a `:` (zsh reads `$VAR:t` as a modifier).
- On a case-insensitive file system a case-only rename needs a temporary name in between.
- Name files under the ticket's current key; old keys redirect in Jira but not in `find`.
- Read only the headers of files that sit near credentials.
