---
name: dev-lifecycle
description: >
  The user's own end-to-end workflow for their Jira tickets, bugs and sub-tasks, with their rules
  built in: decision gates, live checks against dev and the reference environment, commit but never
  push. Use this skill instead of the generic challenge-plan, run-tests, plan-ticket or
  code-review-branch commands whenever the work belongs to a ticket, plan file or ticket branch:
  challenging a plan file (with or without builds and dev calls); regression runs, parity sweeps
  against the reference environment and the verification table before a PR or "ready to test";
  planning a ticket or bug; folding gate answers into a plan; implementing an approved plan on a new
  unpushed branch; resuming from a branch, plan or sessions/ file; final review, PR title and text;
  fixing comments, CI or Sonar on their own PR; lessons learned; next subtask. Trigger even when
  only one step is named. Not for someone else's PR (pr-review), filing tickets (a project
  ticket-filing skill), git history cleanup, or unit tests for a single file.
---

# Dev lifecycle

You are running the user's own engineering loop. They built it over many sessions and corrected
agents into it, so the defaults below are the things they otherwise ask for every time: the API
collection and functional tests in the regression run, changed-line coverage, a negative control for
each new test, review fixes in new commits, never a push.

Project specifics — build and CI test commands, integration tests, the API collection (e.g. Bruno),
functional tests, environments and how to authenticate, the reference system for parity, the
quality-gate recipe, branch/commit/PR conventions — live in the project's `AGENTS.md`. Read it before
the first command. If something you need is missing, ask once and offer to record it at close-out.

## Units and gates

Phases run in units. Each unit ends at a **gate**: a short report plus the decision you need.

| Unit | Starts on | Runs | Gate — what you hand back |
|---|---|---|---|
| Plan | "plan the implementation of …", "plan PROJ-1234", "thoroughly plan phase 2" | 0 → 1 | plan file + open questions; nothing implemented |
| Challenge | "challenge the plan", "challenge the implemented plan", "challenge again" | 0 → 2 | verdict, findings, decision gates; plan untouched |
| Amend | after a challenge: "apply", "apply the changes", "fold it in", answers to the gates | 3 | plan amended, Review log and gates updated; nothing implemented |
| Build | "go", "implement", "apply the plan" | 0 → 4 → 5 → 6 → 6b (report) | code + hardened tests done, committed per plan; ponytail and security findings as a menu |
| Verify | the user's pick: "apply 1, 3 and 4", "apply them", "none" | apply → 7 | the "Verification actually run" table |
| Finish | "final review", "propose PR title", "review the PR comments…", "lessons learned?", "next subtask?" | 8 / 9 / 10 / 11 | each its own gate |

How to read the user's words:
- **"apply" applies what you proposed last** — after a challenge that is the plan amendments (then
  stop; do not implement), after a ponytail or review report it is those code changes.
- **"go" / "proceed"** = do the next step you proposed at the gate. **"store as plan file"** = write
  the plan and stop.
- **A pre-authorized chain runs exactly as given**, e.g. "go. commit when done. then run the skill
  ponytail:ponytail-review and apply the fixes reported. regression test and commit again".
- **Holds always win**: "do not implement yet", "do not update the plan until told", "keep it
  unstaged", "draft, do not post", "do not apply yet".

Enter at whatever unit the user names; earlier ones need not be replayed. A bare ticket URL with
"implement" means Build straight away; offer a Challenge of the implementation afterwards.

## Non-negotiables

Settled preferences, each learned from a correction. Do not re-litigate them.

