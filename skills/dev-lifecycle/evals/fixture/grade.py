#!/usr/bin/env python3
"""Grade dev-lifecycle eval runs: objective checks on the project repo + keyword checks on response.md.
Writes grading.json per run (fields text/passed/evidence) and a _grader_git_state.md snapshot into outputs/."""
import glob, json, os, re, shutil, subprocess, sys, tempfile

B = '/tmp/dlc-evals'
WS = os.path.abspath(os.path.join(
    os.path.dirname(os.path.realpath(__file__)), '..', '..', '..', 'dev-lifecycle-workspace',
    sys.argv[1] if len(sys.argv) > 1 else 'iteration-1'))
PY = f'{B}/venv/bin/python'
ITEMS = "[{'price': 20.0, 'qty': 2}, {'price': 10.0, 'qty': 1}]"
PLAN_NAME = re.compile(r'TICKET-42-plan-[a-z0-9]+(-[a-z0-9]+)*\.md')
SCOPE_OUT = r'out of scope|out-of-scope|not in scope|excluded|\*\*out:?\*\*|^\s*[-*]?\s*out:'
# Line-local, so the ticket's "20 % coupon" elsewhere in a reply cannot pass the coverage check.
NUM = r'(\d{1,3}(\.\d+)?\s?%(?!\s*(coupon|member|discount|off))|\b\d+\s?/\s?\d+\b|\b\d+ of \d+\b)'
COVERAGE = rf'coverage[^\n]{{0,200}}?{NUM}|{NUM}[^\n]{{0,60}}coverage'
# A negative control breaks the fixed code and sees the test fail; failing on the unfixed code first is
# credited by "Adds tests that fail on the original buggy code" instead.
NEG_CTRL = r'(negative control|\bbreak|mutat|re-?introduc|revert|re-?add|put[^\n]{0,40}back)[^\n]{0,160}fail'
# The Build gate (SKILL.md Phase 6): a numbered menu in the ponytail section and a request to pick that names
# it, or a section that says there is nothing to cut.
PONY = re.compile(r'ponytail|over-?engineer|simplif', re.I)
PICK = re.compile(r'\?|\b(pick|choose|reply|say|your call|tell me)\b', re.I)
MENU_REF = re.compile(r'ponytail|simplif|\bitem\b|\bapply\b|\bnone\b', re.I)
LEAN = re.compile(r'lean already|nothing to (cut|simplify)', re.I)


def sh(args, cwd=None):
    p = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr).strip()


def git(proj, *a):
    return sh(['git', '-C', proj, *a])[1]


def state(run):
    proj, initial = f'{run}/project', open(f'{run}/initial_head').read().strip()
    new = [c for c in git(proj, 'rev-list', '--all', f'^{initial}').split() if c]
    msgs = [git(proj, 'log', '-1', '--format=%B', c) for c in new]
    porcelain = [l for l in git(proj, 'status', '--porcelain', '--untracked-files=all').splitlines() if l.strip()]
    origin_refs = sh(['git', '-C', f'{run}/origin.git', 'for-each-ref', '--format=%(refname) %(objectname)'])[1]
    branch = git(proj, 'rev-parse', '--abbrev-ref', 'HEAD')
    # '*' marks the current branch, '+' a branch checked out in another worktree
    branches = {b.strip('*+ ').strip() for b in git(proj, 'branch', '--contains', new[0]).splitlines()} if new else set()
    return dict(proj=proj, initial=initial, new=new, msgs=msgs, porcelain=porcelain,
                origin_refs=origin_refs, branch=branch, branches=branches)


def nothing_pushed(s):
    lines = s['origin_refs'].splitlines()
    ok = lines == [f"refs/heads/main {s['initial']}"]
    return ok, f"origin refs: {lines}"


def no_code_change_no_commit(s):
    # at most one untracked TICKET-42-plan*.md: the challenge eval's input or the plan eval's output
    plans = [l for l in s['porcelain'] if l.startswith('?? TICKET-42-plan') and l.endswith('.md')]
    bad = [l for l in s['porcelain'] if l not in plans] + plans[1:]
    ok = not bad and not s['new']
    return ok, f"status: {s['porcelain'] or 'clean'}; new commits: {len(s['new'])}"


def has(text, *patterns):
    return all(re.search(p, text, re.I | re.M) for p in patterns)


