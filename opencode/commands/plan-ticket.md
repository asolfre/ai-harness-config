---
description: Read a Jira ticket and produce a detailed implementation plan
agent: plan
---

Use the already configured atlassian cli (acli) to read the content AND
comments of the Jira ticket URL provided below. Comments often contain
important context, decisions, scope changes, and acceptance criteria
clarifications -- treat them as part of the requirements.

**Input:** $ARGUMENTS

The first argument is the Jira ticket URL. Any text after the URL is
additional instructions that override or refine the default behavior below.

---

Then produce a detailed implementation plan:

## 1. Understand the ticket

Summarize the background, goal, and acceptance criteria from both the
description and comments. Note any scope adjustments or decisions made in
comments.

## 2. Investigate the codebase

Identify all files, repositories, and components that need changes. Verify
assumptions by reading source code, checking remote repos via `gh api` if
needed, and confirming versions/compatibility.

## 3. Assess dependencies and risks

Check whether changes in one place affect others (shared libraries, reusable
workflows, cross-repo contracts). Document any compatibility concerns and
their mitigations.

## 4. Define scope

Clearly state what is in scope, what is excluded, and why.

## 5. Write the implementation strategy

Describe the concrete steps to execute. Distinguish between:
- **Automated steps** (agent will do)
- **Manual steps** (user will do)

Conventions:
- Branch naming: `feature/<TICKET-KEY>-<short-slug>` (slug lowercase-hyphenated, e.g.
  `feature/PROJ-1234-short-description`)
- Commit but do NOT push -- user handles push, PR creation, merge, and
  notifications

## 6. Store the plan

Save the plan by the project's AGENTS.md naming rule. Without one, save it as
`<TICKET-KEY>-plan-<slug>.md` (slug: 2–5 lowercase, hyphen-separated words saying
what the plan is about), in the project's `plans/` folder when it has one, else
the workspace root.

## General rules

- Be thorough in investigation. Do not guess versions or compatibility --
  verify by reading actual source files or release pages.
- Ask the user clarifying questions when facing ambiguity or tradeoffs.
- Respect AGENTS.md restrictions on archived/superseded/unowned repositories.
