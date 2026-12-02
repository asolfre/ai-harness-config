#!/usr/bin/env python3
"""Add draft review comments to YOUR pending review on a GitHub PR — never submits, never publishes.

Usage:
  pending_review.py list   OWNER/REPO N
  pending_review.py check  OWNER/REPO N DRAFTS.md
  pending_review.py post   OWNER/REPO N DRAFTS.md [--only C1,C3] [--apply] [--allow-stale-review]
  pending_review.py update OWNER/REPO N DRAFTS.md [--only C1,C3] [--apply]
  pending_review.py --selftest

DRAFTS.md holds one section per comment (the pr-review skill's format); a range anchors a
multi-line comment:
  ### C3 — `path/to/File.java:123`        or        ### C4 — `config/app.yml:40-42`
  <markdown body, fenced blocks allowed, until the next heading outside a fence>

post/update are dry runs unless --apply. GitHub allows one pending review per user per PR: it is reused,
or created without an `event` (so it stays PENDING). Threads are added with GraphQL
addPullRequestReviewThread; edits use updatePullRequestReviewComment (REST PATCH 404s on pending
comments). There is deliberately no submit command: the user submits in the GitHub UI.
Needs an authenticated `gh`.
"""
import argparse
import json
import re
import subprocess
import sys

DRAFT = re.compile(r'^###\s+(\S+)\s+[—–-]\s+`([^`]+?):(\d+)(?:-(\d+))?`\s*$')
HUNK = re.compile(r'^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@')
FENCE = re.compile(r'^\s*(`{3,}|~{3,})')


def gh_json(args, payload=None):
    p = subprocess.run(['gh', 'api', *args], input=None if payload is None else json.dumps(payload),
                       capture_output=True, text=True)
    if p.returncode != 0:
        sys.exit(f'gh api failed: {(p.stderr or p.stdout).strip()}')
    return json.loads(p.stdout) if p.stdout.strip() else None


def graphql(query, **variables):
    res = gh_json(['graphql', '--input', '-'], {'query': query, 'variables': variables})
    if not res or res.get('errors') or 'data' not in res:
        sys.exit(f'GraphQL error: {res}')
    return res['data']


def parse_drafts(text):
    """Return (drafts, warnings). Headings inside fenced blocks are body text, not boundaries."""
    drafts, warnings, cur, fence = [], [], None, None
    for i, line in enumerate(text.splitlines(), 1):
        f = FENCE.match(line)
        if fence:
            if f and f.group(1)[0] == fence[0] and len(f.group(1)) >= len(fence):
                fence = None
        elif f:
            fence = f.group(1)
        else:
            m = DRAFT.match(line)
            if m:
                cur = {'id': m.group(1), 'path': m.group(2), 'line': int(m.group(4) or m.group(3)),
                       'start': int(m.group(3)) if m.group(4) else None, 'body': []}
                drafts.append(cur)
                continue
            if re.match(r'^#{1,3}\s', line):
                if line.startswith('### '):
                    warnings.append(f'line {i}: not a draft heading (### ID — `path:line`), ignored: {line.strip()}')
                cur = None
                continue
        if cur is not None:
            cur['body'].append(line)
    if fence:
        warnings.append('unclosed code fence at end of file')
    for d in drafts:
        d['body'] = '\n'.join(d['body']).strip()
    ids = [d['id'] for d in drafts]
    warnings += [f'duplicate draft id {x}' for x in sorted({x for x in ids if ids.count(x) > 1})]
    return drafts, warnings


def right_lines(patch):
    """New-side line numbers a review comment can anchor to (lines inside the diff hunks)."""
    lines = set()
    for line in (patch or '').splitlines():
        m = HUNK.match(line)
        if m:
            start, count = int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1)
            lines.update(range(start, start + count))
    return lines


def pr_state(repo, n):
    owner, name = repo.split('/')
    data = graphql('''query($owner:String!,$name:String!,$n:Int!){ viewer{login}
      repository(owner:$owner,name:$name){ pullRequest(number:$n){ id url headRefOid state author{login}
        reviews(first:20, states:PENDING){ nodes{ id author{login} commit{oid}
          comments(first:100){ nodes{ id path line originalLine startLine originalStartLine body } } } } } } }''',
                   owner=owner, name=name, n=n)
    pr = data['repository']['pullRequest']
    mine = [r for r in pr['reviews']['nodes'] if r['author']['login'] == data['viewer']['login']]
    pr['pending'] = mine[0] if mine else None
    pr['viewer'] = data['viewer']['login']
    return pr


