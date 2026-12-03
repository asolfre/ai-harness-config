# Verification standard

Used in Phases 5, 7, 8 and 10. The project's AGENTS.md supplies the commands (see the `SKILL.md`
intro); this file supplies the *standard* the results have to meet.

## Contents
1. Negative controls (mutation checks) for new tests
2. Coverage on new and changed code
3. The regression ladder
4. Live parity against the reference system
5. Reporting: "Verification actually run"

---

## 1. Negative controls (mutation checks)

A test that passes before *and* after the change proves nothing. Every new or rewritten test — unit,
integration, or an assertion in an API-collection request — gets one negative control:

1. **Pick the production behaviour the test pins** — the line the fix changed, the guard, the
   comparator, the mapping.
2. **Make the smallest semantic break** that a regression would plausibly introduce: revert the fix,
   swap the comparator (`CASE_INSENSITIVE_ORDER` → `naturalOrder()`), sort before paging, skip the
   guard (`if (true) return;`), disable the heartbeat, return the old content type. Mark the edit
   with a `TEMP negative control` comment so it cannot be missed.
3. **Run only the targeted tests, forcing re-execution** where the build tool caches results (e.g.
   Gradle `--rerun-tasks`); a cached or up-to-date result proves nothing. Do this in the ticket's own
   worktree (non-negotiable 5).
4. **Expect a failure for the right reason** — the assertion that names the behaviour, not a compile
   error or an unrelated NPE. Quote the failure line.
5. **Restore and prove the restore**: no `TEMP` marker the control added
   (`git grep -n --untracked 'TEMP negative control'`, compared with before; docs that quote the
   convention are fine), the production file diff equals the intended change (or is empty against
   HEAD), then re-run the tests green.

`scripts/negative_control.py` runs steps 2–5 in one call (unique-match replacement, targeted run,
JUnit XML verdict with the failure lines, byte-for-byte restore with a hash check, `TEMP` marker check);
exit 0 = caught, 1 = not caught, 2 = setup error. It does not force re-execution: put `--rerun` (or the
build tool's equivalent) into `--cmd`. Reports go into `{junit}` in `--cmd` (a folder the script makes
and deletes) or, when the build writes them inside the project, the `--junit <glob>` that matches them.
`{junit}` in `--cmd`: pytest `--junitxml={junit}/r.xml`; Vitest `--reporter=junit
--outputFile={junit}/r.xml`; Playwright `PLAYWRIGHT_JUNIT_OUTPUT_NAME={junit}/r.xml npx playwright test
<spec> --reporter=junit` (Playwright has no flag for that path).
`--expect` matches a substring of the name the JUnit XML gives a case: `Class.method` for a plain test, but
`Class.<display name>` for one with `@DisplayName` and for a parameterized case (`Class.PUT /v1/orders/x is refused`,
`Class.600 words`). Expect the display name; with the method name a caught control reads NOT CAUGHT. Keep a mutation
the shape of the line it replaces: where the build checks formatting before the tests (Gradle Spotless), a shorter
or longer line fails that check first and reads as a setup error, "no tests ran".

Outcomes:
- **Fails as expected** → record it: test, mutation, observed failure, restored.
- **Still passes** → the test does not pin the behaviour. Fix the fixture/assertion (e.g. a
  mixed-case fixture so a case-insensitive sort is distinguishable from a natural one) and re-run the
  control, or delete the test. Ponytail passes routinely delete tests that a control showed to be
  blind.
- **Cannot be controlled** (the change is only reachable in production topology) → say so and state
  what proves it instead (source trace with file:line, a live probe).

A negative control is also how to check that a *fix* is effective: run the new test against the
pre-fix code first (it must fail), then against the fix (it must pass).

## 2. Coverage on new and changed code

Target: **≥ 80 % of the new/changed production lines covered, in aggregate**, shown with a per-file
table — not the module average. Run the tests and the project's coverage task fresh (JaCoCo XML,
LCOV or Cobertura XML), then:

```bash
python3 <this-skill>/scripts/changed_coverage.py <report> [<report> …] --min 80
#   --base REF        default origin/HEAD;  --committed-only  ignore uncommitted work
```

It intersects the reports with the `git diff -U0` against the merge base (plus untracked files),
excludes test files, prints `| File | Changed (instrumented) | Covered | % | Uncovered lines |` and the
aggregate, and lists changed production files with no coverage data (a module missing from the report)
and ambiguous matches. Uncovered lines get a test, or a one-line reason (defensive branch, unreachable
in tests, covered by an integration suite the coverage task does not aggregate). Do not chase coverage
with assertion-free tests — every added test still needs its negative control.

## 3. The regression ladder

Run the rungs that apply, cheapest first; stop and fix at the first red rung. Scope each to the CI
command the project actually uses (from AGENTS.md / the CI workflow), not a guess.

