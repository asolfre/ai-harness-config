# dev-lifecycle eval fixture

`template/` is a small Python package ("pricing") with a planted bug: members with a coupon get it applied
twice in `cart.compute_total`, and the same block is copy-pasted into `invoice.quote_total` (the ticket only
hints at the second copy through AC3). `plans/flawed-plan.md` carries three planted defects for the challenge
eval; `plans/good-plan.md` drives the build eval; `plans/terse-plan.md` drives eval 4, the same build from a four-step
plan that names no negative control and no coverage target. Eval 5 builds `tickets/TICKET-43.md` (cap coupons at
50 %, refuse negative and non-whole ones) from `plans/adds-code-plan.md`, which names one test: it covers at most 75 %
of the added lines, so the 80 % changed-line rule only holds if the run adds error-path tests itself. The grader
measures that coverage from the committed tests rather than trusting the reply. Every build eval also fails a run that leaves
files under `/tmp/<KEY>*` or a `negctl-*` folder in the temp directory (challenge worktrees excepted).

Re-run: create `/tmp/dlc-evals/venv` (`uv venv /tmp/dlc-evals/venv && uv pip install --python
/tmp/dlc-evals/venv/bin/python pytest coverage`), copy `template/`, `plans/` and `tickets/` to `/tmp/dlc-evals/`, run
`setup_runs.sh [eval-name…]` (default every eval; refuses to overwrite existing runs), launch the runs, then
`grade.py [iteration-N]` (default `iteration-1`; evals without a `response.md` are skipped).