def anchors(repo, n):
    pages = gh_json(['--paginate', '--slurp', f'repos/{repo}/pulls/{n}/files'])
    files = [f for page in pages for f in page] if pages and isinstance(pages[0], list) else (pages or [])
    return {f['filename']: (None if 'patch' not in f else right_lines(f['patch'])) for f in files}


def anchor_status(d, valid):
    if not d['body']:
        return 'BAD (empty body)'
    if d['line'] < 1 or (d['start'] is not None and d['start'] < 1):
        return 'BAD (line numbers must be >= 1)'
    if d['start'] is not None and d['start'] >= d['line']:
        return 'BAD (range start must be < end line)'
    if d['path'] not in valid:
        return 'BAD (file not in PR)'
    if valid[d['path']] is None:
        return 'UNKNOWN (no patch from GitHub; large diff)'
    want = range(d['start'] if d['start'] is not None else d['line'], d['line'] + 1)
    return 'ok' if all(x in valid[d['path']] for x in want) else 'BAD (line outside the diff hunks)'


def where(d):
    return f"{d['path']}:{d['start']}-{d['line']}" if d['start'] is not None else f"{d['path']}:{d['line']}"


def matches(pending, d):
    """Pending comments at the same anchor: path, end line AND range start (None for a single line).
    A range ending on line 30 and a single-line comment on line 30 are different anchors."""
    out = []
    for c in (pending or {}).get('comments', {}).get('nodes', []):
        start = c.get('startLine') or c.get('originalStartLine')
        if c['path'] == d['path'] and d['line'] in (c['line'], c['originalLine']) and start == d['start']:
            out.append(c)
    return out


def select(drafts, only):
    if not only:
        return drafts
    wanted = set(only.split(','))
    missing = wanted - {d['id'] for d in drafts}
    if missing:
        sys.exit(f'unknown draft id(s): {", ".join(sorted(missing))}')
    return [d for d in drafts if d['id'] in wanted]


def first_line(body):
    return (body.splitlines() or [''])[0][:90]


def stale(pr):
    p = pr['pending']
    return bool(p and p.get('commit') and p['commit']['oid'] != pr['headRefOid'])


def header(pr):
    p = pr['pending']
    own = '  ⚠ this is the viewer\'s OWN PR' if pr['author'] and pr['author']['login'] == pr['viewer'] else ''
    print(f'PR {pr["url"]} ({pr["state"]}) head {pr["headRefOid"][:8]}{own}')
    if not p:
        print('Pending review: none (post --apply creates one, PENDING, no event)')
    else:
        print(f'Pending review {p["id"]} started on {p["commit"]["oid"][:8] if p.get("commit") else "?"}'
              + ('  ⚠ OLDER than the head: line numbers may not match' if stale(pr) else ''))


def cmd_list(repo, n):
    pr = pr_state(repo, n)
    header(pr)
    for c in (pr['pending'] or {}).get('comments', {}).get('nodes', []):
        print(f'  {c["id"]}  {c["path"]}:{c["line"] or c["originalLine"]}  {first_line(c["body"])}')


def cmd_check(drafts, repo, n):
    valid, bad = anchors(repo, n), 0
    for d in drafts:
        st = anchor_status(d, valid)
        bad += st.startswith('BAD')
        print(f'{d["id"]:>5}  {where(d)}  {st}')
    return 1 if bad else 0


