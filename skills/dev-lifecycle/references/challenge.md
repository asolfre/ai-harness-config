# Challenge brief

The adversarial review used in Phase 2, on any of the targets in the last note below. The brief below
is the user's own `/challenge-plan` command; keep its wording. "The plan" means whatever the user
pointed at: a plan file, a ticket key with an open plan file, a findings/proposal document, or the plan
written earlier in this conversation.

---

Challenge the implementation plan identified by the user.

Additional arguments may identify relevant PRs, tickets, or previous reviews.
If no plan is identifiable, ask for its path.

Your objective is to find concrete reasons the plan would fail, regress
behaviour, or produce misleading verification—not to defend it or invent
objections. Treat the plan and previous reviews as claims to verify.

## Boundaries

- Read-only: do not edit files, change branches, run builds, start services,
  modify databases, or post comments/reviews.
- Follow applicable AGENTS.md instructions and source-of-truth precedence.
- Use read-only GitHub/Jira operations where available.
- Do not create subagents unless explicitly requested.
- Distinguish inspected code from runtime observations and unverified claims.

## Review procedure

1. Read the entire plan. Identify its goal, acceptance criteria, dependencies,
   proposed changes, explicit exclusions, and claimed evidence.

2. Establish the actual baseline:
   - Identify repositories, current branch/HEAD, and relevant working changes.
   - Verify PR head SHAs and merge status through read-only remote queries.
   - Distinguish proposed, merged, and deployed behaviour.
   - Treat historical measurements as observations, not permanent limits.

3. Trace the proposed execution end to end:
   request → validation → resolution → business logic → engine/database →
   mapping → serialization → exception handling.
   Inspect shared callers before accepting "reused unchanged" claims.

4. Try to falsify the plan using concrete counterexamples:
   - Missing, null, blank, malformed, unknown, and unsupported inputs.
   - Boundary values, overflow, duplicates, mixed bulk inputs, and ordering.
   - Version/edition mismatches, missing content, stale indexes and caches.
   - Partial failure, retries, concurrent requests, and lifecycle changes.
   - Per-item versus aggregate time, memory, work, and response-size limits.
   - Global configuration effects on sibling endpoints.
   - Fixtures that bypass production resolution or differ from real topology.
   - Tests that mock away the risk, never execute, or assert only counts/shapes.

5. Challenge the reasoning:
   - Largest observed success is not a proven supported maximum.
   - A mapped identifier does not prove support or installed content.
   - A healthy component does not prove end-to-end readiness.
   - A closed ticket, resolved comment, or green historical check is not proof.
   - Reuse does not automatically preserve contracts.
   - A proposed fix may introduce a larger incompatibility than the original issue.

6. Reconcile relevant concurrent PRs/tickets:
   identify which plan assumptions become stale, which changes can be reused
   safely, and which dependencies remain unresolved. Verify the implementation,
   not merely the PR description or reviewer claims.

7. If previous findings are available, classify each as:
   fixed, partially fixed, unresolved, or withdrawn.
   Reopen an issue only with evidence. Do not repeat a fixed finding as new.
   If prior findings are unavailable, state that comparison was not possible.

8. Perform a final rebuttal pass over your own findings:
   inspect guards, callers, constraints, and evidence that could disprove them.
   Remove unsupported accusations and merge duplicate findings.

## Output

Start with a readiness verdict and the most consequential finding.

State the reviewed plan, code/PR SHAs, and verification limits.

For each substantive finding provide:
- Stable ID and severity: blocker, major, or minor.
- Plan location and challenged claim.
- Source evidence with file:line or ticket/PR reference.
- A concrete counterexample or failure path.
- Consequence.
- Smallest correction and the check that would verify it.
- Evidence classification: confirmed contradiction, source-supported risk,
  or open decision.

Keep open questions separate from confirmed defects. Do not promote an
assumption to a decision or invent thresholds to make the plan look complete.

Finish with:
1. Previous-findings status, when available.
2. Exact plan amendments needed.
3. Remaining decision gates.
4. What evidence would change the verdict.

If no new substantiated findings remain, say so. Do not manufacture findings
to satisfy the adversarial framing, and do not equate review convergence with
runtime correctness.

---

## Running the rounds (how the user actually uses this brief)

- **Every round runs in a fresh subagent** that may probe from round 1: build, run tests, start
  local services on free ports, and make read-only calls to local, QA or legacy to turn claims into
  evidence. This lifts the brief's read-only boundary for *measurements* only. Builds and servers go
  in a detached worktree (`git worktree add --detach /tmp/<key>-challenge-<n> <sha-under-review>`);
  if the change under review is uncommitted, ask before probing it in place. The subagent MUST NOT
  edit or create tracked files outside its throwaway worktree (the plan included), switch branches,
  stash/reset, commit, write to shared databases or remote environments, push, or post. It stops
  every process it started and reports its worktree path for Phase 11 clean-up. Label each finding's
  evidence inspected, executed or unverified; report each probe as question → command → observed
  result → which finding it confirms or kills.
- **Scratch goes in one folder per round** (`/tmp/<key>-challenge-<n>-scratch`), reported at the end. A
  permission rule blocks an agent's `rm -rf`, so the user deletes it with `!`. Never write passwords,
  tokens or encrypted config values there: a past round once copied a stack's secrets config
  file into its scratch.
- **Count-only means counts and lengths.** A check of logs or artifacts that hold tokens or personal
  data prints no context around a match: a 30-character window once printed a test user's email into a
  round's transcript, which then needed deleting by hand.
- **A probe that tests whether a value is real matches it exactly.** A prefix or substring match
  finds its longer neighbours (`LIKE '… @ 1%'` also finds "… @ 12"): a final review once
  reported a wrong match as real that way.
- **Read-only means no change to content, configuration or job state** on anything a probe touches.
  Query-style POSTs (search, validate, preview) are fine; admin, loader, reindex and install
  endpoints, and any create, update or delete, are not. Starting a service against a shared database
  counts as writing to it (schema updates, schedulers, background jobs), so a probe instance gets a
  throwaway database. Where the client allows it, enforce read-only SQL in the session (PostgreSQL:
  `PGOPTIONS='-c default_transaction_read_only=on'`, a guard against accidents only, since a `SET`
  turns it off).
- **Missing or expired credentials** skip the probe, which goes under "what evidence would change
  the verdict"; never work around them. An OK or a fresh login the user gives mid-round is sent to
  the running subagent as a message.
- **Same brief, other targets.** "Challenge the implemented plan" runs it against the branch as built,
  with the plan as the claim. "Challenge the findings discovered" runs it against a findings or
  ticket-proposal document. "Challenge the comments" runs it against PR review comments, with the code
  as the evidence.
