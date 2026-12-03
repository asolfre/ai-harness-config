#!/usr/bin/env python3
"""Changed-line coverage: intersect coverage reports with the production lines a branch adds or modifies.

Usage:
  changed_coverage.py REPORT [REPORT ...] [--base REF] [--repo .] [--min 80] [--committed-only]
  changed_coverage.py --selftest

REPORT is a JaCoCo XML (Java/Kotlin), an LCOV .info (JS/TS) or a Cobertura XML (coverage.py and
others); pass several for multi-module builds. Changed lines are the '+' side of
`git diff -U0 <merge-base>` against the working tree, plus every line of untracked files, so
uncommitted work counts; --committed-only diffs <merge-base>..HEAD instead. --base defaults to
origin/HEAD. Test files are excluded. Prints a per-file markdown table and the aggregate; exits 1
when --min is given and the aggregate is below it.
Run the tests (fresh, not cached) and the coverage task first: a stale report gives stale numbers.
"""
import argparse
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

CODE = re.compile(r'\.(java|kt|kts|scala|groovy|ts|tsx|js|jsx|mjs|cjs|py|go|swift|rb|cs)$')
TEST = re.compile(r'(^|/)(src/test|src/testFixtures|tests?|__tests__|spec|integration-tests|functional-tests)/'
                  r'|\.(test|spec)\.[^/]+$|_test\.[^/]+$|(^|/)test_[^/]+\.py$|(^|/)conftest\.py$')


def git(repo, *args):
    return subprocess.run(['git', '-C', repo, *args], check=True, capture_output=True, text=True).stdout


def default_base(repo):
    for ref in (['symbolic-ref', '--short', 'refs/remotes/origin/HEAD'],):
        try:
            return git(repo, *ref).strip()
        except subprocess.CalledProcessError:
            pass
    for b in ('origin/main', 'origin/master', 'origin/develop'):
        if subprocess.run(['git', '-C', repo, 'rev-parse', '--verify', '-q', b], capture_output=True).returncode == 0:
            return b
    sys.exit('cannot determine the base branch; pass --base')


def parse_diff(text):
    files, cur = {}, None
    for line in text.splitlines():
        if line.startswith('+++ '):
            path = line[4:].strip()
            cur = None if path == '/dev/null' else re.sub(r'^b/', '', path)
        elif line.startswith('@@') and cur:
            m = re.match(r'@@ -\S+ \+(\d+)(?:,(\d+))? @@', line)
            start, count = int(m.group(1)), int(m.group(2) or 1)
            files.setdefault(cur, set()).update(range(start, start + count))
    return files


def changed_lines(repo, base, committed_only):
    mb = git(repo, 'merge-base', base, 'HEAD').strip()
    files = parse_diff(git(repo, 'diff', '-U0', '--no-color', '--no-ext-diff', mb, *(['HEAD'] if committed_only else [])))
    if not committed_only:
        for f in git(repo, 'ls-files', '--others', '--exclude-standard').splitlines():
            try:
                with open(os.path.join(repo, f), errors='replace') as fh:
                    files[f] = set(range(1, sum(1 for _ in fh) + 1))
            except OSError:
                pass
    return {f: lines for f, lines in files.items() if lines and CODE.search(f) and not TEST.search(f)}


def resolve(key, report_dir, repo):
    """Repo-relative path when the report path can be located on disk; otherwise keep it as a suffix key."""
    if os.path.isabs(key):
        return os.path.relpath(key, repo) if key.startswith(repo + os.sep) else key
    d = report_dir
    while d.startswith(repo):
        cand = os.path.join(d, key)
        if os.path.isfile(cand):
            return os.path.relpath(cand, repo)
        if d == repo:
            break
        d = os.path.dirname(d)
    return key


def merge(cov, key, n, hit):
    lines = cov.setdefault(key, {})
    lines[n] = lines.get(n, False) or hit


