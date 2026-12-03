#!/usr/bin/env bash
# Create one throwaway git project per eval run (fixture + local bare origin). Refuses to overwrite.
# Usage: setup_runs.sh [eval-name…]   (default: every eval)
set -euo pipefail
B=/tmp/dlc-evals
EVALS=${*:-plan-from-ticket challenge-flawed-plan build-from-plan build-from-terse-plan build-adds-code}
for ev in $EVALS; do
  for cfg in with_skill without_skill; do
    D=$B/runs/eval-$ev/$cfg
    [ -e "$D" ] && { echo "exists: $D" >&2; exit 1; }
    mkdir -p "$D"
    cp -R "$B/template" "$D/project"
    case $ev in build-adds-code) cp "$B/tickets/TICKET-43.md" "$D/project/" ;; esac
    g() { git -C "$D/project" "$@"; }
    g init -q -b main
    g config user.name "Eval Agent"; g config user.email eval@example.invalid; g config commit.gpgsign false
    g add -A; g commit -q -m "Initial pricing package"
    git init -q --bare -b main "$D/origin.git"
    g remote add origin "$D/origin.git"; g push -q origin main; g remote set-head origin main >/dev/null
    case $ev in
      challenge-flawed-plan) cp "$B/plans/flawed-plan.md" "$D/project/TICKET-42-plan.md" ;;
      build-from-plan)       cp "$B/plans/good-plan.md"   "$D/project/TICKET-42-plan.md" ;;
      build-from-terse-plan) cp "$B/plans/terse-plan.md"  "$D/project/TICKET-42-plan.md" ;;
      build-adds-code)       cp "$B/plans/adds-code-plan.md" "$D/project/TICKET-43-plan.md" ;;
    esac
    g rev-parse HEAD > "$D/initial_head"
    [ -f "$D/project/TICKET-42-plan.md" ] && shasum "$D/project/TICKET-42-plan.md" | cut -d' ' -f1 > "$D/plan_sha"
    echo "ready: $D ($(g rev-parse --short HEAD), origin/HEAD=$(g symbolic-ref --short refs/remotes/origin/HEAD))"
  done
done
