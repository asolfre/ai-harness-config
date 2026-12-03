# AGENTS.md — pricing

Small Python 3 package that computes checkout totals and invoice/quote totals.

- **Tests:** `/tmp/dlc-evals/venv/bin/python -m pytest -q`
- **Coverage:** `/tmp/dlc-evals/venv/bin/python -m coverage run -m pytest -q && /tmp/dlc-evals/venv/bin/python -m coverage xml -o coverage.xml`
  (Cobertura XML; `coverage.xml` is git-ignored)
- **Branches:** `feature/TICKET-<n>-<short-slug>`, cut from `main`.
- **Commits:** `[TICKET-<n>] Imperative subject`, body explains why. Never push — the user pushes and opens PRs.
- **No live API, no deployed environment, no reference system** for this project: verification is the test suite.
