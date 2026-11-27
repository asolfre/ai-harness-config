#!/usr/bin/env python3
"""Check a workspace's plans/ folder against the plans-management rules. Read-only; stdlib only.

Usage:
  plans_check.py [ROOT] [--stale-days N]   one finding per line: CODE LEVEL PATH[:LINE] MESSAGE; fix: FIX
  plans_check.py [ROOT] --list             every plans/ .md file: state, key, kind, checked, stamp, path (tab-separated)
  plans_check.py --selftest                built-in cases; prints FAIL <case> for each failure

ROOT is the workspace root (default: the current folder). Exit 1 when a finding is an error (N1, K1, S1), else 0.
Clean means no error and no T1, B1 or P1. The walk skips hidden files and folders and archive/, repos/,
sessions/, node_modules/ and .venv/.
"""
import argparse
import datetime
import os
import re
import sys
import tempfile

KINDS = 'plan|handover|followups|ticket|comment|update|review|reply|description'
KEY = r'[A-Z][A-Z0-9]+-\d+'
DATE = r'\d{4}-\d{2}-\d{2}'
NAME = re.compile(r'^(?:%s-)?(?:pr\d+-)?(?:%s)-[a-z0-9]+(?:-[a-z0-9]+)*\.md$' % (KEY, KINDS))
KIND = re.compile(r'^(?:%s-)?(?:pr\d+-)?(%s)-' % (KEY, KINDS))
KEY_PREFIX = re.compile(r'^(%s)-' % KEY)
STAMP = re.compile(r'^(?:filed (?:%s|as %s)|posted (?:%s|on %s)|applied(?: %s| to %s|: ?%s)|dropped %s'
                   r'|never posted|not filed from this draft)' % (DATE, KEY, DATE, KEY, DATE, KEY, KEY, DATE), re.I)
REF = re.compile(r'(?<![\w./-])((?:[\w.-]+/)*[\w.-]+\.md)(?![\w-])')
STRAY = re.compile(r'(^|[-_ ])(plan|handover|followups|ticket|review|reply)s?([-_ .]|$)', re.I)
SKIP_DIRS = {'archive', 'repos', 'sessions', 'node_modules', '.venv'}
TREE = ['plans/done', 'plans/jira-tickets/pending', 'plans/jira-tickets/created', 'plans/jira-tickets/dropped',
        'plans/jira-updates/pending', 'plans/jira-updates/posted', 'plans/jira-updates/dropped', 'plans/pr-comments']
NOT_STRAYS = {'AGENTS.md', 'CLAUDE.md', 'JIRA_TICKETS.md'}
HISTORY = ('jira-tickets/created', 'jira-tickets/dropped', 'jira-updates/posted', 'jira-updates/dropped')
STAMP_LINES = 10    # a stamp is the file's first line, under a title or a quote block at most
DATE_LINES = 20     # the status line sits under the title and a short header
STALE_DAYS = 14     # sweeps run about weekly, so two weeks without a re-check means a forgotten file


def walk(root):
    """Relative '/'-separated paths of the files the check reads."""
    out = []
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith('.'))
        out += [os.path.relpath(os.path.join(dirpath, f), root).replace(os.sep, '/')
                for f in sorted(files) if not f.startswith('.')]
    return out


def base(path):
    return path.rsplit('/', 1)[-1]


def state(path):
    p = path.split('/')
    if len(p) == 2:
        return 'open'
    if p[1] in ('done', 'pr-comments') and len(p) == 3:
        return p[1]
    if p[1] in ('jira-tickets', 'jira-updates') and len(p) == 4:
        return p[1] + '/' + p[2]
    return 'other'


def read_lines(root, path, n=None):
    with open(os.path.join(root, path), encoding='utf-8', errors='replace') as f:
        lines = f.read().split('\n')
    return lines if n is None else lines[:n]


def stamp_line(lines):
    """(line number, text) of the first stamp among the first STAMP_LINES lines, or None."""
    for i, line in enumerate(lines[:STAMP_LINES], 1):
        text = re.sub(r'^[\s>#*_`]+', '', line)
        if STAMP.match(text):
            return i, re.sub(r'[\s*_`]+$', '', text)
    return None


def past_dates(lines, today):
    dates = []
    for m in re.finditer(DATE, '\n'.join(lines)):
        try:
            d = datetime.date(*map(int, m.group(0).split('-')))
        except ValueError:
            continue
        if d <= today:
            dates.append(d)
    return dates


