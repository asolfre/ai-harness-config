---
description: Check PR status for a Jira ticket. Argument optional — finds ticket key from conversation if omitted (e.g. /pr-status PROJ-6666)
agent: build
---

Check the PR status of a Jira ticket.

Follow these steps:

0. **Resolve ticket key:**
   - If `$1` is provided and non-empty, use it as the ticket key.
   - If `$1` is empty or missing, scan the conversation history for Jira ticket keys matching the pattern `[A-Z]+-\d+`. Use the most recently mentioned ticket key.
   - If no ticket key is found anywhere, ask the user to provide one and stop.

1. **Fetch the Jira ticket:**
   Run `acli jira workitem view <TICKET_KEY> --json` to get the ticket details.

2. **Extract PR URLs:**
   Parse the JSON description field to find all GitHub PR URLs matching the pattern `https://github.com/.../pull/...`. These are typically in `inlineCard` nodes with a `url` attribute.

3. **Check each PR on GitHub (in parallel):**
   For each PR URL, run two commands in parallel:
   - Standard fields:
     ```
     gh pr view <url> --json title,state,reviewDecision,mergeable,mergeStateStatus,statusCheckRollup
     ```
   - Review threads, review bodies, and PR comments (not all available via `gh pr view`, use GraphQL):
     ```
     gh api graphql -f query='
       { repository(owner:"<owner>", name:"<repo>") {
           pullRequest(number:<num>) {
             reviewThreads(first:100) { totalCount nodes { isResolved } }
             reviews(first:100) { nodes { author { login } state body } }
             comments(first:100) { nodes { author { login } body } }
           }
       } }'
     ```
   Run all PR checks in parallel to maximize speed. For merged PRs, unresolved threads can be shown as `--`.

4. **Present a summary table** with these columns:

   | # | Repository | PR | State | Review | Threads | Unresolved | CI | Merge Status |
   |---|---|---|---|---|---|---|---|---|

   - **Repository**: the repo name extracted from the URL
   - **PR**: the PR number as a clickable link (e.g. `[#123](url)`)
   - **State**: OPEN, MERGED, or CLOSED
   - **Review**: APPROVED, REVIEW_REQUIRED, CHANGES_REQUESTED, or *no review*
   - **Threads**: total count of inline code review threads (from GraphQL `reviewThreads.totalCount`)
   - **Unresolved**: count of unresolved review threads (where `isResolved` is false). Show `--` for merged PRs.
   - **CI**: summarize as "All green", "X/Y pass", or list failing check names
   - **Merge Status**: BLOCKED, CLEAN, UNSTABLE, or `--` if already merged

5. **Surface action items from reviews and comments (open PRs only):**
   For each **open** PR, scan the `reviews` and `comments` bodies fetched via GraphQL:
   - **Reviews**: look at `reviews.nodes[]` — skip entries with empty `body`. For non-empty bodies, surface the author, review state (CHANGES_REQUESTED, COMMENTED, etc.), and a brief quote or summary of the feedback.
   - **Comments**: look at `comments.nodes[]` — surface any questions, requests, or blockers from top-level PR conversation comments.
   - Present action items grouped by PR, e.g.:
     > **my-service [#6](<url>):**
     > - @reviewer (CHANGES_REQUESTED): "Please update the error handling..."
     > - @commenter (comment): "Should we also update the integration tests?"
   - Skip merged/closed PRs (no action needed).
   - If no action items are found across any open PRs, note: "No action items found in reviews or comments."

6. **Add a summary** below the table:
   - Count of merged / open / closed PRs
   - Highlight any PRs with failing CI checks, blocked merges, or missing reviews
   - Highlight any PRs blocked by unresolved review threads
   - Note any PRs that are ready to merge (approved + all green + not blocked)
   - Note how many open PRs have action items from reviews or comments