def parse_report(path, repo):
    """Return {repo-path-or-suffix: {line: covered}} for any of the three formats."""
    with open(path, errors='replace') as fh:
        text = fh.read()
    rdir, cov = os.path.dirname(os.path.abspath(path)), {}
    if text.lstrip().startswith('<'):
        root = ET.fromstring(re.sub(r'<!DOCTYPE[^>]*>', '', text))
        if root.tag == 'report':  # JaCoCo: keys are package/File.java suffixes
            for pkg in root.iter('package'):
                for sf in pkg.findall('sourcefile'):
                    key = f"{pkg.get('name')}/{sf.get('name')}".lstrip('/')
                    for ln in sf.findall('line'):
                        merge(cov, key, int(ln.get('nr')), int(ln.get('ci', 0)) > 0)
        else:  # Cobertura: filename is relative to one of the <source> dirs
            sources = [s.text.strip() for s in root.iter('source') if s.text and s.text.strip()]
            for cls in root.iter('class'):
                name = cls.get('filename')
                key = next((os.path.join(s, name) for s in sources if os.path.isfile(os.path.join(s, name))), name)
                for ln in cls.iter('line'):
                    merge(cov, resolve(key, rdir, repo), int(ln.get('number')), int(ln.get('hits', 0)) > 0)
    else:  # LCOV
        cur = None
        for line in text.splitlines():
            if line.startswith('SF:'):
                cur = resolve(line[3:].strip(), rdir, repo)
            elif line.startswith('DA:') and cur:
                n, hits = line[3:].split(',')[:2]
                merge(cov, cur, int(n), int(float(hits)) > 0)
            elif line.strip() == 'end_of_record':
                cur = None
    return cov


def ranges(nums):
    out = []
    for n in sorted(nums):
        if out and n == out[-1][1] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ', '.join(str(a) if a == b else f'{a}-{b}' for a, b in out)


def intersect(changed, cov):
    rows, matched, ambiguous = [], set(), []
    for key, lines in cov.items():
        hits = [f for f in changed if f == key or f.endswith('/' + key)]
        if len(hits) > 1:  # e.g. two modules with the same package path: do not guess
            ambiguous.append((key, hits))
            matched.update(hits)
            continue
        for f in hits:
            hit = changed[f] & lines.keys()
            if hit:
                rows.append((f, len(hit), sum(lines[n] for n in hit), sorted(n for n in hit if not lines[n])))
            matched.add(f)
    missing = sorted(f for f in changed if f not in matched)
    return sorted(rows), missing, ambiguous


def report(rows, missing, ambiguous, minimum):
    print('| File | Changed (instrumented) | Covered | % | Uncovered lines |\n|---|---|---|---|---|')
    for f, total, covered, unc in rows:
        print(f'| `{f}` | {total} | {covered} | {100 * covered / total:.0f} % | {ranges(unc)} |')
    total, covered = sum(r[1] for r in rows), sum(r[2] for r in rows)
    pct = 100 * covered / total if total else None
    if pct is None:  # 0/0 is not 100 %: nothing was measured
        print('\n**Aggregate: no changed production lines to measure** (deletions only, or nothing instrumented) — '
              'coverage proves nothing here; the negative controls are the evidence')
    else:
        verdict = '' if minimum is None else (' — OK' if pct >= minimum else f' — BELOW {minimum:g} %')
        print(f'\n**Aggregate: {covered}/{total} changed production lines covered = {pct:.1f} %**{verdict}')
    if ambiguous:
        print('\nAmbiguous (one report entry matches several changed files; not counted):')
        print('\n'.join(f'- `{k}` → {", ".join(h)}' for k, h in ambiguous))
    if missing:
        print('\nChanged production files with no coverage data (module not in the report, or not instrumented):')
        print('\n'.join(f'- `{f}`' for f in missing))
    return 1 if minimum is not None and pct is not None and pct < minimum else 0