def resolves(ref, src, files, names):
    """A path resolves from the root, from the citing file's folder, or by suffix; a bare name anywhere."""
    if '/' not in ref:
        return ref in names
    for start in ('', os.path.dirname(src)):
        if os.path.normpath(os.path.join(start, ref)).replace(os.sep, '/') in files:
            return True
    rest = re.sub(r'^(?:\.\.?/)+', '', ref)
    return any(p == rest or p.endswith('/' + rest) for p in names.get(base(rest), ()))


def stale_pointers(root, src, files, names, by_name, by_rest):
    """P1: references in src to files that now live elsewhere under plans/, judged paragraph by paragraph."""
    found, paras, para = [], [], []
    for i, line in enumerate(read_lines(root, src), 1):
        if line.strip():
            para.append((i, line))
        elif para:
            paras.append(para)
            para = []
    if para:
        paras.append(para)
    for para in paras:
        text = '\n'.join(line for _, line in para)
        refs = [(m.group(1), m.start()) for m in REF.finditer(text)]
        for ref, offset in refs:
            if resolves(ref, src, files, names):
                continue
            old = base(ref)
            moved = by_name.get(old, []) + by_rest.get(old, [])
            if not moved:
                continue    # never written, or outside plans/: not a pointer this check can fix

            def named(new):
                """The paragraph already names the new path, or the key a filed draft gained."""
                if any(r != ref and base(r) == base(new) and resolves(r, src, files, names) for r, _ in refs):
                    return True
                k = KEY_PREFIX.match(base(new))
                return bool(k and not old.startswith(k.group(1) + '-')
                            and re.search(r'\b%s\b' % re.escape(k.group(1)), text))

            if all(named(p) for p in moved):
                continue
            line = para[0][0] + text.count('\n', 0, offset)
            new = moved[0]
            k = KEY_PREFIX.match(base(new))
            note = '(filed as %s)' % k.group(1) if k and not old.startswith(k.group(1) + '-') else '(now `%s`)' % new
            found.append(('P1', 'warn', src, line, '%s moved to %s' % (ref, new),
                          'update the pointer, or append "%s" to a history mention' % note))
    return found


def check(root, today, stale_days=STALE_DAYS):
    files = walk(root)
    file_set = set(files)
    names, by_name, by_rest = {}, {}, {}
    for p in files:
        names.setdefault(base(p), []).append(p)
    plans = [p for p in files if p.startswith('plans/')]
    for p in plans:
        by_name.setdefault(base(p), []).append(p)
        k = KEY_PREFIX.match(base(p))
        if k:
            by_rest.setdefault(base(p)[k.end():], []).append(p)
    found = []

    def add(code, level, path, line, message, fix):
        found.append((code, level, path, line, message, fix))

    for d in TREE:
        if not os.path.isdir(os.path.join(root, d)):
            add('T1', 'warn', d, 0, 'folder missing', 'mkdir -p ' + d)
    for p in plans:
        folder, name, st = p.rsplit('/', 1)[0], base(p), state(p)
        if not name.endswith('.md'):
            drafts = [base(q)[:-3] for q in plans if q.endswith('.md') and q.rsplit('/', 1)[0] == folder]
            if not any(name.startswith(d + '-') for d in drafts):
                add('N2', 'warn', p, 0, 'not named after a draft in its folder',
                    'rename it <draft>-<what>.<ext>, or move it next to its draft')
            continue
        if not NAME.match(name):
            add('N1', 'error', p, 0, 'name breaks <KEY>-<kind>-<slug>.md or <kind>-<slug>.md',
                'rename it: lowercase, hyphens, one of the kinds, a 2 to 5 word slug')
        key = KEY_PREFIX.match(name)
        if (st == 'jira-tickets/created' or st.startswith('jira-updates/')) and not key:
            add('K1', 'error', p, 0, 'no ticket key in the name', 'rename it <KEY>-' + name)
        if st == 'jira-tickets/pending' and key:
            add('K1', 'warn', p, 0, 'a pending ticket draft carries a key',
                'if the ticket exists, move it to jira-tickets/created/ with a Filed stamp')
        if st in HISTORY or st.endswith('/pending'):
            stamp = stamp_line(read_lines(root, p, STAMP_LINES))
            if st.endswith('/pending') and stamp:
                add('S1', 'error', p, stamp[0], 'a pending file holds a stamp: ' + stamp[1][:70],
                    'move it to created/ or posted/, or remove the stamp')
            if st in HISTORY and not stamp:
                add('S2', 'warn', p, 0, 'no stamp in the first %d lines' % STAMP_LINES,
                    'add a first line such as "Filed <date> as <KEY>" from the file\'s own text')
        if st == 'open':
            dates = past_dates(read_lines(root, p, DATE_LINES), today)
            if not dates:
                add('D1', 'warn', p, 0, 'no date in the first %d lines' % DATE_LINES,
                    'add "**Status (checked <date>):** <one line>" under the title')
            elif (today - max(dates)).days > stale_days:
                add('D1', 'warn', p, 0, 'newest date %s, %d days old' % (max(dates), (today - max(dates)).days),
                    're-check it and re-date its status line')
    for f in sorted(os.listdir(root)):
        if not f.startswith('.') and f not in NOT_STRAYS and os.path.isfile(os.path.join(root, f)) \
                and STRAY.search(os.path.splitext(f)[0]):
            add('W1', 'warn', f, 0, 'a plans-like file at the root', 'sort it into plans/')
    guide = next((g for g in ('AGENTS.md', 'CLAUDE.md') if os.path.isfile(os.path.join(root, g))), None)
    if guide is None:
        add('B1', 'warn', '-', 0, 'no AGENTS.md or CLAUDE.md', 'create AGENTS.md with the plans-management pointer')
    elif 'plans-management' not in '\n'.join(read_lines(root, guide)):
        add('B1', 'warn', guide, 0, 'no plans-management pointer', "add the pointer from the skill's SKILL.md")
    sources = ([guide] if guide else []) + [p for p in plans if p.endswith('.md') and state(p) in
                                            ('open', 'jira-tickets/pending', 'jira-updates/pending', 'pr-comments')]
    for src in sources:
        found += stale_pointers(root, src, file_set, names, by_name, by_rest)
    return sorted(found, key=lambda f: (f[0], f[2], f[3]))