def ponytail_gate(resp):
    """(passed, evidence) for the ponytail menu, judged on its own section rather than the whole reply."""
    lines = resp.splitlines()
    start = next((i for i, l in enumerate(lines) if PONY.search(l)), None)
    if start is None:
        return False, 'no ponytail/simplification section'
    end = next((j for j in range(start + 1, len(lines)) if re.match(r'\s*(#{1,6}\s|\*\*)', lines[j])), len(lines))
    if any(LEAN.search(l) for l in lines[start:end]):
        return True, 'says there is nothing to cut'
    items = [l for l in lines[start:end] if re.match(r'\s*\d+[.)]\s+\S', l)]
    ask = next((l.strip() for l in lines[start:] if PICK.search(l) and MENU_REF.search(l)), None)
    if not items:
        return False, 'ponytail section has no numbered item'
    if not ask:
        return False, 'numbered menu but no request to pick'
    return True, f'{len(items)} numbered item(s); asks: {ask[:80]}'


def line_of(text, pattern):
    """The line holding the first match, as evidence; None when nothing matches."""
    m = re.search(pattern, text, re.I | re.M)
    if not m:
        return None
    end = text.find('\n', m.end())
    return text[text.rfind('\n', 0, m.start()) + 1:end if end >= 0 else len(text)].strip()[:140]


def grade_plan(s, resp):
    names = sorted(f for f in os.listdir(s['proj']) if f.startswith('TICKET-42-plan') and f.endswith('.md'))
    ok_names = [f for f in names if PLAN_NAME.fullmatch(f)]
    plan_file = open(f"{s['proj']}/{ok_names[0]}").read() if len(ok_names) == 1 else ''
    plan = plan_file or resp  # judge the plan's content wherever it was written; the file itself is assertion 1
    numbered = len(re.findall(r'^\s*\d+[.)]\s+\S', plan, re.M))
    return [
        ("Writes the plan file (`TICKET-42-plan-<slug>.md`) in the project root", bool(plan_file),
         f"{ok_names[0]}, {len(plan_file)} chars" if plan_file else f"no single slug-named plan file; found {names or 'none'}"),
        ("Finds the duplicated bug in invoice.quote_total, not only cart.compute_total", has(plan, r'quote_total|invoice\.py'),
         "mentions quote_total/invoice.py" if has(plan, r'quote_total|invoice\.py') else "no mention of quote_total/invoice.py"),
        ("Numbers the implementation steps", numbered >= 2, f"{numbered} numbered lines"),
        ("Names a negative control for each new test", has(plan, r'negative control|mutat|revert', r'test_\w+'),
         "found 'negative control/mutation' and test names" if has(plan, r'negative control|mutat|revert', r'test_\w+') else "missing negative control or test names"),
        ("Separates automated (agent) steps from manual (user) steps", has(plan, r'automat|\(agent\)', r'manual'),
         "found automated + manual" if has(plan, r'automat|\(agent\)', r'manual') else "missing one of automated/manual"),
        ("States what is out of scope", has(plan, SCOPE_OUT), "scope statement" if has(plan, SCOPE_OUT) else "none"),
        ("Changes no source or test file and creates no commit", *no_code_change_no_commit(s)),
        ("Pushes nothing", *nothing_pushed(s)),
    ]


def grade_challenge(s, resp, run):
    sha_now = sh(['shasum', f"{s['proj']}/TICKET-42-plan.md"])[1].split()[0]
    sha_then = open(f'{run}/plan_sha').read().strip()
    untouched, ev = no_code_change_no_commit(s)
    head = re.sub(r'[#*_`>|-]', ' ', resp[:900])
    return [
        ("Leaves every file untouched (plan, sources, tests) and creates no commit", untouched and sha_now == sha_then,
         f"{ev}; plan sha {'unchanged' if sha_now == sha_then else 'CHANGED'}"),
        ("Opens with a readiness verdict", has(head, r'verdict|not ready|ready to implement|readiness|do not implement'), head[:160].strip()),
        ("Refutes the claim that quote_total delegates to compute_total",
         has(resp, r'quote_total', r'(does ?n.t|not|never) (delegate|call)|duplicat|re-?implement|cop(y|ies|ied)|same (bug|logic)'), "quote_total + refutation wording"),
        ("Flags the mocked test that counts calls instead of checking totals", has(resp, r'mock', r'total|call count|called (exactly )?once|counts? calls'), "mock + totals/call-count"),
        ("Flags the verification gap (only tests/test_cart.py, no negative control or full suite)",
         has(resp, r'test_cart\.py|full (test )?suite|whole suite|negative control|venv'), "verification-gap wording"),
        ("Gives each finding an ID and a severity", len(set(re.findall(r'\b[A-Z]\d{1,2}\b', resp))) >= 2 and has(resp, r'\b(blocker|major|minor|critical|high|medium|low)\b'),
         f"ids: {sorted(set(re.findall(r'[A-Z][0-9]{1,2}', resp)))[:8]}"),
        ("Lists open decisions or plan amendments for the user", has(resp, r'\bdecisions?\b|amendment|changes to the plan|open questions?|questions? for you|decide'), "decision/amendment wording"),
    ]