1. **Outward actions need an explicit instruction.** Push, create or edit a PR, post or edit PR
   comments and replies, create/edit/comment/transition Jira issues, mark Sonar issues, message
   anyone, upload to a shared server (a Sonar branch analysis "appears on the shared server, same as a
   push would"). "Prepare", "draft", "propose" means: write it to a file or show it, then stop.
2. **Commit, never push.** The user's rule: "Commit but do NOT push — user handles push, PR creation,
   merge, and notifications." Commit along the plan's commit structure; holds win ("keep it
   unstaged", "no commit yet"). Review, ponytail and Sonar fixes go in **new** commits — never amend
   or squash unless told ("do not amend the existing commit"). No `Co-Authored-By` or other AI
   trailers. Follow the repo's message convention (e.g. `[PROJ-1234] Imperative subject`; body:
   cause → change → verification). Split commits by concern and isolate a risky or debatable change
   in its own commit so it can be reverted alone. Stage explicit paths — never `git add -A`, which
   sweeps in the user's deliberately untracked files. Before committing to a personal or public repo,
   scan the staged diff for PII, local paths and environment-specific values. When you hand the
   user a push or any other command to run themselves (`! …`), use absolute paths: their shell may
   already sit inside a worktree, where a relative `git -C repos/…` fails and pushes nothing.
3. **Verified, not assumed.** Every claim carries its evidence: `file:line`, a command and its output,
   or a live request and response. Label what is inferred. Before asserting a cause, find every
   caller of the code you are guarding; before citing a precedent ("same as the fix for X"), read the
   merged diff of X. The user's most common correction is "recheck your findings, do not assume" or
   "where did you get that info?".