def inventory(root, today):
    rows = []
    for p in walk(root):
        if not (p.startswith('plans/') and p.endswith('.md')):
            continue
        lines = read_lines(root, p, DATE_LINES)
        key, kind = KEY_PREFIX.match(base(p)), KIND.match(base(p))
        status = re.search(r'Status \(checked (%s)' % DATE, '\n'.join(lines))
        dates = past_dates(lines, today)
        stamp = stamp_line(lines)
        rows.append([state(p), key.group(1) if key else '-', kind.group(1) if kind else '-',
                     status.group(1) if status else (str(max(dates)) if dates else '-'),
                     stamp[1].replace('\t', ' ') if stamp else '-', p])
    return rows


def fmt(f):
    code, level, path, line, message, fix = f
    return '%s %s %s%s %s; fix: %s' % (code, level, path, ':%d' % line if line else '', message, fix)


def is_clean(found):
    return not any(f[1] == 'error' or f[0] in ('T1', 'B1', 'P1') for f in found)


# ----------------------------------------------------------------------------------------------- self-test

CITES = """# Plan: citations

**Status (checked 2026-11-18):** open

Draft: `plans/jira-tickets/pending/ticket-x.md`, file it when ready.

Drafted as `ticket-x.md`, filed as ABC-1.

Was `plans/jira-tickets/pending/ticket-x.md`, filed as ABC-1, now
`plans/jira-tickets/created/ABC-1-ticket-x.md`.

See `plans/plan-moved.md` for the design.

Was `plans/plan-moved.md` (now `plans/done/plan-moved.md`).

Never written: `ticket-never.md`.

Archived only: `ticket-arch.md`.
"""