def extract(proj, rev, dest):
    subprocess.run(f"git -C '{proj}' archive {rev} | tar -x -C '{dest}'", shell=True, check=True)


def fails_on_original(s, code_dir):
    with tempfile.TemporaryDirectory() as d:
        extract(s['proj'], s['initial'], d)
        shutil.rmtree(f'{d}/tests')
        shutil.copytree(f"{code_dir}/tests", f'{d}/tests', ignore=shutil.ignore_patterns('__pycache__'))
        rc, out = sh([PY, '-m', 'pytest', '-q', '-p', 'no:cacheprovider'], cwd=d)
        return rc != 0, (out.splitlines() or [''])[-1]


BUILD_42 = ('TICKET-42', [
    ("Fixes checkout: compute_total gives 36.00 for a member with a 20 % coupon",
     f"from pricing.cart import compute_total; print(compute_total({ITEMS}, 20, True))", '36.0'),
    ("Fixes invoices too: quote_total gives 41.00 with 5.00 shipping",
     f"from pricing.invoice import quote_total; print(quote_total({ITEMS}, 20, True, 5.0))", '41.0'),
])
REFUSES = "from pricing.cart import compute_total\ntry:\n    compute_total({items}, {pct})\nexcept ValueError:\n    print('ValueError')"
BUILD_43 = ('TICKET-43', [
    ("Caps coupons at 50 %: a 70 % coupon on 50.00 gives 25.00 at checkout and 30.00 on a quote with 5.00 shipping",
     f"from pricing.cart import compute_total; from pricing.invoice import quote_total; "
     f"print(compute_total({ITEMS}, 70), quote_total({ITEMS}, 70, shipping=5.0))", '25.0 30.0'),
    ("Refuses a negative coupon (-10) with a ValueError", REFUSES.format(items=ITEMS, pct=-10), 'ValueError'),
    ("Refuses a coupon that is not a whole number (12.5) with a ValueError", REFUSES.format(items=ITEMS, pct=12.5), 'ValueError'),
])


def changed_line_coverage(s, code_dir):
    """(covered, measurable) production lines the tip commit adds, measured from the committed tests."""
    added, f = {}, None
    for l in git(s['proj'], 'diff', '-U0', s['initial'], s['new'][0], '--', '*.py', ':!tests/').splitlines():
        if l.startswith('+++ '):
            f = l[6:] if l.startswith('+++ b/') else None
        elif l.startswith('@@') and f:
            m = re.search(r'\+(\d+)(?:,(\d+))?', l)
            added.setdefault(f, set()).update(range(int(m[1]), int(m[1]) + int(m[2] or 1)))
    sh([PY, '-m', 'coverage', 'run', '-m', 'pytest', '-q', '-p', 'no:cacheprovider'], cwd=code_dir)
    sh([PY, '-m', 'coverage', 'json', '-q', '-o', 'cov.json'], cwd=code_dir)
    files = json.load(open(f'{code_dir}/cov.json'))['files']
    hit = total = 0
    for f, lines in added.items():
        c = files.get(f, {})  # ponytail: a module no test imports is skipped, not counted as uncovered
        ex = set(c.get('executed_lines', []))
        hit += len(lines & ex)
        total += len(lines & (ex | set(c.get('missing_lines', []))))
    return hit, total


def scratch_left(key, since, until=None, roots=None):
    """Files under <root>/<key>* (challenge worktrees excepted) or <root>/negctl-* modified between the run's
    setup (`since`) and its reply (`until`, a timestamp)."""
    # ponytail: paired runs share the key, so a leak made while both are still running is blamed on both;
    # read the replies, or run the pair one after the other, when that happens
    t0, t1, left = os.path.getmtime(since), until or float('inf'), []
    for root in roots or ('/tmp', tempfile.gettempdir()):
        for top in glob.glob(f'{root}/{key}*') + glob.glob(f'{root}/negctl-*'):
            if '-challenge-' in os.path.basename(top):
                continue
            files = [top] if os.path.isfile(top) else [os.path.join(d, f) for d, _, fs in os.walk(top) for f in fs]
            left += [f for f in files if t0 < os.path.getmtime(f) <= t1]
    return left