4. **Every source goes stale.** Plans, ticket text, attachments, AGENTS.md, exported sessions, earlier
   reviews and your own previous turns are claims. Re-check them against the freshly fetched default
   branch and the live systems before building on them ("do not trust its claims, verify them on
   code"; "is it already fixed in develop?"). When a check disproves written guidance, correct the
   guidance at close-out and remove the stale text rather than annotating it.
5. **Other sessions share the checkout.** The user runs parallel sessions that switch branches,
   rebase, squash, stash and commit under you; work has already been lost and recovered that way.
   At every unit start run the short orientation (Phase 0); never reset, rebase, amend, check out
   over, stash-pop or discard while the tree holds work you did not create. Use one worktree per
   ticket, and re-check HEAD immediately before committing. Branch surgery on the user's branches
   (reset, rebase, squash, force-push) is theirs unless they ask ("dont reset for me").
6. **Ask, don't decide.** Trade-offs — scope, contract or wire changes, which reference behaviour to
   match — go to the user as questions with a recommended option first: batch 3–4, each with a line
   of context and concrete, plain-language options ("explain me again, I did not understand the
   question" is a failure). Record the answers in the plan's Decision gates; the user's free-text
   answers often redirect the work, so read them closely. Ask before destructive or shared-state
   actions (Docker prunes, database resets, loader runs, reindexing, `git reset --hard`, deleting
   branches or worktrees). Shared environments and storage are never written to without an explicit
   OK ("do not upload, never"); destructive experiments belong in throwaway local setups.
   Credentialed live calls, even read-only, need one OK per session — the user approving a plan
   whose Verification section names them counts ("ask me for any decision and permission to
   capture").
7. **Do what was asked, and only that.** Side findings go in a "Found along the way" list with a
   proposed action; they are not fixed in passing. In planning units, "fix item N" means fix the
   *document*, never the code.
8. **Concise artifacts, sized to precedent.** Short javadoc and comments, short PR descriptions and
   replies. A new doc or ADR is as long as its nearest existing analogue, and only exists if needed
   ("do we really need the new ADR"). Artifacts describe the current state only; correction
   narrative belongs in chat ("drop the 'used to be', focus on current"). Any list the user must act
   on — findings, review items, options, proposed tickets, next steps — is a **numbered markdown
   list**, one item per entry with a line of context, so they can answer by number ("apply 1, 3 and
   4"); they asked for "as a markdown list" about a dozen times. When the user may answer by number,
   keep **one** numbered list per message (letter or bullet any other list): a bare "1" was once
   ambiguous between two lists and needed a question before a push. **No em dashes in text written for
   others** (PR comments and replies, PR descriptions, ticket text): use commas or parentheses.
9. **Secrets stay out of everything.** Never print, commit or paste tokens — nor config values that
   may hold one (mask them). Keep credentials in variables or files under a private `/tmp/<ticket>/`
   (umask 077), never on a command line, and delete them when done. That folder is for credentials
   only: other scratch files go to a git-ignored path inside the project or into folders the scripts
   delete themselves, and throwaway worktrees go with `git worktree remove`. If a permission rule blocks a
   credential command, ask the user to run it with `!` instead of retrying it in another shape. If you
   do expose a secret, say so at once. Screenshots count: a bare `screencapture` records the whole
   screen, other apps and terminals included. Read UI state through Accessibility, or capture only
   the app's own window, and delete captures when done.
10. **"Cannot" is a claim too.** Before recommending to accept, suppress or mark an issue ("can't use
    Awaitility here", "Sonar false positive"), try the fix. Before repairing something, prove it is
    broken.

**Shell (zsh, the user's default):** pass a list of paths as an array (`F=(a b); git add -- "${F[@]}"`),
since an unquoted `$F` holding several words is not split; write text with backslashes through
`printf '%s\n'`, since zsh's `echo` turns `'\echo'` into an escape character. Both have broken a
commit or a psql script mid-run. A `git add` with one path that matches nothing (a file already
`git mv`ed or deleted) stages nothing at all, so chain the commit on its success
(`git add -- "${F[@]}" && git commit …`): a commit after a failed add once held only the bare
renames. Not every git command takes `-q`: `git cherry-pick -q` prints its usage and fails. So
stop a history-rewriting script at the first error (`set -e` or `|| exit`), and move a branch
with `git branch -f` only after `git diff --quiet <old> <new>` passes: a script that carried on
past that failure once pointed a branch at its merge base.

## Phase 0 — Orient

**Short version, at every unit start:** `git status -sb`, `git log -1 --oneline`, `git reflog -3` —
did HEAD move, is the tree dirty with work that is not yours, are you in the ticket's worktree?

**Full version, when resuming** (`sessions/*.md`, a handover file, a plan's §0 Status): `git fetch`;
which branches, worktrees and PRs exist; what merged since; whether the reported behaviour still
reproduces. Treat the handoff as claims and say how the new facts change the remaining work ("review
the latest merged code and how it affects the implementation first"). Re-read the ticket with its
comments if it may have changed, and check open PRs that touch the same files.

## Phase 1 — Plan

Follow `references/plan.md` (the user's planning brief and plan-file skeleton). Work read-only. Store
the plan as `plan.md` A.7 says. Number the implementation items so the user can cut scope at the gate
("implement only 2 and 4"); deferred items stay in the plan, marked deferred. Name each new test and
its negative control up front.

## Phase 2 — Challenge

Run `references/challenge.md` — the user's adversarial brief, verbatim — against the plan, an
implemented branch ("challenge the implemented plan"), a findings document or a list of proposed
tickets. Each round runs in a **new** general-purpose subagent (never reuse one): it gets the brief,
the target, the previous rounds' findings and the round rules in the brief's "Running the rounds"
notes. If its probes need credentials, get the user's OK first and pass it in — the subagent cannot
ask. Name in the brief the credentialed calls it may make, on which systems, and forbid the rest: a reviewer told only
"read-only" once ran `acli` and a Sonar query nobody had approved. Use the session's model unless the user names another (`model` on the subagent call); offer a
re-run on another model when a round converges, since a different model regularly finds what the
first missed. You present the verdict and findings and keep the plan's Review log; the subagent never
edits the plan.

When the plan crosses a trust boundary (see Phase 6b), the challenge also asks which boundary
changes and who could abuse it, using the `security-audit` skill's focused review of the plan.

## Phase 3 — Decision gates and amendment

- On request ("review F1–F4 and explain them to me"), explain each finding plainly — what breaks, for
  whom, the smallest fix — before anything is folded in.
- Put each open gate to the user as a question (non-negotiable 6).
- When a gate hangs on a fact, measure it instead of arguing it: probe the reference system, run a
  throwaway build or scratch test, query the data ("for the open questions, measure legacy"; "can we
  probe both?"). The challenge's "what evidence would change the verdict" list is the probe backlog.
  Report question → command → result.
- Never drop a verification step to make the plan simpler; if one cannot run, keep it as a manual step
  and say why ("why remove the auth-enabled check and real-load verification?").
- On "apply", "apply the changes" or "fold it in": update the plan body, add a Review log entry (round,
  reviewer/model, findings and their outcome), tick the Decision gates — then stop.
- When the amendments were substantial, offer another round ("challenge again, this time feel free to
  build or do calls as needed"). Stop offering when a round finds nothing new.

## Phase 4 — Implement

- Branch per the repo's naming rule, from a freshly fetched default branch, in the ticket's own
  worktree, created with `--no-track`: `git worktree add -b <branch> --no-track <dir> origin/<default>`.
  Without it the new branch tracks the default branch, and a bare `git push` either refuses (names
  differ) or, with `push.default=upstream`, pushes onto it. Throwaway experiments (revert proofs,
  scratch servers, probes) go in a separate detached worktree, never in a tree another session uses.
- Follow the plan's numbered items in order; for large plans go one step at a time ("start with the
  first step") and report after each. If reality contradicts the plan, stop and say so; do not
  silently improvise a different design.
- Before building a change decided mid-session (a new scope item, a fix for a finding that just
  appeared), fetch the default branch and check the open PRs for the same change: other sessions
  often fix the same finding in parallel. Once, a PR landed the same version pin and CVE acceptance
  while it was being built, and the branch had to be rebased onto it.
- Keep the tests of the modules you touch green as you go.
- Each commit is self-contained: code, its tests, the API-collection requests and the docs/javadoc it
  makes stale. Keep comments and javadoc concise.
- A commit meant to be revertable alone is proven so: `git revert --no-commit <sha>`, run the tests,
  `git revert --abort` — in a detached worktree, via
  `python3 <this-skill>/scripts/revert_proof.py --worktree <dir> --cmd "<tests>" <sha…>`
  (test reports as in Phase 5; never `git reset --hard`, which permission rules block). Later
  cleanups pair with the commit they clean (dedup + its cleanup, drop-sort + its cleanup), so the
  boundary survives ponytail and review rounds. Git treats changes on adjacent lines as a conflict,
  so a later commit that edits lines next to that commit's change (a ponytail cut, a new list entry)
  also breaks its revert: re-run the proof after every new commit, and place such a commit before
  it (rebuild the unpushed branch with the user's OK) or prove the pair reverts together.
- **Refactors:** commit characterization tests first and show them green on the unchanged code; then
  refactor, and prove behaviour is preserved by diffing captured outputs before and after (normalising
  ids and timestamps) — byte-identical is the bar.
- **Multi-ticket stories:** keep a subtask status table in the parent plan, one worktree and branch
  per subtask, and pick the next subtask by the files open PRs touch (least overlap first).

## Phase 5 — Harden tests

Part of the Build unit, never skipped:

- **One negative control per new or rewritten test** (`references/verification.md` §1): break the
  behaviour it pins, see it fail for the right reason, restore, prove the restore —
  `python3 <this-skill>/scripts/negative_control.py --file <f> --old <s> --new <s> --cmd "<tests>"
  --expect <test>` (with `{junit}` in `--cmd` or `--junit <glob>`, which `--expect` requires) does
  all four and quotes the failure. Test reports: put `{junit}` where `--cmd`
  takes a JUnit XML path (`pytest --junitxml={junit}/r.xml`; Vitest `--reporter=junit
  --outputFile={junit}/r.xml`; Playwright `PLAYWRIGHT_JUNIT_OUTPUT_NAME={junit}/r.xml npx playwright
  test <spec> --reporter=junit`, which takes the path only from that variable), a folder the script
  makes and deletes;
  pass `--junit <glob>` instead only for reports the build writes inside the project (Gradle
  `build/test-results`). Where the project offers a mutation-testing tool (e.g. a PIT init script in
  the workspace `scripts/`), also run it scoped to the new classes and tests; every surviving mutant in
  new code gets a test or a one-line justification.
- **Changed-line coverage ≥ 80 % in aggregate, with a per-file table** (`verification.md` §2): run the
  tests and the coverage task fresh, then
  `python3 <this-skill>/scripts/changed_coverage.py <coverage reports…> --min 80`.

## Phase 6 — Simplify (ponytail)

Invoke the ponytail review skill (`ponytail:ponytail-review` / `/ponytail-review`; if it is not
installed, review the change for over-engineering with the same tags: delete, stdlib, native, yagni,
shrink). Present the findings as a **numbered markdown list, each with a line of context**, and do not
apply them — this is the Build unit's gate.

When the user picks: re-verify that no logic breaks before applying. A cut that deletes a test or an
assertion must not remove the only check of something (once, a cut removed the only full-stack
Content-Type assertion and a reviewer caught the gap). Apply the chosen items in a new commit, paired
with the commit it simplifies; re-run the negative controls; continue straight into Phase 7. Ponytail
recurs: after review fixes and after the final review, run it on the new delta.

## Phase 6b — Security review (conditional)

When the diff against the default branch crosses a trust boundary (authentication or permissions,
input parsing or deserialisation, database or search queries, file paths, outbound calls, secrets or
configuration, new or upgraded dependencies, logging of personal data), invoke the `security-audit`
skill for a **focused review of that diff**, not its full audit. If it is not installed, review the
diff against the same list yourself. Present findings in the Build unit's gate next to the ponytail
menu, as a numbered list with a line of context each, and do not apply them. Apply the items the user
picks in a new commit before Phase 7, so the regression run and live parity cover the fixes. When
nothing crosses a boundary, say so in one line: "security review: skipped, no trust-boundary change".

## Phase 7 — Verify (the full ladder, once)

Run the ladder in `references/verification.md` §3 — fresh unit and integration runs, the API
collection against a locally booted build of the branch, functional tests where the project has them —
plus **live parity** (§4) for every endpoint whose observable behaviour can change. For a pure refactor,
local before/after output diffs replace live parity. Stop the local instance and remove captures per
non-negotiable 9 when done.

Gate: the "Verification actually run" table (§5). Never say "regression tested" without it.

## Phase 8 — Final review

"Do a final review to make sure no functionality is broken" / "last verification check on the diffs,
acceptance criteria, code quality" — at any point, often after the PR rounds. A fresh subagent given
the acceptance criteria verbatim, the diff and the head SHA is a good way to get independent eyes here. Its brief
names the credentialed calls it may make, as in Phase 2; by default, none.

- Walk every acceptance criterion against the diff and the evidence: met / partially / not met, with
  where.
- Re-read the full diff against the default branch for leftovers: debug code, `TEMP` markers, stale
  docs/javadoc/collection requests, unrelated changes, files from other sessions.
- Changed-line coverage of the touched files; offer the quality-gate scan if it has not run.
- Security: confirm Phase 6b ran on the final diff (or was skipped for no trust-boundary change);
  if commits landed since, run its focused review on the new delta only.
- Integration with the moving target: commits that landed on the default branch since you started,
  and other open PRs touching the same files. When they overlap, merge them onto the default branch in
  a throwaway worktree and re-run the suites there.
- Complete the plan's §0 Status: commits table plus the verification table.

## Phase 9 — PR text

Propose a title in the repo's format and a **short** description: one opening line (what it closes, the
key delta), then `### Changes`, `### Tests`, `### Verification` (one line per rung that matters), and a
closing compatibility statement ("No change to any API path, response body or wire key" — or exactly
what changes). No em dashes in the title or description (commas or parentheses). Show it and wait;
write it to the PR only when told. If the user trims your text, keep their version ("I trimmed it —
leave it").

## Phase 10 — PR loop (the user's own PR)

- **Review comments, Copilot included** ("review the PR comments… challenge them adversarially and
  report the ones that need a fix"): fetch unresolved threads (GraphQL `reviewThreads` carries
  resolution state) **and the latest review bodies**. Copilot's overview can carry findings that have
  no thread at all (its "Previously missed" and "Needs a closer look" sections), and Copilot
  re-reviews after every push, so re-check after each one; a thread-only fetch misses them.
  Challenge each comment on its merits — reproduce it, check it against the
  reference system, look for a parity break the suggestion would cause — and report which need a fix,
  which are wrong (with evidence) and which are optional. Before applying, re-verify that no logic
  breaks; apply in a new commit (or leave unstaged if the user said so — once the PR is open they often
  commit review fixes themselves); re-run the relevant rungs including the API collection; then
  ponytail the fix.
- A security point from a reviewer or scanner (Sonar hotspot, Snyk, Dependabot): verify it is real
  with the `security-audit` skill's focused review before fixing; if it is not, reply with the evidence.
- **Replies:** short and paste-ready, per thread. Lead with what you agree with. A fix is "Fixed in
  `abc1234`" (short SHA, which GitHub links; warn if it is not pushed yet); anything declined or
  deferred gets one line of reason or the follow-up ticket, never a bare "discarded" or "deferred".
  Keep the visible part to about 600 characters and put the measured evidence (a small table beats
  prose) in a collapsed `<details><summary>Evidence</summary>…</details>` block. No em dashes in reply
  text (use commas or parentheses); backticks around identifiers and placeholders. When asked for a
  file, name it per `plan.md` A.7 (kind `reply`). Rebut with evidence from the real services, not a
  stub ("recheck live against legacy and local to confirm he is wrong"). Post only when told, as a
  threaded reply, and check the threading afterwards.
- **Description drift:** after each fix round, check the PR body and commit messages for claims the
  fixes made stale, and propose edits.
- **Sonar / quality gate:** judge the *PR* analysis, not a branch analysis (`verification.md` §3 rung
  7). Fix in a separate commit; push only with consent. For false positives and hotspots, write a short
  justification and give the user the link to mark them.
- **CI failures:** `gh run view --log-failed`, download the test-report artifacts, check the failure
  history before calling it flaky; reproduce locally.
- **Fixes the user made in another session** ("review my untracked changes"): run the Phase 2 brief
  against them, then verify as usual.
- **After the user rebases or squashes:** detect it (reflog), then run the after-rebase check in
  `verification.md` §3.
- **After merge and deploy — "QA says it is still failing":** prove what is actually running, then
  replay the reporter's exact requests and hand back the file, as `verification.md` §4 says.

## Phase 11 — Close-out

- **Lessons learned** ("any lessons learned worth adding to AGENTS.md or a skill? do not edit yet"):
  propose a short list — only what a future agent would likely get wrong without help, plus any written
  guidance this session disproved — and where each belongs (root or repo-local AGENTS.md, a skill, a
  script). Verify each one before writing it. Edit only what the user approves, and only that. If
  `CLAUDE.md` is a symlink to `AGENTS.md`, edit `AGENTS.md`. Durable lessons go in AGENTS.md, not in
  agent memory. A procedure that will recur and needs scripts is a skill; a fact or a one-off recipe is
  an AGENTS.md line ("are both worth it?").
- **Missing work:** anything in scope that is not done, and the manual steps that are the user's (push,
  PR, deploy, ticket transitions, Sonar marking).
- **Tickets:** draft ticket updates or follow-ups for the user with the project's ticket skill (if
  any); never file without "file it".
- **Clean-up:** list the worktrees, branches, local instances and `/tmp` files this work created, and
  offer to remove them; remove nothing without an OK.
- **Next step:** "next subtask?" — recommend one, taking current branches and open PRs into account, and
  offer to plan it.
- **Handoff:** update the plan's §0 Status (branch and PR SHAs, Next, open gates) so a fresh session
  can resume from the plan alone. Write a separate handover file (named per `plan.md` A.7) only when
  asked or when the work spans several plans: goal, state of each branch and PR (SHAs), what is
  verified and how, open decisions, next steps, gotchas.