FIXTURE = {
    'AGENTS.md': '- `plans/`: load the `plans-management` skill before writing there.\n',
    'JIRA_TICKETS.md': '# Jira tickets\n', 'runbook.md': '# Runbook\n', 'pr-review-pr-7.md': '# Review\n',
    '.DS_Store': '', 'plans/.DS_Store': '',
    'archive/ticket-arch.md': '# Old copy\n',
    'plans/plan-good-name.md': '# Plan\n\n**Status (checked 2026-11-10):** open\n',
    'plans/plan-stale.md': '# Plan\n\n**Status (checked 2026-10-01):** open\n',
    'plans/plan-future.md': '# Plan\n\n**Status (checked 2026-11-15):** next review 2027-01-18\n',
    'plans/plan-old-and-future.md': '# Plan\n\n**Status (checked 2026-10-01):** next review 2027-01-18\n',
    'plans/plan-undated.md': '# Plan\n\nNo date here.\n',
    'plans/plan-cites.md': CITES,
    'plans/Bad_Name.md': '# Plan\n\n**Status (checked 2026-11-18):**\n',
    'plans/done/plan-moved.md': '# Plan\n', 'plans/done/plan-demo.md': '# Demo\n',
    'plans/done/plan-demo-slides.pptx': 'x', 'plans/done/Screenshot 1.png': 'x',
    'plans/jira-tickets/pending/ticket-race.md': '# Draft, not filed\n',
    'plans/jira-tickets/pending/ticket-race-test.java': 'class T {}\n',
    'plans/jira-tickets/pending/ticket-orphan-test.java': 'class T {}\n',
    'plans/jira-tickets/pending/ABC-2-ticket-keyed.md': '# Draft, not filed\n',
    'plans/jira-tickets/pending/ticket-filed-already.md': '# T\n\nFiled 2026-11-01 as ABC-3\n',
    'plans/jira-tickets/pending/ticket-wrapped.md': '# Draft, not filed\n\nThe same fix was\nfiled since 2026-10-20 elsewhere.\n',
    'plans/jira-tickets/pending/ticket-rel.md': '# Draft\n\nSee `pending/ticket-race.md` and `../jira-tickets/created/ABC-5-ticket-plain.md`.\n',
    'plans/jira-tickets/created/ticket-nokey.md': 'Filed 2026-11-01 as ABC-4\n',
    'plans/jira-tickets/created/ABC-1-ticket-x.md': 'Filed 2026-11-01 as ABC-1\n',
    'plans/jira-tickets/created/ABC-10-ticket-arch.md': 'Filed 2026-11-01 as ABC-10\n',
    'plans/jira-tickets/created/ABC-5-ticket-plain.md': 'Filed 2026-08-20 as ABC-5\n',
    'plans/jira-tickets/created/ABC-6-ticket-quoted.md': '# T\n\n> **Filed 2026-08-20 as ABC-6.**\n',
    'plans/jira-tickets/created/ABC-7-ticket-title.md': '# FILED as ABC-7 (2026-10-07): x\n',
    'plans/jira-tickets/created/ABC-8-ticket-draft-header.md': '# Draft, not filed (2026-10-30): x\n',
    'plans/jira-tickets/created/ABC-9-ticket-not-from-draft.md': 'Not filed from this draft: filed as ABC-9 by others.\n',
    'plans/jira-updates/posted/ABC-5-comment-posted-on.md': '# POSTED on ABC-5 (comment 1, 2026-09-30)\n',
    'plans/jira-updates/posted/ABC-5-update-applied.md': '# APPLIED: ABC-5 field update\n',
    'plans/jira-updates/dropped/ABC-5-comment-dropped.md': 'Dropped 2026-10-14, never posted: overtaken.\n',
    'plans/pr-comments/ABC-5-pr12-review-never.md': 'Never posted (2026-10-28): merged first.\n',
}


def make(root, files, dirs=TREE):
    for d in dirs:
        os.makedirs(os.path.join(root, d), exist_ok=True)
    for path, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(root, path)) or root, exist_ok=True)
        with open(os.path.join(root, path), 'w', encoding='utf-8') as f:
            f.write(text)


