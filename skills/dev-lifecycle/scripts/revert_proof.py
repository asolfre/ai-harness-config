#!/usr/bin/env python3
"""Revert proof: show that a commit, or a group of commits, reverts cleanly and the tests still pass.

Usage:
  revert_proof.py --worktree DIR --cmd "TEST COMMAND" [--junit GLOB] [--repo .] SHA [SHA ...]
  revert_proof.py --selftest

Works in a throwaway DETACHED worktree, never in the ticket's own tree: creates DIR at --repo's HEAD
when it does not exist, then runs `git revert --no-commit SHA...` (list a group newest first), runs
--cmd there, and finishes with `git revert --abort`. Never uses `git reset --hard`. Refuses a dirty
worktree. Test counts come from JUnit XML: put {junit} where --cmd takes a report path (a folder the
script makes and deletes, outside the worktree), or pass --junit GLOB for reports the build writes
inside the worktree (stale ones are deleted first).

Exit 0 = reverts cleanly and the tests pass; 1 = conflict or failing tests; 2 = setup error.
Remove DIR afterwards with `git worktree remove DIR` once the user agrees.
"""
import argparse
import glob
import os
import shlex
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from negative_control import PLACEHOLDER, junit_results, report_dir  # noqa: E402


def git(cwd, *args):
    return subprocess.run(['git', '-C', cwd, *args], capture_output=True, text=True)


def proof(repo, worktree, shas, cmd, junit=None):
    head = git(repo, 'rev-parse', 'HEAD').stdout.strip()
    if not os.path.exists(worktree):
        created = git(repo, 'worktree', 'add', '--detach', worktree, head)
        if created.returncode != 0:
            print('setup error: ' + created.stderr.strip())
            return 2
    if git(worktree, 'status', '--porcelain').stdout.strip():
        print(f'setup error: {worktree} is not clean')
        return 2
    if git(worktree, 'rev-parse', 'HEAD').stdout.strip() != head:
        git(worktree, 'checkout', '-q', '--detach', head)
    reverted = git(worktree, 'revert', '--no-commit', *shas)
    if reverted.returncode != 0:
        print(f'{" ".join(shas)}: REVERT CONFLICT — {reverted.stderr.strip().splitlines()[:2]}')
        git(worktree, 'revert', '--abort')
        return 1
    with report_dir(worktree, cmd, junit) as (cmd, reports):
        try:
            if reports:
                for stale in glob.glob(reports, recursive=True):
                    os.remove(stale)
            rc = subprocess.run(cmd, shell=True, cwd=worktree, capture_output=True, text=True).returncode
        finally:
            git(worktree, 'revert', '--abort')
        clean = not git(worktree, 'status', '--porcelain').stdout.strip()
        line = f'{" ".join(shas)}: reverts cleanly, command exit {rc}'
        failed = rc != 0
        if reports:
            run, failed_cases, _ = junit_results(reports)
            line += f', tests run {run}, failed {failed_cases}'
            failed = failed or run == 0 or failed_cases > 0
    print(f'{line}  |  aborted and clean again: {clean}')
    if not clean:
        return 2
    return 1 if failed else 0


def selftest():
    with tempfile.TemporaryDirectory() as tmp:
        repo = os.path.join(tmp, 'repo')
        subprocess.run(['git', 'init', '-q', repo], check=True)
        cfg = ['-c', 'user.name=t', '-c', 'user.email=t@t']

        def commit(name, msg):
            open(os.path.join(repo, name), 'w').write(msg + '\n')
            subprocess.run(['git', '-C', repo, 'add', name], check=True)
            subprocess.run(['git', '-C', repo, *cfg, 'commit', '-q', '-m', msg], check=True)
            return git(repo, 'rev-parse', 'HEAD').stdout.strip()

        base = commit('a.txt', 'base')
        extra = commit('b.txt', 'extra')
        wt = os.path.join(tmp, 'wt')
        assert proof(repo, wt, [extra], 'test -f a.txt') == 0      # reverting the extra keeps a.txt
        assert proof(repo, wt, [base], 'test -f a.txt') == 1       # reverting the base breaks the check
        assert git(wt, 'status', '--porcelain').stdout.strip() == ''
        writer, where = os.path.join(tmp, 'report.py'), os.path.join(tmp, 'where')
        open(writer, 'w').write('import os, sys\n'                  # JUnit XML into argv[1], path into argv[2]
                                'open(os.path.join(sys.argv[1], "r.xml"), "w").write(\n'
                                '    \'<testsuite><testcase classname="t.T" name="a"/></testsuite>\')\n'
                                'open(sys.argv[2], "w").write(sys.argv[1])\n')
        cmd = f'python3 -B {shlex.quote(writer)} {PLACEHOLDER} {shlex.quote(where)}'
        assert proof(repo, wt, [extra], cmd) == 0                  # counts read from the report folder
        assert not os.path.exists(open(where).read())               # which is deleted afterwards
    print('selftest OK')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('shas', nargs='*')
    p.add_argument('--worktree')
    p.add_argument('--cmd')
    p.add_argument('--junit', help='glob of JUnit XML reports, relative to the worktree (** allowed)')
    p.add_argument('--repo', default='.')
    p.add_argument('--selftest', action='store_true')
    a = p.parse_args()
    if a.selftest:
        selftest()
        return 0
    if not (a.worktree and a.cmd and a.shas):
        p.error('--worktree, --cmd and at least one SHA are required')
    if a.junit and PLACEHOLDER in a.cmd:
        p.error(f'use --junit or {PLACEHOLDER} in --cmd, not both')
    return proof(a.repo, os.path.abspath(a.worktree), a.shas, a.cmd, a.junit)


if __name__ == '__main__':
    sys.exit(main())