1. **Format and lint** — formatter apply/check, editorconfig, static checks the CI gates on.
2. **Unit tests** — the CI command, forced to re-execute. Confirm from the runner's report that tests
   actually executed (count > 0, nothing cached) and failed = 0; a run served entirely from cache is
   not a pass.
3. **Integration tests** — the integration suite (Testcontainers etc.). Check where its report
   actually lands before reading "0 run" as a result.
4. **API collection against a local instance** — boot the branch build locally (one instance at a
   time; make sure the classpath really is the branch/worktree under test, and wait for readiness —
   health endpoint, warm indexes), run the collection folders the change touches, then the rest as
   regression. Skip requests that mutate shared data or rebuild expensive state, and say which ones
   you skipped and why. A request with no assertions "passes" whenever it does not error, so look at
   the responses of the requests the change touches, and add assertions where they are missing.
   Collection runners may write to tracked environment files; revert those writes.
5. **Functional tests against the local instance** — when the project has them, using the recipe in
   AGENTS.md.
6. **Live parity** — section 4, for every endpoint whose behaviour the change can alter.
7. **Quality gate** — only when the plan or the user names it: a local SonarQube branch analysis
   uploads to the shared server like a push would, and needs the project's branch-name parameter (see
   AGENTS.md) or it lands on the default branch. Run it on committed code, coverage first (or new-code
   coverage reads 0 %). It is an early signal, not the verdict: the *PR* analysis is what gates, and it
   can fail on the same SHA a branch analysis passed.
8. **Performance / memory** — only when the change can move them (bulk paths, caches, result sizes):
   measure the before/after on realistic data, don't argue it.

Every failure is classified, with evidence:
- **caused** — fix it, then re-run the rung;
- **pre-existing** — reproduce it on the base branch, or name the cause (stale request on develop, a
  FAILED loader row in the local DB, an environment-only failure documented in AGENTS.md);
- **flaky** — show it passing and failing on the same code, and say so.

Never summarise as "all green" while something was skipped, cached or unexplained.

After a rebase, a squash, a conflict resolution or a fold-in from another session, check that nothing
was lost: detect the rewrite in the reflog; compare each touched file before and after (NUL-safe path
lists); grep that symbols meant to be discarded are gone and kept ones remain; diff the branch against
the plan's §0 Status commits and against what the other session committed; then re-run from rung 2.
When the new base changed lines your commits touch, also re-measure what each commit now does (a resolution or
behaviour diff per commit) and re-read its message and the PR description: once, `develop`'s own dependency
pin turned a branch's upgrade commit into a no-op and made its message and the PR's claim false.

## 4. Live parity against the reference system

When the change is observable through an API, the running system is the reference, not the code or
the documentation. The project's AGENTS.md names the reference environment (e.g. the legacy service
on QA), the candidate environments (local build, deployed dev), the hosts, and how to authenticate.

- Send the **same request** to reference and candidate(s); compare status, headers that matter
  (content type), counts, ordering, and the fields the change touches. Normalise volatile fields
  (timestamps, ids) before diffing.
- **Account for data differences.** A local database is not the reference's database; separate
  "differs because of the change" from "differs because the content differs", and say which is which.
- Use the requests the reporter used when verifying a bug fix (from the ticket or its attachment),
  and hand back a file of requests + responses the reporter can re-run.
- **Know what is actually deployed** before drawing conclusions from a deployed environment: a green
  pipeline is not proof — check the running image/tag or the pod logs for the code path, per AGENTS.md.
- Produce reproducible requests for the user — an API-collection request or an equivalent `curl` —
  without credentials in them. Captured tokens and payloads follow `SKILL.md` non-negotiable 9.
- Credentialed calls and writes to shared environments follow `SKILL.md` non-negotiable 6.

Report as a table:

| Request | Reference | Candidate | Verdict |
|---|---|---|---|

## 5. Reporting: "Verification actually run"

End the Verify unit (Phase 7) and the final review (Phase 8) with this table, and copy it into the
plan's §0 Status:

| Check | Result |
|---|---|
| Negative control — `<Test>` (`<mutation>`) | fails with "<assertion>"; restored, 0 TEMP markers |
| Unit (CI command, forced re-run) | **1,148 run, 0 failures**, 27/27 tasks executed |
| Integration (Testcontainers) | **102 run, 0 failures, 0 skipped** |
| API collection, local | 35/36 pass — 1 pre-existing: <cause, evidence> |
| Live parity vs reference | 12/12 match; 2 differences explained by local data |
| Changed-line coverage | 87 % aggregate (table above) |
| Quality gate (local branch analysis, when requested) | gate OK, 0 new issues |
| Skipped on purpose | `01-Seed` (reloads local test data) |

Numbers come from the runs you just did, never from memory or an earlier session. If a rung could
not run, the row says so and why.
