#!/usr/bin/env python3
"""Negative control: break one behaviour, prove the targeted tests catch it, restore and prove the restore.

Usage:
  negative_control.py --file F (--old S --new S | --old-file A --new-file B) --cmd "TEST COMMAND"
                      [--junit GLOB] [--expect NAME ...] [--repo .]
  negative_control.py --selftest

Replaces one exact, unique occurrence of the old text in F with the new text, runs --cmd from --repo,
then restores F byte for byte and verifies its hash — also when --cmd crashes. JUnit XML reports give
the verdict: failing test names plus the first lines of each failure message (quote one to show it
failed for the right reason). Put {junit} where --cmd takes a report path (pytest
--junitxml={junit}/r.xml): the script makes that folder, reads it and deletes it, so nothing is left
behind. Use --junit GLOB (relative to --repo) only for reports the build writes inside the project
(Gradle build/test-results); stale ones are deleted first. With neither, a non-zero exit of --cmd counts
as caught, and the last lines of its output are printed so the failure can be quoted. --expect NAME (requires {junit} in --cmd or --junit; substring of "Class.method", or "Class.<display name>" with @DisplayName or a parameterized case) must be among the failures. Also checks that the
run left no new "TEMP negative control" marker in the repo, tracked or untracked; markers that were
there before the run (a doc quoting the convention) are listed, not counted.

Exit 0 = caught; 1 = NOT caught (the tests do not pin the behaviour); 2 = setup error (text not found
or not unique, --expect without JUnit report, no tests ran, restore failed).
Force re-execution in --cmd (e.g. Gradle --rerun): a cached pass proves nothing. Run it in the
ticket's own worktree, never in a tree another session uses.
"""
import argparse
import collections
import contextlib
import glob
import hashlib
import io
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

MARKER = 'TEMP negative control'
PLACEHOLDER = '{junit}'


@contextlib.contextmanager
def report_dir(repo, cmd, junit=None):
    """Yield (cmd, glob of its JUnit reports or None). {junit} in cmd becomes a fresh folder that is
    deleted on exit; a --junit glob is relative to repo."""
    if PLACEHOLDER not in cmd:
        reports = os.path.join(repo, junit) if junit else None
        yield cmd, reports
        return
    folder = tempfile.mkdtemp(prefix='negctl-')
    try:
        yield cmd.replace(PLACEHOLDER, shlex.quote(folder)), os.path.join(folder, '**', '*.xml')
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def junit_results(pattern):
    """(tests run, failing test cases, {"Class.method": first failure lines}) from JUnit XML files matching pattern.

    Counts failing cases, not names: parameterized runs (e.g. one per token type) can share one name."""
    run, failed, failures = 0, 0, {}
    for path in glob.glob(pattern, recursive=True):
        for case in ET.parse(path).getroot().iter('testcase'):
            run += 1
            problem = case.find('failure')
            if problem is None:
                problem = case.find('error')
            if problem is not None:
                failed += 1
                name = case.get('classname', '').rsplit('.', 1)[-1] + '.' + case.get('name', '')
                failures.setdefault(name, (problem.get('message') or problem.text or '').strip().splitlines()[:3])
    return run, failed, failures


def marker_lines(repo):
    """Multiset of "path:text" lines holding MARKER, tracked or untracked (git-ignored files are skipped)."""
    result = subprocess.run(['git', '-C', repo, 'grep', '--untracked', MARKER], capture_output=True, text=True)
    return collections.Counter(result.stdout.splitlines())


def control(repo, file, old, new, cmd, junit=None, expect=()):
    path = os.path.join(repo, file)
    original = open(path, 'rb').read()
    text = original.decode('utf-8')
    if text.count(old) != 1:
        print(f'setup error: old text occurs {text.count(old)} times in {file} (must be exactly once)')
        return 2
    if expect and not junit and PLACEHOLDER not in cmd:
        print(f'setup error: --expect requires --junit or {PLACEHOLDER} in --cmd')
        return 2
    digest = hashlib.sha256(original).hexdigest()
    before = marker_lines(repo)
    with report_dir(repo, cmd, junit) as (cmd, reports):
        try:
            open(path, 'wb').write(text.replace(old, new).encode('utf-8'))
            if reports:
                for stale in glob.glob(reports, recursive=True):
                    os.remove(stale)
            result = subprocess.run(cmd, shell=True, cwd=repo, capture_output=True, text=True)
            rc = result.returncode
        finally:
            open(path, 'wb').write(original)
        restored = hashlib.sha256(open(path, 'rb').read()).hexdigest() == digest
        markers = sorted((marker_lines(repo) - before).elements())
        print(f'mutation: {file}  |  command exit {rc}')
        if reports:
            run, failed, failures = junit_results(reports)
            print(f'tests run: {run}  failed: {failed}')
            for name, lines in sorted(failures.items()):
                print(f'  FAIL {name}: {" / ".join(lines)}')
            if run == 0:
                print('setup error: no tests ran (compile error, wrong filter, or no report written)')
                return 2
            missing = [e for e in expect if not any(e in name for name in failures)]
            caught = bool(failures) and not missing
            if missing:
                print(f'  expected failures not seen: {missing}')
        else:
            caught = rc != 0
            if caught:  # no report to read the failure from: show the end of the output instead
                for line in [l for l in (result.stdout + result.stderr).splitlines() if l.strip()][-8:]:
                    print('  | ' + line)
    print(f'verdict: {"CAUGHT" if caught else "NOT CAUGHT"}  |  restored: {restored}  |  '
          f'TEMP markers left: {len(markers)}')
    for line in markers:
        print('  ' + line)
    for line in sorted(before.elements()):
        print('  already in the repo, not counted: ' + line)
    if not restored or markers:
        return 2
    return 0 if caught else 1


