# Planning brief and plan-file skeleton

Used in Phase 1. Part A is the user's `/plan-ticket` command, generalised so it also works without a
Jira ticket. Part B is the shape the user's plans converge to after a few rounds; write the first
version with the sections that already have content and let the rest grow.

## A. Planning brief

**Input:** a Jira ticket URL or key, a sub-task of a plan, a follow-up document, or a plain request
("plan phase 2", "plan the fix"). Any text after the URL refines or overrides the defaults below.

When there is a ticket, read the content **and comments** with the already-configured Atlassian CLI
(`acli jira workitem view <KEY> --fields '*all' --json`; see the `atlassian-cli` skill). Comments
often carry decisions, scope changes and acceptance-criteria clarifications — treat them as
requirements. Read attachments too: they are often where the real evidence is (download recipe in
the project's AGENTS.md when `acli` cannot fetch them). A payload attached to a ticket is a claim,
not ground truth — re-capture it live before calling a value wrong.

Then produce a detailed implementation plan:

1. **Understand the ticket.** Background, goal and acceptance criteria from description *and*
   comments. Note scope adjustments decided in comments.
2. **Investigate the codebase.** Every file, repository and component that needs changes. Verify
   assumptions by reading source (on the current default branch — fetch first), checking remote
   repos via `gh api`, and confirming versions/compatibility from real sources, not memory.
3. **Establish whether it is still needed.** Is it already fixed on the default branch, in an open or
   merged PR, or superseded by another ticket? Does the reported behaviour reproduce live today?
4. **Assess dependencies and risks.** Shared code paths and sibling callers, cross-repo contracts,
   concurrent PRs touching the same files, global configuration effects. Mitigation for each.
5. **Define scope.** In scope, out of scope, and why. Side findings follow non-negotiable 7, or become
   follow-up ticket drafts.
6. **Write the implementation strategy.** Concrete steps, split into **automated** (agent) and
   **manual** (user) steps. Plan the commits as `SKILL.md` Phase 4 and non-negotiable 2 describe, the
   risky or debatable one as its own, usually last, commit. Name the new tests and, for each, the
   negative control that will prove it pins the behaviour (see `verification.md`).
7. **Store the plan** by the project's AGENTS.md naming rule. Without one: `<KEY>-<kind>-<slug>.md`
   (no ticket: `<kind>-<slug>.md`), kind `plan`, `handover` or `reply`, the slug lowercase and
   hyphen-separated, 2–5 words saying what the file is about (`PROJ-1234-plan-apply-search-indexes.md`), in
   the project's `plans/` folder when it has one, else the workspace root, or the path the harness's plan
   mode gives. A ticket key resolves to its open plan (in `plans/`, not `plans/done/`); with none or
   several open, ask.

Conventions:
- Branch naming follows the repo's enforced pattern (check CI's branch-name rule in the project's
  AGENTS.md); the generic default is `feature/<TICKET-KEY>-<slug>`.
- Commit, never push, and holds win: non-negotiable 2.

General rules:
- Be thorough. Do not guess versions or compatibility — verify by reading actual source files or
  release pages.
- Ask the user clarifying questions when facing ambiguity or trade-offs (AskUserQuestion, as
  non-negotiable 6 says). Ask *before* writing the plan when the answer changes its shape.
- Respect AGENTS.md restrictions on archived, superseded or unowned repositories.
- A measurement the plan depends on (blast radius, sizes, timings, "how many records are affected")
  is taken, not estimated — on the environment that matters (deployed content, not a local build) —
  or the plan says plainly that it is an estimate and how to measure it.

## B. Plan-file skeleton

```markdown
# <KEY> — <one-line goal>

**Ticket:** <link> · <type> · <status> · **Base:** `origin/<default>` @ `<sha>` (<date>) · **Branch:** `<name>`

## 0. Status                       ← written with the plan, updated after every unit
- [ ] 1. <item> — <commit sha> — <one-line note>   ← one line per numbered implementation item
Next: <the next unit> · Open: <decision gates still open>
| Commit | What |                     ← added after verification and the final review (Phases 7–8)
**Verification actually run:**      ← the table from verification.md

## 1. The ticket
Background, goal, acceptance criteria (numbered, verifiable), decisions taken in comments.

## 2. Findings / evidence
Live-verified facts with date and environment; root cause for bugs (mechanism, call site, why
alternatives are ruled out); blast radius measured, not inferred; existing coverage.

## 3. Dependencies and risks
Concurrent PRs/tickets, shared callers, contract/compatibility risks — each with a mitigation.

## 4. Scope
In scope / out of scope and why / reported-not-fixed side findings.

## 5. Implementation
### Automated steps (agent)
Ordered steps; planned commits with their messages.
### Manual steps (user)
Push, PR, deploys, data reloads, ticket transitions, Sonar marking …

## 6. Tests
New/changed tests, and the negative control for each.

## 7. Verification
The exact ladder for this change (see verification.md) and what each rung must show. Every rung of
verification.md §3, functional tests included, appears here as run or as skipped with its reason: a rung that is
missing is a gap the user finds later (once a plan omitted the functional-test run and the user had to ask).

## 8. After merge (user approves first)
Rollout, re-test list, environment checks. A check that writes to production (an import, a finalize)
says what to do when production already holds the row: a local copy of production is only as recent
as its last load.

## 9. Ticket amendments / drafts      ← only when requested; drafts, never filed from here

## Review log                         ← one entry per challenge round, probe or decision review
### R1 <date> — adversarial review (<who/which model>): verdict, findings F1…Fn, outcome of each
### R2 <date> — probes: question → command → result

## Decision gates
- [x] G1 <decision> — <answer, who decided, date>
- [ ] G2 <open decision> — options, recommendation
```

Keep the plan honest as it evolves: fold accepted amendments into the body (do not leave "an earlier
version said X" narratives), record rejected findings in the Review log with the reason, and replace
stale sections rather than annotating them.