def cmd_post(drafts, repo, n, apply, allow_stale):
    pr, valid = pr_state(repo, n), anchors(repo, n)
    header(pr)
    pending, todo = pr['pending'], []
    for d in drafts:
        st, dup = anchor_status(d, valid), matches(pending, d)
        if dup:
            same = any(c['body'].strip() == d['body'] for c in dup)
            action = 'skip: already in pending review' if same else 'skip: a pending comment sits on this anchor — use update'
        else:
            action = 'skip: ' + st if not st.startswith(('ok', 'UNKNOWN')) else 'add'
        print(f'{d["id"]:>5}  {where(d)}  [{action}]  {first_line(d["body"])}')
        if action == 'add':
            todo.append(d)
    if not apply:
        print(f'\nDry run: {len(todo)} comment(s) would be added. Re-run with --apply to add them.')
        return 0
    if stale(pr) and not allow_stale:
        sys.exit('Your pending review was started on an older commit. Submit or discard it in the UI first, '
                 'or re-run with --allow-stale-review if the lines still match.')
    if todo and not pending:
        res = graphql('mutation($pr:ID!,$sha:GitObjectID!){ addPullRequestReview(input:{pullRequestId:$pr, commitOID:$sha})'
                      '{ pullRequestReview{ id state } } }', pr=pr['id'], sha=pr['headRefOid'])
        pending = res['addPullRequestReview']['pullRequestReview']
        if pending['state'] != 'PENDING':
            sys.exit(f'refusing to continue: review state is {pending["state"]}')
    for d in todo:
        args = dict(r=pending['id'], path=d['path'], line=d['line'], body=d['body'])
        extra_sig, extra_in = '', ''
        if d['start'] is not None:
            args['start'] = d['start']
            extra_sig, extra_in = ',$start:Int!', ', startLine:$start, startSide:RIGHT'
        graphql(f'mutation($r:ID!,$path:String!,$line:Int!,$body:String!{extra_sig}){{ addPullRequestReviewThread(input:'
                f'{{pullRequestReviewId:$r, path:$path, line:$line, side:RIGHT, body:$body{extra_in}}}){{ thread{{ id }} }} }}',
                **args)
        print(f'added {d["id"]}')
    cmd_list(repo, n)
    print('\nNot submitted. The user submits it from the PR page ("Finish your review").')
    return 0


def cmd_update(drafts, repo, n, apply):
    pr = pr_state(repo, n)
    header(pr)
    if not pr['pending']:
        sys.exit('No pending review of yours on this PR; nothing to update.')
    changed = []
    for d in drafts:
        found = matches(pr['pending'], d)
        c = found[0] if len(found) == 1 else None
        if not d['body']:
            print(f'{d["id"]:>5}  {where(d)}  [skip: empty body]')
        elif len(found) > 1:
            print(f'{d["id"]:>5}  {where(d)}  [skip: {len(found)} pending comments on this anchor — edit it in the UI]')
        elif not c:
            print(f'{d["id"]:>5}  {where(d)}  [not in pending review — use post]')
        elif c['body'].strip() == d['body']:
            print(f'{d["id"]:>5}  {where(d)}  [unchanged]')
        else:
            print(f'{d["id"]:>5}  {where(d)}  [update]\n        was: {first_line(c["body"])}\n        now: {first_line(d["body"])}')
            changed.append((c['id'], d))
    if not apply:
        print(f'\nDry run: {len(changed)} comment(s) would be updated. Re-run with --apply.')
        return 0
    for cid, d in changed:
        graphql('mutation($id:ID!,$body:String!){ updatePullRequestReviewComment(input:'
                '{pullRequestReviewCommentId:$id, body:$body}){ pullRequestReviewComment{ id } } }', id=cid, body=d['body'])
        print(f'updated {d["id"]}')
    return 0


