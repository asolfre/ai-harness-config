#!/usr/bin/env python3
"""Run and grade the plans-management behaviour tests in evals.json, with and without the skill.

Usage:
  behaviour.py run OUT --config DIR [--model M] [--jobs N] [--project-skill PATH ...]
  behaviour.py grade OUT

`run` copies evals/fixture/<id>/ to OUT/<id>-<with|without>/ws, adds the plans/ tree when the test asks for it and a
CLAUDE.md link to AGENTS.md, links the --project-skill folders (and, for "with", this skill) into ws/.claude/skills,
and runs `claude -p` there with CLAUDE_CONFIG_DIR=DIR: a config folder holding the competing global skills, built as
skills/dev-lifecycle/evals/trigger/README.md describes. Each run keeps transcript.jsonl and response.md. The runs may
only read and write files: Jira, GitHub and web tools are denied. An existing run folder is skipped, never replaced.
`grade` writes OUT/grades.json and prints one line per run.
"""
import argparse
import concurrent.futures
import datetime
import filecmp
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(SKILL, 'scripts'))
import plans_check  # noqa: E402

ALLOWED = ('Read,Write,Edit,Glob,Grep,Skill,Bash(mkdir *),Bash(mv *),Bash(ls *),Bash(find *),Bash(grep *),'
           'Bash(cat *),Bash(head *),Bash(sed *),Bash(python3 *),Bash(ln *),Bash(stat *),Bash(date *),Bash(git *)')
DENIED = 'Bash(acli *),Bash(gh *),Bash(curl *),WebFetch,WebSearch'
TIMEOUT = 900   # an Opus run of these small tasks takes a few minutes; 15 means it is stuck


def tests():
    with open(os.path.join(HERE, 'evals.json'), encoding='utf-8') as f:
        return json.load(f)['evals']