def selftest():
    today = datetime.date(2026, 11, 19)
    results = []

    def expect(name, ok):
        results.append(ok)
        if not ok:
            print('FAIL ' + name)

    def line_of(text, needle):
        return next(i for i, line in enumerate(text.split('\n'), 1) if needle in line)

    with tempfile.TemporaryDirectory() as root:
        make(root, FIXTURE)
        found = check(root, today)

        def has(code, path, line=None, level=None):
            return any(f[0] == code and f[2] == path and (line is None or f[3] == line)
                       and (level is None or f[1] == level) for f in found)

        pend, made = 'plans/jira-tickets/pending/', 'plans/jira-tickets/created/'
        expect('t1_full_tree_quiet', not any(f[0] == 'T1' for f in found))
        expect('n1_bad_name', has('N1', 'plans/Bad_Name.md'))
        expect('n1_good_name_quiet', not has('N1', 'plans/plan-good-name.md'))
        expect('n2_screenshot', has('N2', 'plans/done/Screenshot 1.png'))
        expect('n2_companions_pass', not has('N2', 'plans/done/plan-demo-slides.pptx')
               and not has('N2', pend + 'ticket-race-test.java'))
        expect('n2_companion_without_draft', has('N2', pend + 'ticket-orphan-test.java'))
        expect('hidden_files_ignored', not any(f[2].endswith('.DS_Store') for f in found))
        expect('k1_created_without_key', has('K1', made + 'ticket-nokey.md', level='error'))
        expect('k1_key_on_pending_draft', has('K1', pend + 'ABC-2-ticket-keyed.md', level='warn'))
        expect('s1_pending_holds_stamp', has('S1', pend + 'ticket-filed-already.md', line=3))
        expect('s1_wrapped_filed_since', not has('S1', pend + 'ticket-wrapped.md'))
        expect('s2_stamp_forms_pass', not any(f[0] == 'S2' and f[2] != made + 'ABC-8-ticket-draft-header.md'
                                              for f in found))
        expect('s2_draft_not_filed_header', has('S2', made + 'ABC-8-ticket-draft-header.md'))
        expect('d1_recent_quiet', not has('D1', 'plans/plan-good-name.md'))
        expect('d1_stale', has('D1', 'plans/plan-stale.md'))
        expect('d1_undated', has('D1', 'plans/plan-undated.md'))
        expect('d1_future_date_skipped', not has('D1', 'plans/plan-future.md')
               and has('D1', 'plans/plan-old-and-future.md'))
        cites = 'plans/plan-cites.md'
        expect('p1_filed_ticket_reported', has('P1', cites, line_of(CITES, 'Draft: `plans/jira')))
        expect('p1_key_named_skipped', not has('P1', cites, line_of(CITES, 'Drafted as')))
        expect('p1_now_new_path_skipped', not has('P1', cites, line_of(CITES, 'Was `plans/jira')))
        expect('p1_moved_plan_reported', has('P1', cites, line_of(CITES, 'See `plans/plan-moved')))
        expect('p1_now_moved_skipped', not has('P1', cites, line_of(CITES, 'Was `plans/plan-moved')))
        expect('p1_never_written_quiet', not has('P1', cites, line_of(CITES, 'Never written')))
        expect('p1_archive_never_resolves', has('P1', cites, line_of(CITES, 'Archived only')))
        expect('p1_relative_paths_resolve', not has('P1', pend + 'ticket-rel.md'))
        expect('w1_root_review', has('W1', 'pr-review-pr-7.md'))
        expect('w1_index_and_runbook_quiet', not has('W1', 'JIRA_TICKETS.md') and not has('W1', 'runbook.md'))
        expect('b1_pointer_found', not any(f[0] == 'B1' for f in found))
        expect('not_clean_with_errors', not is_clean(found))
        rows = inventory(root, today)
        expect('list_prints_stamp', any(r[5] == made + 'ABC-6-ticket-quoted.md' and r[4] == 'Filed 2026-08-20 as ABC-6.'
                                        and r[1] == 'ABC-6' and r[2] == 'ticket' for r in rows))
        expect('list_prints_status_date', any(r[5] == 'plans/plan-good-name.md' and r[3] == '2026-11-10' for r in rows))

    with tempfile.TemporaryDirectory() as root:
        make(root, {'AGENTS.md': '# Guidance\n', 'plans/plan-ok.md': '**Status (checked 2026-11-18):** open\n'},
             dirs=[d for d in TREE if d != 'plans/jira-updates/dropped'])
        found = check(root, today)
        expect('t1_missing_folder', any(f[0] == 'T1' and f[2] == 'plans/jira-updates/dropped' for f in found))
        expect('b1_no_pointer', any(f[0] == 'B1' and f[2] == 'AGENTS.md' for f in found))

    with tempfile.TemporaryDirectory() as root:
        make(root, {'AGENTS.md': 'load the `plans-management` skill\n',
                    'plans/plan-ok.md': '**Status (checked 2026-11-18):** open\n'})
        expect('clean_workspace', is_clean(check(root, today)))

    print('%d cases, %d failed' % (len(results), results.count(False)))
    return 0 if all(results) else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('root', nargs='?', default='.', help='workspace root (default: the current folder)')
    ap.add_argument('--stale-days', type=int, default=STALE_DAYS, help='D1 threshold in days (default %(default)s)')
    ap.add_argument('--list', action='store_true', help='print the inventory instead of the findings')
    ap.add_argument('--selftest', action='store_true', help='run the built-in cases')
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if not os.path.isdir(args.root):
        print('not a folder: %s' % args.root, file=sys.stderr)
        return 2
    today = datetime.date.today()
    if args.list:
        for row in inventory(args.root, today):
            print('\t'.join(row))
        return 0
    found = check(args.root, today, args.stale_days)
    for f in found:
        print(fmt(f))
    errors = sum(1 for f in found if f[1] == 'error')
    print('%d findings, %d errors: %s' % (len(found), errors, 'clean' if is_clean(found) else 'not clean'))
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