def selftest():
    import tempfile
    diff = ('+++ b/mod/src/main/java/com/x/Foo.java\n@@ -10,0 +11,3 @@\n@@ -20 +23 @@\n'
            '+++ /dev/null\n+++ b/web/src/a.ts\n@@ -1,2 +1,2 @@\n')
    assert parse_diff(diff) == {'mod/src/main/java/com/x/Foo.java': {11, 12, 13, 23}, 'web/src/a.ts': {1, 2}}
    for t in ('mod/src/test/java/FooTest.java', 'tests/test_x.py', 'pkg/test_y.py', 'a/b.spec.ts', 'x_test.go', 'conftest.py'):
        assert TEST.search(t), t
    for p in ('src/latest.py', 'src/contest/a.py', 'web/src/a.ts'):
        assert not TEST.search(p), p
    with tempfile.TemporaryDirectory() as repo:
        repo = os.path.realpath(repo)
        for rel in ('packages/a/src/index.ts', 'packages/b/src/index.ts', 'packages/a/coverage/x', 'packages/b/coverage/x'):
            os.makedirs(os.path.dirname(os.path.join(repo, rel)), exist_ok=True)
            open(os.path.join(repo, rel), 'w').write('x\n')
        la, lb = (os.path.join(repo, f'packages/{p}/coverage/lcov.info') for p in 'ab')
        open(la, 'w').write('SF:src/index.ts\nDA:1,0\nend_of_record\n')
        open(lb, 'w').write('SF:src/index.ts\nDA:1,5\nend_of_record\n')
        jac = os.path.join(repo, 'j.xml')
        open(jac, 'w').write('<?xml version="1.0"?><!DOCTYPE report PUBLIC "x" "y"><report name="r"><package name="com/x">'
                             '<sourcefile name="Foo.java"><line nr="11" mi="0" ci="2"/><line nr="12" mi="3" ci="0"/>'
                             '<line nr="23" mi="0" ci="1"/></sourcefile></package></report>')
        cov = {}
        for r in (la, lb, jac):
            for k, ls in parse_report(r, repo).items():
                for n, h in ls.items():
                    merge(cov, k, n, h)
        assert cov['packages/a/src/index.ts'] == {1: False} and cov['packages/b/src/index.ts'] == {1: True}, cov
        changed = {'packages/a/src/index.ts': {1}, 'packages/b/src/index.ts': {1}, 'mod/src/main/java/com/x/Foo.java': {11, 12, 23}}
        rows, missing, amb = intersect(changed, cov)
        assert rows == [('mod/src/main/java/com/x/Foo.java', 3, 2, [12]), ('packages/a/src/index.ts', 1, 0, [1]),
                        ('packages/b/src/index.ts', 1, 1, [])], rows
        assert missing == [] and amb == []
    rows, missing, amb = intersect({'m1/src/main/java/com/x/Foo.java': {1}, 'm2/src/main/java/com/x/Foo.java': {1}},
                                   {'com/x/Foo.java': {1: True}})
    assert rows == [] and len(amb) == 1 and missing == []
    assert ranges([1, 2, 3, 7, 9, 10]) == '1-3, 7, 9-10'
    import contextlib, io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):  # deletion-only change: no claim of 100 %, --min not applicable
        assert report([], [], [], 80) == 0
    assert 'no changed production lines to measure' in buf.getvalue() and '%**' not in buf.getvalue(), buf.getvalue()
    with contextlib.redirect_stdout(io.StringIO()):
        assert report([('a.py', 4, 2, [3, 4])], [], [], 80) == 1
    print('selftest OK')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('reports', nargs='*')
    ap.add_argument('--base')
    ap.add_argument('--repo', default='.')
    ap.add_argument('--min', type=float)
    ap.add_argument('--committed-only', action='store_true')
    ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.reports:
        ap.error('give at least one coverage report')
    repo = os.path.realpath(git(a.repo, 'rev-parse', '--show-toplevel').strip())
    cov = {}
    for r in a.reports:
        for key, lines in parse_report(r, repo).items():
            for n, hit in lines.items():
                merge(cov, key, n, hit)
    changed = changed_lines(repo, a.base or default_base(repo), a.committed_only)
    return report(*intersect(changed, cov), a.min)


if __name__ == '__main__':
    sys.exit(main())