def selftest():
    text = ('# PR review\n### C1 — `src/A.java:12`\n**Breaks X.**\n```bash\n# comment inside a fence\n## not a heading\n```\n'
            'Because Y.\n\n### C2 - `config/app.yml:40-42`\n```suggestion\nkey: value\n```\n'
            '### C3 — `src/A.java`\nno line number\n### C4 — `src/B.java:5`\n\n## Existing threads\nnot a draft\n')
    ds, warns = parse_drafts(text)
    assert [(d['id'], d['path'], d['start'], d['line']) for d in ds] == [
        ('C1', 'src/A.java', None, 12), ('C2', 'config/app.yml', 40, 42), ('C4', 'src/B.java', None, 5)], ds
    assert '# comment inside a fence' in ds[0]['body'] and ds[0]['body'].endswith('Because Y.'), ds[0]['body']
    assert ds[1]['body'] == '```suggestion\nkey: value\n```' and ds[2]['body'] == ''
    assert len(warns) == 1 and 'C3' in warns[0], warns
    patch = '@@ -10,2 +10,4 @@ ctx\n x\n+y\n+z\n x\n@@ -40 +42 @@\n-a\n+b\n'
    assert right_lines(patch) == {10, 11, 12, 13, 42}
    valid = {'src/A.java': {10, 11, 12, 13}, 'config/app.yml': {40, 41}, 'src/B.java': {5}}
    assert anchor_status(ds[0], valid) == 'ok'
    assert anchor_status(ds[1], valid).startswith('BAD (line outside')   # 42 is outside the hunk
    assert anchor_status(ds[2], valid) == 'BAD (empty body)'
    assert anchor_status({'path': 'x', 'line': 1, 'start': None, 'body': 'b'}, valid).startswith('BAD (file')
    assert anchor_status({'path': 'src/A.java', 'line': 10, 'start': 12, 'body': 'b'}, valid).startswith('BAD (range')
    assert anchor_status({'path': 'src/A.java', 'line': 12, 'start': 12, 'body': 'b'}, valid).startswith('BAD (range')
    assert anchor_status({'path': 'src/A.java', 'line': 12, 'start': 0, 'body': 'b'}, valid).startswith('BAD (line numbers')
    assert anchor_status({'path': 'big.py', 'line': 0, 'start': None, 'body': 'b'}, {'big.py': None}).startswith('BAD (line numbers')
    assert where({'path': 'src/A.java', 'start': 0, 'line': 5}) == 'src/A.java:0-5'
    pend = {'comments': {'nodes': [{'id': 'PRRC_1', 'path': 'src/A.java', 'line': None, 'originalLine': 12, 'body': 'old'}]}}
    assert [c['id'] for c in matches(pend, ds[0])] == ['PRRC_1'] and matches(pend, ds[1]) == []
    # regression (found live on the sandbox): a range ending on line 30 and a single-line comment on
    # line 30 are different anchors; two comments on one anchor are ambiguous for update
    t30 = {'comments': {'nodes': [
        {'id': 'S', 'path': 't.py', 'line': 30, 'originalLine': 30, 'startLine': None, 'body': 'single'},
        {'id': 'R', 'path': 't.py', 'line': 30, 'originalLine': 30, 'startLine': 27, 'body': 'range'}]}}
    assert [c['id'] for c in matches(t30, {'path': 't.py', 'line': 30, 'start': None})] == ['S']
    assert [c['id'] for c in matches(t30, {'path': 't.py', 'line': 30, 'start': 27})] == ['R']
    t30['comments']['nodes'].append({'id': 'S2', 'path': 't.py', 'line': 30, 'originalLine': 30, 'startLine': None, 'body': 'b'})
    assert len(matches(t30, {'path': 't.py', 'line': 30, 'start': None})) == 2
    assert [d['id'] for d in select(ds, 'C2')] == ['C2']
    assert stale({'pending': {'commit': {'oid': 'a'}}, 'headRefOid': 'b'}) and not stale({'pending': None, 'headRefOid': 'b'})
    assert parse_drafts('### C1 — `a:1`\nx\n### C1 — `b:2`\ny\n')[1] == ['duplicate draft id C1']
    print('selftest OK')


def main():
    if '--selftest' in sys.argv:
        return selftest()
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('command', choices=['list', 'check', 'post', 'update'])
    ap.add_argument('repo', help='OWNER/REPO')
    ap.add_argument('number', type=int)
    ap.add_argument('drafts', nargs='?')
    ap.add_argument('--only', help='comma-separated draft ids, e.g. C1,C3')
    ap.add_argument('--apply', action='store_true', help='actually write (post/update); default is a dry run')
    ap.add_argument('--allow-stale-review', action='store_true')
    a = ap.parse_args()
    if a.command == 'list':
        return cmd_list(a.repo, a.number)
    if not a.drafts:
        ap.error(f'{a.command} needs the drafts file')
    with open(a.drafts) as fh:
        drafts, warnings = parse_drafts(fh.read())
    for w in warnings:
        print(f'warning: {w}', file=sys.stderr)
    drafts = select(drafts, a.only)
    if a.command == 'check':
        return cmd_check(drafts, a.repo, a.number)
    if a.command == 'post':
        return cmd_post(drafts, a.repo, a.number, a.apply, a.allow_stale_review)
    return cmd_update(drafts, a.repo, a.number, a.apply)


if __name__ == '__main__':
    sys.exit(main())