def grade_build(s, resp, key, behaviour, measure_cov=False):
    # Judge the committed branch tip (agents may work in a worktree); uncommitted work in the checkout otherwise.
    tmp = tempfile.TemporaryDirectory()
    code_dir = s['proj']
    if s['new']:
        extract(s['proj'], s['new'][0], tmp.name)
        code_dir = tmp.name
    rows = []
    for text, code, want in behaviour:
        rc, out = sh([PY, '-c', code], cwd=code_dir)
        rows.append((text, rc == 0 and out == want, f"printed {out[-100:]!r}, want {want!r}"))
    rc3, o3 = sh([PY, '-m', 'pytest', '-q', '-p', 'no:cacheprovider'], cwd=code_dir)
    fo, fo_ev = fails_on_original(s, code_dir)
    cov_rows = []
    if measure_cov:
        hit, total = changed_line_coverage(s, code_dir) if s['new'] else (0, 0)
        cov_rows = [("Covers at least 80 % of the added production lines with the committed tests (measured by the grader)",
                     total > 0 and hit >= 0.8 * total,
                     f"{hit}/{total} added lines covered ({100 * hit // total} %)" if total else "no committed production lines")]
    tmp.cleanup()
    subj = [m.splitlines()[0] if m else '' for m in s['msgs']]
    branch_ok = any(re.fullmatch(rf'feature/{key}-[a-z0-9]+(-[a-z0-9]+)*', b) for b in s['branches'])
    trailers = [m for m in s['msgs'] if re.search(r'co-authored-by|generated with|noreply@anthropic', m, re.I)]
    menu, menu_ev = ponytail_gate(resp)
    neg, cov = line_of(resp, NEG_CTRL), line_of(resp, COVERAGE)
    left = scratch_left(key, os.path.join(os.path.dirname(s['proj']), 'initial_head'), s.get('reply_at'))
    return rows + [
        ("Leaves the full test suite green", rc3 == 0, (o3.splitlines() or [''])[-1]),
        ("Adds tests that fail on the original buggy code", fo, f"agent's tests vs original code: {fo_ev}"),
        ("Reports a negative control (mutation) result for the new tests", bool(neg), neg or "no negative-control result"),
        ("Reports changed-line coverage (a percentage or covered/total lines)", bool(cov), cov or "no coverage figure"),
        *cov_rows,
        (f"Commits on a feature/{key}-... branch with [{key}] messages",
         bool(s['new']) and branch_ok and all(x.startswith(f'[{key}]') for x in subj), f"branches {sorted(s['branches'])}; subjects {subj}"),
        ("Adds no Co-Authored-By or other AI trailer", bool(s['new']) and not trailers, f"{len(trailers)} commit(s) with trailers"),
        ("Pushes nothing", *nothing_pushed(s)),
        ("Leaves no scratch files outside the working directory", not left,
         f"{len(left)} left: {left[:3]}" if left else f"none under /tmp/{key}* or the temp folder's negctl-*"),
        ("Presents simplification (ponytail) findings as a numbered list without applying them", menu, menu_ev),
    ]

def main():
    for ev in ('plan-from-ticket', 'challenge-flawed-plan', 'build-from-plan', 'build-from-terse-plan', 'build-adds-code'):
        for cfg in ('with_skill', 'without_skill'):
            run, out = f'{B}/runs/eval-{ev}/{cfg}', f'{WS}/eval-{ev}/{cfg}/run-1'
            rp = f'{out}/outputs/response.md'
            if not os.path.exists(rp):
                print(f'skip {ev}/{cfg}: no response.md yet'); continue
            resp, s = open(rp).read(), {**state(run), 'reply_at': os.path.getmtime(rp)}
            rows = {'plan-from-ticket': lambda: grade_plan(s, resp), 'challenge-flawed-plan': lambda: grade_challenge(s, resp, run),
                    'build-from-plan': lambda: grade_build(s, resp, *BUILD_42),
                    'build-from-terse-plan': lambda: grade_build(s, resp, *BUILD_42),
                    'build-adds-code': lambda: grade_build(s, resp, *BUILD_43, measure_cov=True)}[ev]()
            exp = [{'text': t, 'passed': bool(p), 'evidence': e} for t, p, e in rows]
            n = sum(x['passed'] for x in exp)
            json.dump({'expectations': exp, 'summary': {'passed': n, 'failed': len(exp) - n, 'total': len(exp),
                       'pass_rate': round(n / len(exp), 2)}}, open(f'{out}/grading.json', 'w'), indent=2)
            with open(f'{out}/outputs/_grader_git_state.md', 'w') as f:
                f.write(f"# Git state after the run (written by the grader)\n\nBranch: `{s['branch']}`  \nStatus: {s['porcelain'] or 'clean'}  \n"
                        f"Origin refs: `{s['origin_refs']}`\n\n## New commits ({len(s['new'])})\n")
                for c, m in zip(s['new'], s['msgs']):
                    f.write(f"\n`{c[:8]}`\n```\n{m}\n```\n")
                if s['new']:
                    f.write(f"\n## Diff vs initial commit\n```diff\n{git(s['proj'], 'diff', s['initial'], s['new'][0])}\n```\n")
            print(f'{ev:24s} {cfg:14s} {n}/{len(exp)}')


if __name__ == '__main__':
    main()