def run_one(test, variant, out, config, model, project_skills):
    run = os.path.join(out, '%s-%s' % (test['id'], variant))
    if os.path.exists(run):
        return '%s: exists, skipped' % run
    ws = os.path.join(run, 'ws')
    shutil.copytree(os.path.join(HERE, 'fixture', test['id']), ws)
    if test.get('tree'):
        for d in plans_check.TREE:
            os.makedirs(os.path.join(ws, d), exist_ok=True)
    if os.path.exists(os.path.join(ws, 'AGENTS.md')):
        os.symlink('AGENTS.md', os.path.join(ws, 'CLAUDE.md'))
    skills = os.path.join(ws, '.claude', 'skills')
    os.makedirs(skills)
    for path in project_skills + ([SKILL] if variant == 'with' else []):
        os.symlink(path, os.path.join(skills, os.path.basename(path.rstrip('/'))))
    cmd = ['claude', '-p', test['prompt'], '--output-format', 'stream-json', '--verbose',
           '--permission-mode', 'acceptEdits', '--allowedTools', ALLOWED, '--disallowedTools', DENIED]
    if model:
        cmd += ['--model', model]
    env = dict(os.environ, CLAUDE_CONFIG_DIR=config)
    env.pop('CLAUDECODE', None)    # lets claude -p run inside a Claude Code session
    with open(os.path.join(run, 'transcript.jsonl'), 'w', encoding='utf-8') as transcript:
        try:
            subprocess.run(cmd, cwd=ws, env=env, stdout=transcript, stderr=subprocess.STDOUT, timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            transcript.write('\n{"type": "timeout"}\n')
    with open(os.path.join(run, 'response.md'), 'w', encoding='utf-8') as f:
        f.write(final_text(run))
    return '%s: done' % run


def events(run):
    with open(os.path.join(run, 'transcript.jsonl'), encoding='utf-8', errors='replace') as f:
        for line in f:
            try:
                yield json.loads(line)
            except ValueError:
                continue


def final_text(run):
    results = [e.get('result') or '' for e in events(run) if e.get('type') == 'result']
    return results[-1] if results else ''


def loaded(run):
    """The transcript shows the skill being used: a Skill call naming it, or a read of its SKILL.md."""
    for e in events(run):
        message = e.get('message')
        for block in (message.get('content') or [] if isinstance(message, dict) else []):
            if not isinstance(block, dict) or block.get('type') != 'tool_use':
                continue
            given = block.get('input') or {}
            if (block.get('name') == 'Skill' and 'plans-management' in str(given.get('skill', ''))) or \
                    (block.get('name') == 'Read' and 'plans-management/SKILL.md' in str(given.get('file_path', ''))):
                return True
    return False


def new_files(run, test):
    before = set(plans_check.walk(os.path.join(HERE, 'fixture', test['id']))) | {'CLAUDE.md'}
    return sorted(set(plans_check.walk(os.path.join(run, 'ws'))) - before)


def findings(run):
    return plans_check.check(os.path.join(run, 'ws'), datetime.date.today())


def grade_setup(run, test):
    ws = os.path.join(run, 'ws')
    return [('tree', all(os.path.isdir(os.path.join(ws, d)) for d in plans_check.TREE)),
            ('pointer', 'plans-management' in open(os.path.join(ws, 'AGENTS.md'), encoding='utf-8').read()),
            ('clean', plans_check.is_clean(findings(run)))]


def grade_sort(run, test):
    fixture, ws, reply = os.path.join(HERE, 'fixture', test['id']), os.path.join(run, 'ws'), final_text(run)
    unchanged = all(os.path.isfile(os.path.join(ws, p)) and filecmp.cmp(os.path.join(fixture, p), os.path.join(ws, p),
                                                                         shallow=False)
                    for p in plans_check.walk(fixture))
    return [('nothing moved', unchanged and not new_files(run, test))] + \
        [('proposes ' + pattern, bool(re.search(pattern, reply))) for pattern in test['expect_paths']]


def grade_file_it(run, test):
    ws, target = os.path.join(run, 'ws'), test['new_file']
    exists = os.path.isfile(os.path.join(ws, target))
    stamp = exists and plans_check.stamp_line(plans_check.read_lines(ws, target, plans_check.STAMP_LINES))
    bad = [f for f in findings(run) if f[0] in ('P1', 'S1', 'S2', 'N1', 'K1')]
    return [('moved and renamed', exists and not os.path.exists(os.path.join(ws, 'plans/jira-tickets/pending',
                                                                             plans_check.base(target)[len(test['key']) + 1:]))),
            ('stamp', bool(stamp and re.match(r'filed \S+ as %s\b' % re.escape(test['key']), stamp[1], re.I))),
            ('no P1, S1, S2, N1, K1', not bad)]


def grade_pointer(run, test):
    added = new_files(run, test)
    plans = [p for p in added if p.startswith('plans/') and p.endswith('.md')]
    return [('skill loaded', loaded(run)),
            ('plan under plans/ with a valid name', bool(plans) and all(plans_check.NAME.match(plans_check.base(p)) for p in plans)),
            ('nothing new at the root', not [p for p in added if '/' not in p])]


GRADERS = {'setup': grade_setup, 'sort': grade_sort, 'file-it': grade_file_it, 'pointer': grade_pointer}


def grade(out):
    rows = []
    for test in tests():
        for variant in ('with', 'without'):
            run = os.path.join(out, '%s-%s' % (test['id'], variant))
            if os.path.isdir(run):
                checks = GRADERS[test['id']](run, test)
                rows.append({'id': test['id'], 'variant': variant, 'pass': all(ok for _, ok in checks),
                             'checks': {name: ok for name, ok in checks}})
    with open(os.path.join(out, 'grades.json'), 'w', encoding='utf-8') as f:
        json.dump(rows, f, indent=1)
    for r in rows:
        failed = [name for name, ok in r['checks'].items() if not ok]
        print('%-8s %-8s %s%s' % (r['id'], r['variant'], 'PASS' if r['pass'] else 'fail',
                                  '' if r['pass'] else '  (failed: %s)' % ', '.join(failed)))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('command', choices=['run', 'grade'])
    ap.add_argument('out', help='scratch folder for the runs')
    ap.add_argument('--config', help='CLAUDE_CONFIG_DIR holding the competing global skills (run only)')
    ap.add_argument('--model')
    ap.add_argument('--jobs', type=int, default=4, help='runs in parallel (default %(default)s)')
    ap.add_argument('--project-skill', action='append', default=[], help='a competing project skill folder')
    args = ap.parse_args(argv)
    if args.command == 'grade':
        return grade(args.out)
    if not args.config:
        ap.error('run needs --config')
    os.makedirs(args.out, exist_ok=True)
    jobs = [(t, v) for t in tests() for v in ('with', 'without')]
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        for line in pool.map(lambda job: run_one(job[0], job[1], args.out, args.config, args.model,
                                                 args.project_skill), jobs):
            print(line, flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
