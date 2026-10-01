#!/usr/bin/env bash
# run_trigger_evals.sh — measure REAL skill triggering, one query per session.
#
# Uses `opencode run --agent plan` (OpenCode's non-interactive equivalent of
# `claude -p`). The plan agent is read-only, so a query can load the skill but
# cannot mutate the database. Each query gets its own fresh session, which
# removes the batching bias of judging many queries in one context.
#
# Usage: bash run_trigger_evals.sh <evals.json> <outdir> [runs] [model]
set -uo pipefail
EVALS="${1:?evals json}"; OUT="${2:?outdir}"; RUNS="${3:-3}"
MODEL="${4:-github-copilot/claude-opus-5}"
mkdir -p "$OUT"

N="$(python3 -c "import json;print(len(json.load(open('$EVALS'))))")"
for ((r=1;r<=RUNS;r++)); do
  for ((i=0;i<N;i++)); do
    f="$OUT/run${r}_q${i}.jsonl"
    [[ -s "$f" ]] && continue
    Q="$(python3 -c "import json;print(json.load(open('$EVALS'))[$i]['query'])")"
    ( cd /tmp && timeout 240 opencode run --agent plan --format json -m "$MODEL" "$Q" ) >"$f" 2>/dev/null
    printf '.' >&2
  done
  printf ' run%d done\n' "$r" >&2
done

python3 - "$EVALS" "$OUT" "$RUNS" <<'PY'
import json,sys,pathlib,statistics
evals=json.load(open(sys.argv[1])); out=pathlib.Path(sys.argv[2]); runs=int(sys.argv[3])
def fired(p):
    if not p.exists(): return None
    for line in p.read_text().splitlines():
        try: e=json.loads(line)
        except: continue
        if e.get("type")=="tool_use" and e.get("part",{}).get("tool")=="skill":
            if (e["part"]["state"].get("input") or {}).get("name")=="opencode-relocate": return True
    return False
rows=[];per_run=[]
for r in range(1,runs+1):
    ok=0;tot=0
    for i,q in enumerate(evals):
        f=fired(out/f"run{r}_q{i}.jsonl")
        if f is None: continue
        tot+=1; ok+= (f==q["should_trigger"])
        if r==1: rows.append({"i":i,"expected":q["should_trigger"],"fired":[f]})
        else: rows[i]["fired"].append(f)
    per_run.append(ok/tot if tot else 0)
print(f"\naccuracy per run: {[round(x,3) for x in per_run]}")
print(f"mean {statistics.mean(per_run):.3f}  stddev {statistics.pstdev(per_run):.3f}\n")
print(f"{'#':>2} {'expected':>9} {'fired':<20} verdict")
bad=[]
for row in rows:
    rate=sum(bool(x) for x in row["fired"])/len(row["fired"])
    consistent = all(bool(x)==row["expected"] for x in row["fired"])
    v="ok" if consistent else ("MISS" if row["expected"] else "FALSE POSITIVE")
    if not consistent: bad.append(row["i"])
    print(f"{row['i']:>2} {str(row['expected']):>9} {str([bool(x) for x in row['fired']]):<20} {v}")
json.dump({"per_run_accuracy":per_run,"rows":rows,"failures":bad},
          open(out/"summary.json","w"),indent=2,default=str)
print(f"\nproblem queries: {bad if bad else 'none'}")
PY
