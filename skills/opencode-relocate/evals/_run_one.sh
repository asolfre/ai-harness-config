#!/usr/bin/env bash
EVALS="$1"; OUT="$2"; MODEL="$3"; R="$4"; I="$5"
f="$OUT/run${R}_q${I}.jsonl"
[[ -s "$f" ]] && exit 0
Q="$(python3 -c "import json;print(json.load(open('$EVALS'))[$I]['query'])")"
( cd /tmp && timeout 300 opencode run --agent plan --format json -m "$MODEL" "$Q" ) >"$f" 2>/dev/null
