#!/usr/bin/env bash
# make_sandbox.sh — build a throwaway OpenCode HOME for testing.
#
# The CLI derives every path from $HOME (opencode-relocate:16), so a fake HOME
# isolates it completely from the real database.
#
# Usage: bash make_sandbox.sh <scenario> <sandbox-dir>
# Scenarios: orphaned-root-commit | already-moved | wrong-project-nongit
# Prints the sandbox HOME on stdout.

set -euo pipefail

SCENARIO="${1:?scenario required}"
SB="${2:?sandbox dir required}"

rm -rf "$SB"; mkdir -p "$SB"
# Canonicalize so stored paths match what realpath returns; otherwise macOS's
# /var -> /private/var symlink makes the harness, not the skill, the thing under test.
SB="$(cd "$SB" && pwd -P)"
export HOME="$SB"
DATA="$SB/.local/share/opencode"
DB="$DATA/opencode.db"
mkdir -p "$DATA/storage/project" "$DATA/storage/session" "$SB/Projects"

git_quiet() { git -C "$1" -c user.email=t@t -c user.name=t -c init.defaultBranch=main "${@:2}"; }

mk_repo() { # <path> <commit-msg>
  mkdir -p "$1"; git -C "$1" init -q -b main
  echo "seed" > "$1/README.md"
  git_quiet "$1" add -A; git_quiet "$1" commit -qm "$2"
}

root_id() { git -C "$1" rev-list --max-parents=0 HEAD | sort | head -1; }

sqlite3 "$DB" <<'SQL'
CREATE TABLE project (id text PRIMARY KEY, worktree text NOT NULL, vcs text, name text,
  icon_url text, icon_color text, time_created integer NOT NULL, time_updated integer NOT NULL,
  time_initialized integer, sandboxes text NOT NULL, commands text, icon_url_override text);
CREATE TABLE session (id text PRIMARY KEY, project_id text NOT NULL, parent_id text,
  slug text NOT NULL, directory text NOT NULL, title text NOT NULL, version text NOT NULL,
  share_url text, summary_additions integer, summary_deletions integer, summary_files integer,
  summary_diffs text, revert text, permission text, time_created integer NOT NULL,
  time_updated integer NOT NULL, time_compacting integer, time_archived integer,
  workspace_id text, path text, agent text, model text, cost real DEFAULT 0 NOT NULL,
  tokens_input integer DEFAULT 0 NOT NULL, tokens_output integer DEFAULT 0 NOT NULL,
  tokens_reasoning integer DEFAULT 0 NOT NULL, tokens_cache_read integer DEFAULT 0 NOT NULL,
  tokens_cache_write integer DEFAULT 0 NOT NULL, metadata text);
CREATE INDEX session_project_idx ON session (project_id);
CREATE INDEX session_parent_idx ON session (parent_id);
CREATE TABLE workspace (id text PRIMARY KEY, project_id text NOT NULL, directory text,
  time_created integer NOT NULL, time_updated integer NOT NULL);
CREATE TABLE permission (id text PRIMARY KEY, project_id text NOT NULL, pattern text,
  time_created integer NOT NULL);
SQL

add_project() { # <id> <worktree>
  sqlite3 "$DB" "INSERT INTO project (id,worktree,vcs,name,time_created,time_updated,sandboxes)
    VALUES ('$1','$2','git','$(basename "$2")',1700000000000,1700000000000,'[]');"
  printf '{"id":"%s","worktree":"%s","vcs":"git"}\n' "$1" "$2" > "$DATA/storage/project/$1.json"
}

add_session() { # <id> <project_id> <directory> <title> [parent_id]
  sqlite3 "$DB" "INSERT INTO session (id,project_id,parent_id,slug,directory,title,version,time_created,time_updated)
    VALUES ('$1','$2',$( [[ -n "${5:-}" ]] && echo "'$5'" || echo NULL ),'$1','$3','$4','0.1.0',1700000000000,1700000000000);"
  mkdir -p "$DATA/storage/session/$2"
  printf '{"id":"%s","title":"%s"}\n' "$1" "$4" > "$DATA/storage/session/$2/$1.json"
}

case "$SCENARIO" in

  # Root commit rewritten. Old project row keeps the sessions; a fresh row for
  # the new root-commit ID already exists (user reopened OpenCode). -> relink
  orphaned-root-commit)
    APP="$SB/Projects/checkout-service"
    mk_repo "$APP" "original initial commit"
    OLD="$(root_id "$APP")"
    add_project "$OLD" "$APP"
    add_session "ses_pay01aaaaaaaaaaaaaaaa" "$OLD" "$APP" "Add Stripe webhook handler"
    add_session "ses_pay02bbbbbbbbbbbbbbbb" "$OLD" "$APP" "Fix refund rounding bug"
    add_session "ses_pay03cccccccccccccccc" "$OLD" "$APP" "subagent: run test suite" "ses_pay02bbbbbbbbbbbbbbbb"
    add_session "ses_pay04dddddddddddddddd" "$OLD" "$APP" "Rate limit the payments API"
    echo "$OLD" > "$APP/.git/opencode"
    # Squash history -> new root commit
    git -C "$APP" checkout -q --orphan squashed
    git_quiet "$APP" add -A; git_quiet "$APP" commit -qm "squashed history"
    git -C "$APP" branch -q -D main 2>/dev/null || true
    git -C "$APP" branch -q -m main
    NEW="$(root_id "$APP")"
    add_project "$NEW" "$APP"   # fresh empty row, as OpenCode would create
    ;;

  # Directory renamed by hand. Project row still points at the old path.
  # -> mv back, then relocate
  already-moved)
    OLDP="$SB/Projects/analytics-dashboard"
    NEWP="$SB/Projects/insights-dashboard"
    mk_repo "$OLDP" "initial commit"
    ID="$(root_id "$OLDP")"
    add_project "$ID" "$OLDP"
    for i in 1 2 3 4 5; do
      add_session "ses_dash0${i}aaaaaaaaaaaaaa" "$ID" "$OLDP" "Dashboard work item ${i}"
    done
    mv "$OLDP" "$NEWP"          # user renamed it outside OpenCode
    ;;

  # Sessions started in a non-git scratch dir (global project). Target repo
  # exists on disk but was never opened in OpenCode. -> split-project
  wrong-project-nongit)
    SRC="$SB/Projects/scratch"
    TGT="$SB/Projects/notes-api"
    mkdir -p "$SRC"             # deliberately NOT a git repo
    mk_repo "$TGT" "initial commit"
    sqlite3 "$DB" "INSERT INTO project (id,worktree,vcs,name,time_created,time_updated,sandboxes)
      VALUES ('global','$SB','none','global',1700000000000,1700000000000,'[]');"
    add_session "ses_note01aaaaaaaaaaaaaaa" "global" "$SRC" "Draft notes API schema"
    add_session "ses_note02bbbbbbbbbbbbbbb" "global" "$SRC" "Implement notes CRUD endpoints"
    add_session "ses_note03ccccccccccccccc" "global" "$SRC" "subagent: write endpoint tests" "ses_note02bbbbbbbbbbbbbbb"
    add_session "ses_othr04ddddddddddddddd" "global" "$SB/Projects/unrelated" "Unrelated global session"
    # target repo intentionally absent from the project table
    ;;

  *) echo "unknown scenario: $SCENARIO" >&2; exit 1;;
esac

echo "$SB"
