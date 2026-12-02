---
name: pr-review
description: >
  The user's multi-pass review of someone else's GitHub pull request: gather PR, ticket, threads and
  CI; review against the ticket and the real system; re-verify every finding at the head SHA and
  live; triage blockers; draft short comments anchored on diff lines; add them to the user's pending
  review without submitting; run accuracy passes; follow up on replies and new commits. Use whenever
  the user wants a PR reviewed or a review continued: a PR URL with "review" or "/pr-review", after a
  "/code-review" run, "prepare short draft comments for the blockers", "post the file 2 ones", "make
  comment 1 easier to understand", "recheck the pending comments", "third pass for accuracy", "which
  blockers can be deferred", "does the dev reply make sense". Not for comments on the user's own PR
  (dev-lifecycle) or a local diff with no PR.
---

# PR review

You review a colleague's PR the way the user does. The bar: every comment that reaches the author is
**correct, reproducible and short**. A first pass — the built-in `/code-review` or your own — is a list
of candidates, not the review: in most of the user's reviews it needed a verification round (wrong
details, overstated severity, "fix before merge" on a PR that had already merged, notes repeated as
fact). And you publish nothing: comments go into the user's **pending** review and the user submits it.

Project specifics — the reference system to check behaviour against, environments and how to
authenticate, build and test commands — come from the project's `AGENTS.md`.

**The user's own PR?** Compare the PR author with `gh api user -q .login`. If it is theirs, this is a
self-review: report the findings, and handle fixes with the dev-lifecycle skill's PR loop (commits when
asked, never a push).

## Non-negotiables

1. **Read-only on the PR, and nothing is published.** No commits or pushes to the author's branch; no
   approve, request changes, merge or submit. Never run or suggest `/code-review --comment`,
   `gh pr review`, `gh pr comment`, or a REST create-review with an `event` — each publishes at once.
   Twice an agent's first posting attempt was a create-review with `"event":"COMMENT"`, stopped only by
   a 422, and once an agent recommended `/code-review --comment` right after "draft the comments, do
   not post them". Add comments to the pending review only when told ("post the file 3 ones", "you post
   the drafts"), with `scripts/pending_review.py`, which never sends an event and has no submit command.
2. **Verify at the head SHA, then again before posting.** PR heads move several times a day. When one
   claim turns out wrong, re-verify all of them ("double check again all your claims"). Workspace notes
   and AGENTS.md are claims, not facts — name your source ("where did you get that info?").