def selftest():
    with tempfile.TemporaryDirectory() as repo:
        subprocess.run(['git', 'init', '-q', repo], check=True)
        open(os.path.join(repo, 'calc.py'), 'w').write('def add(a, b):\n    return a + b  # sum\n')
        check = 'python3 -B -c "import calc; assert calc.add(1, 2) == 3"'
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            assert control(repo, 'calc.py', 'a + b', 'a - b', check) == 0      # pinned → caught
        assert '| AssertionError' in out.getvalue()                           # and the failure is quoted
        assert control(repo, 'calc.py', '# sum', '# total', check) == 1        # not pinned → not caught
        assert control(repo, 'calc.py', 'nowhere', 'x', check) == 2            # setup error
        assert open(os.path.join(repo, 'calc.py')).read().endswith('a + b  # sum\n')
        open(os.path.join(repo, 'report.py'), 'w').write(          # writes JUnit XML into argv[1]
            'import os, sys, calc\n'
            'bad = "" if calc.add(1, 2) == 3 else \'<failure message="add broke"/>\'\n'
            'open(os.path.join(sys.argv[1], "r.xml"), "w").write(\n'
            '    \'<testsuite><testcase classname="t.T" name="test_add">\' + bad + "</testcase></testsuite>")\n'
            'open("where", "w").write(sys.argv[1])\n')
        assert control(repo, 'calc.py', 'a + b', 'a - b', f'python3 -B report.py {PLACEHOLDER}') == 0
        assert not os.path.exists(open(os.path.join(repo, 'where')).read())   # report folder deleted
        both = subprocess.run([sys.executable, os.path.abspath(__file__), '--file', 'calc.py', '--old', 'x',
                               '--new', 'y', '--cmd', PLACEHOLDER, '--junit', '*.xml', '--repo', repo],
                              capture_output=True, text=True)
        assert both.returncode == 2 and 'not both' in both.stderr             # one report source only
        no_junit = subprocess.run([sys.executable, os.path.abspath(__file__), '--file', 'calc.py', '--old', 'a + b',
                                   '--new', 'a - b', '--cmd', check, '--expect', 'test_add', '--repo', repo],
                                  capture_output=True, text=True)
        assert no_junit.returncode == 2 and '--expect requires' in no_junit.stderr
        assert control(repo, 'calc.py', 'a + b', 'a - b', check, expect=['test_add']) == 2
        open(os.path.join(repo, 'README.md'), 'w').write(f'Mark the edit with a `{MARKER}` comment.\n')
        assert control(repo, 'calc.py', 'a + b', 'a - b', check) == 0          # a doc quoting it is no leftover
        leave = f'python3 -c "open(\'left.py\', \'w\').write(\'# {MARKER}\\n\')"; {check}'
        assert control(repo, 'calc.py', 'a + b', 'a - b', leave) == 2          # one the run left, untracked
    print('selftest OK')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--file')
    p.add_argument('--old')
    p.add_argument('--new')
    p.add_argument('--old-file')
    p.add_argument('--new-file')
    p.add_argument('--cmd')
    p.add_argument('--junit', help='glob of JUnit XML reports, relative to --repo (** allowed)')
    p.add_argument('--expect', nargs='*', default=[])
    p.add_argument('--repo', default='.')
    p.add_argument('--selftest', action='store_true')
    a = p.parse_args()
    if a.selftest:
        selftest()
        return 0
    old = open(a.old_file).read() if a.old_file else a.old
    new = open(a.new_file).read() if a.new_file else a.new
    if not (a.file and a.cmd and old is not None and new is not None):
        p.error('--file, --cmd and the old/new text are required')
    if a.junit and PLACEHOLDER in a.cmd:
        p.error(f'use --junit or {PLACEHOLDER} in --cmd, not both')
    if a.expect and not a.junit and PLACEHOLDER not in a.cmd:
        p.error(f'--expect requires --junit or {PLACEHOLDER} in --cmd')
    return control(a.repo, a.file, old, new, a.cmd, a.junit, a.expect)


if __name__ == '__main__':
    sys.exit(main())