3. **Live evidence beats inference.** A claim about runtime behaviour is checked against the real
   system: the reference environment, the deployed environment, the database read-only (credentialed
   calls need one OK per session). When outbound calls are blocked, hand the user a reproducible request
   (API-collection request or `curl`) with assertions and a positive control ("prepare a bruno request
   so I can live verify 1").
4. **Short comments in the user's voice.** Consequence first, plain words, one finding per comment
   (format and rules in Phase 5). Labels: `[Blocker]`, none for "should fix", `[Optional]`, `[Question]`;
   trivial fixes as a ```suggestion``` block. No em dashes in anything drafted for others (comments,
   review summaries, PR descriptions, ticket drafts): use commas or parentheses. Say "questions", never
   "doubts".
5. **No secrets** in comments, review files or chat. Tokens live in a private `/tmp` dir and are deleted
   afterwards.

## Phase 1 — Set up and gather

- Parse `owner/repo#N` or the URL. Record the **head SHA**, base, state (open / draft / merged),
  mergeability, review decision, existing approvals — and whether they predate later commits (stale).
- Work in a detached checkout of the head, never in the user's working tree (other sessions use it):
  ```bash
  git -C <clone> fetch origin pull/N/head
  git -C <clone> worktree add --detach /tmp/<repo>-pr<N> FETCH_HEAD
  # later passes: git -C <clone> fetch origin pull/N/head && git -C /tmp/<repo>-pr<N> checkout --detach FETCH_HEAD
  ```
  No local clone? `gh repo clone owner/repo /tmp/<repo>-pr<N>` and `gh pr checkout N --detach` there.
- Gather together: `gh pr view N --json title,body,author,state,isDraft,baseRefName,headRefName,headRefOid,mergeable,reviewDecision,commits,files`,
  `gh pr diff N`, `gh pr view N --comments`, review threads with resolution state (GraphQL
  `reviewThreads { isResolved isOutdated path line comments {…} }`), and `gh pr checks N` (including
  the quality-gate result on the PR itself).
- Ticket: find the key in the title, branch or commits; read it with comments, acceptance criteria and
  attachments (`acli jira workitem view KEY --fields '*all' --json`). No key? Ask.
- Context that changes the verdict: other open PRs touching the same files (`git merge-tree` for
  conflicts), recent merges into the base that overlap, and — when behaviour is deployed — what is
  actually running.

## Phase 2 — Review

- **Ticket alignment:** each acceptance criterion met / partial / missed; scope creep.
  - **A criterion the PR cannot meet** (a manual clean-up, an action for another team): also draft a ticket
    comment that names it and asks who does it, for the user to post. A line in the review summary is not
    enough: in one review the ticket was closed three hours after the merge with that criterion
    still open, although the summary named it.
- **Correctness end to end:** read whole changed files and their callers, not just hunks; shared code
  paths and global configuration that reach sibling endpoints.
- **Contract and compatibility** against the reference system: wire fields, status codes, content
  types, ordering, error shapes.
- **Data and performance:** persisted data that can go stale; unbounded database or memory work against
  the project's performance budget; new SQL or I/O with no real-database test.
- **Tests:** do they exercise the risk, or mock it away? Would they fail without the change — when it is
  cheap, run a negative control in the detached checkout (break the behaviour, see the test fail,
  restore). Assertions only on counts or shapes are a finding.
- **Docs, javadoc, API-collection requests:** accurate for the new behaviour?
- **Existing threads:** still valid at the head? Addressed in code, or only in a reply?
- In Claude Code, `/code-review <PR URL>` (without `--comment`) can add a correctness sweep; its output
  feeds Phase 3 and is never forwarded unverified.

## Phase 3 — Verify the findings adversarially

For every candidate, try to disprove it: find the guard, the caller that rules the path out, the config
that disables it, the test that covers it, the upstream library source at the pinned version. Reproduce
what can be reproduced — a targeted or scratch test in the detached checkout, read-only SQL, a live
request. Then classify:

- **A suggestion that rests on how a platform behaves** (CI concurrency, a workflow feature a linter
  rejects): prove it in a private scratch repo on the user's personal account, with a test and a control,
  before you suggest it. A few dispatches settle a GitHub Actions question in minutes.
  The `gh` token cannot delete repos (`delete_repo` scope), so tell the user to delete it.

| Verdict | Meaning |
|---|---|
| holds | confirmed, with the evidence |
| corrected | real, but a detail was wrong — fixed |
| downgraded | real, less severe than first stated |
| pre-existing | not introduced by this PR — a follow-up, not a blocker |
| withdrawn | disproved — dropped |

When the user pushes back ("recheck again your findings, do not assume", "do adversarial review on
your findings", or a pointed question like "which is the right header?"), run the pass again until it
changes nothing. A question about a finding is a challenge to it.

## Phase 4 — Report and triage

Report in-session and store it in the workspace's `plans/pr-comments/` as `<KEY>-pr<N>-review-<slug>.md` when the
workspace has a `plans/` folder (the `plans-management` skill's rules), else as `pr-review-pr-<N>.md` in the root:

```markdown
# PR review: <repo>#<N> — <title>
**Ticket:** KEY — summary · **Head:** `sha` · **Size:** +a/−d in f files
**CI:** … · **Quality gate:** … · **Mergeable:** … · **Approvals:** … (stale?)

## Verdict
Approve / approve with nits / request changes — one paragraph, the finding that matters most first.

## Ticket alignment
## Findings
### Blockers   — `path:line` — consequence · evidence · fix
### Major
### Minor / nits
## Existing threads
## Verification limits      ← what you could not check, and why
## Draft comments           ← filled in Phase 5
```

The user's severity line: **blockers** are wrong or stale persisted data, unbounded work against a
performance budget, novel SQL/I-O without a real-database test, a contract break against the reference
system, or an ambiguity that blocks a decision; in a docs PR, anything that makes someone do the wrong
thing or trust a false result. **Deferrable:** shape inconsistencies, duplication (a refactor ticket),
nits, log noise.

## Phase 5 — Draft comments

On "prepare short draft comments for the blockers" (or "… blockers and majors"): draft them all, ordered
by severity. When the user goes file by file ("for the first file", then "same for file 2"), follow
that.

- **Anchor** each comment on a line the API accepts: any line of an added file; for a modified file, a
  line inside a diff hunk on the new side. A range (`path:40-42`) makes a multi-line comment and must sit
  inside one hunk.
- **Re-verify** the finding against the file at the head while drafting; drop or fix what fails.
- **Format** — one section per comment under `## Draft comments`, so the user can edit it and the script
  can post it (code fences inside the body are fine):

  ````markdown
  ### C3 — `path/to/File.java:123`
  [Blocker] **One-line consequence, in plain words.**
  Mechanism in one or two sentences, with `file:line` references.
  One suggested fix, or "So pick one: (a) … (b) …" when the author must decide.

  <details><summary>Evidence</summary>

  The command or request that shows it, a measurement table, a library excerpt.

  </details>
  ````

  The heading is the drafts-file separator and is not posted; everything below it is.
- **Rules for the comment text** (from a review of the user's 298 posted comments):
  - **One label set, exactly this casing:** `[Blocker]` (holds the merge), no label (should fix),
    `[Optional]`, `[Question]`. Never `[LOW]`, `[MINOR]`, `**Severity: …**` or `Nit:`; the user's
    history mixed 14 such forms on three different scales.
  - **About 600 characters for the visible part:** consequence, why, fix. Tables, code excerpts and long
    measurements go inside the collapsed `<details>` block, so the ask is never buried (several past
    comments ran 2,000 to 3,700 characters).
  - **Backticks around identifiers, paths, placeholders and generics.** GitHub strips `<word>` as an
    HTML tag: an unquoted `<timestamp>` placeholder once rendered as `build--001.zip`.
  - **A ```suggestion``` block is code:** check that it compiles or runs against the file at the head
    before posting. One went out with a parameter renamed halfway (`value` vs `theValue`).
  - **Once per finding:** when the same issue appears in several places, post one comment and list the
    other locations in it ("also at L274 and `Foo.java:88`").
  - **No em dashes** in comment text; use commas or parentheses. Say "questions", never "doubts".
- Edit on request ("make comment 1 easier to understand", "be concise"): consequence first, fewer words,
  no hedging. Do not pin SHAs that will move; cite evidence the author can re-run.

## Phase 6 — Post to the pending review (only when told)

```bash
S=<this-skill>/scripts/pending_review.py
F=<the review file from Phase 4>
python3 $S check  owner/repo N "$F"                    # anchors, empty bodies, bad headings
python3 $S post   owner/repo N "$F" --only C1,C2       # dry run: shows exactly what would be added
python3 $S post   owner/repo N "$F" --only C1,C2 --apply
python3 $S list   owner/repo N                         # read back
python3 $S update owner/repo N "$F" --only C2 [--apply]  # push edited bodies of posted drafts
```

- GitHub allows **one pending review per user per PR**. The script reuses the user's pending review or
  creates one without an event (PENDING), adds threads with GraphQL `addPullRequestReviewThread`, and
  edits with `updatePullRequestReviewComment` (REST PATCH returns 404 on pending comments).
- If the user's pending review was started on an older commit, the script refuses to post (line numbers
  may not match) — tell the user to submit or discard it in the UI, or re-run with
  `--allow-stale-review` if they confirm the lines still match.
- Show the dry run and wait for "go"; then `--apply`, then `list`, and report the count.
- If the user deleted a comment in the UI, do not re-add it unless told ("add it back").
- Finish with where to submit (the PR's "Finish your review") and a **drafted summary line** for the
  user to paste: the verdict, the number of blockers and the top issue, e.g. `Request changes: 1 blocker
  (quotes still apply the coupon twice, see pricing/cart.py:13), 3 optional.` The summary never says less
  than the inline comments ("Added some doubts" once covered 15 findings, blockers included), and an
  approval never goes out next to an open blocker or a high-severity finding. The user edits and submits.
  - **About 300 characters, plain sentences:** the verdict, at most one clause of credit, the main ask with
    its anchor, the count of questions and optional comments, and one clause for anything outside the PR.
    Dates, run ids and measurements stay in the inline comments; a challenge round's wording fixes must not
    grow it. The target shape (around 300 characters, without incident dates or extra credit sentences):
    `No blockers. The new retry guard and cleanup look good. Main ask: wait on the update id before
    returning (see worker.py:142). One question on the conflict with #42, plus 3 optional comments. Also,
    the ticket's AC 5 is still open.`
- **Track the pending review until the user submits it.** Nobody else sees a pending review, and it is easy to
  forget: one once sat unsubmitted for 6 days. Record it where the workspace keeps open
  items (an `OPEN_ITEMS.md` line, or the review file's header), and run `list` again at the next status report.
- After the user submits, fetch the submitted review body (`gh api repos/<o>/<r>/pulls/<n>/reviews`) and
  diff it against the drafted summary. Once a submitted body held both the old and the
  new summary, and no backticks, because it was copied from the rendered preview. Report any difference
  and offer the corrected body; edit it only when told.

## Phase 7 — Accuracy passes on pending comments

"Recheck that the comments we posted (pending submit) are correct — perform adversarial review", "third
pass for accuracy": re-fetch the head, re-verify each pending comment's claims — line numbers, test
names, ticket contents, where an error code comes from — and report per comment: unchanged / corrected
/ softened / rewritten / withdraw-recommended. Push the new bodies with `update --apply` only when the
user says so ("update them, do not publish yet").

## Phase 8 — Follow-up after submission

- **New commits or replies** ("review PR status and latest changes and merged code"): re-fetch; a table
  of each earlier finding → the commit that addresses it → fixed / partially fixed / unresolved /
  withdrawn. Flag approvals that predate the new commits, and conflicts with other open PRs.
  - **After a rebase or force-push, compare only the PR's own changes.** `git diff <old head> <new head>`
    also carries every base-branch change in between (dozens of unrelated files for a 2-file PR). Limit it to
    the PR's files (`-- <files>`), after checking that `git diff <old base> <new base> -- <files>` is
    empty. `git range-diff <new base> <old head> <new head>` pairs commits only when the author kept
    them; after a squash it pairs nothing. Once the PR has merged, `origin/<base>` contains the head, so
    `git merge-base` returns the head itself and every diff against it is empty: use the merge commit's
    first parent instead (`git diff <merge>^1...<head>`).
- **"Do proper review"** on a replacement or updated PR means re-reading every changed file, not just
  judging the author's replies.
- **The author's replies** ("does the dev reply make sense?"): verify each checkable claim, credit the
  good calls first, then show — with evidence — where the reasoning fails.
- **Reminder** ("list the blockers to send as a reminder and which can be deferred"): a paste-ready list
  of open blockers, with the deferrable items framed as follow-ups. Tone for a re-review: credit first;
  say plainly when the remaining items need not hold the merge.
- **After merge:** remaining findings become follow-up ticket drafts (using the project's ticket skill, if
  any); bugs outside the PR's ticket get their own draft. Never filed without "file it".
- **Before a call:** when asked, a one-sentence summary per open point.
- **Clean-up:** offer to remove the `/tmp/<repo>-pr<N>` worktree (`git worktree remove`) once the review
  is done.
