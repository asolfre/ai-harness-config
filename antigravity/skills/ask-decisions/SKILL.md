---
name: ask-decisions
description: Ask me the open decisions and open items from the session, each with context, options, pros and cons, and implications. Use when the user invokes /ask-decisions or asks to collect and walk through open decisions, trade-offs, or questions before proceeding.
---

Collect every decision and open item from this session and put them to me as questions I can
answer quickly and well.

**Input:** Optional — use any arguments or text passed with `/ask-decisions`. It can narrow the
scope (a plan file, a ticket, "only the auth items") or say what to do after I answer ("then go",
"then store as plan"). Without it, cover the whole session and stop after recording the answers.

## 1. Collect

From the conversation, the plan or ticket in play, and the work done so far, list:
- **Decisions only I can make:** scope, trade-offs, which behaviour to match, contract or naming
  choices, anything you would otherwise have to guess.
- **Permissions you need:** outward, destructive, shared-state or credentialed actions.
- **Open items:** unverified assumptions, things blocked or waiting on someone, follow-ups, and items
  outside the files in play (other tickets, other sessions' work, other people's actions).

## 2. Resolve what you can before asking

- Do not ask about a fact you can check yourself. Settle it with a read-only check (read the code,
  run a query or command) and give the result as context instead.
- Do not re-ask what I already decided in this session, unless new evidence changes it; then say
  what changed.
- Before citing a precedent ("same as we did for X"), read how X was actually done.
- An open item that needs no answer from me (waiting on someone, FYI) is not a question: list it in
  the recap.
- Make no changes while you ask.

## 3. Write each question

Order: what blocks work first, then by impact. Give each a stable ID (D1, D2…, or the plan's own gate
numbers) so I can answer in shorthand, like "D1 B, D3 as a spike".

The question text must stand on its own, because I may see only the question dialog:
- The decision, in one sentence.
- **Context:** what is true now, with concrete numbers and examples, and where each fact came from
  (`file:line`, command, ticket, URL). Mark anything inferred or unverified. Say why it needs
  deciding now and what it blocks. Name, in one line, any alternative you considered and dropped,
  and why.

Options (2 to 4), the one you recommend first with "(Recommended)" in its label. Each option's
description says:
- what happens if I pick it,
- its pros and cons,
- its implications: what else changes (files, other services, other people, cost, effort), what
  becomes harder later, and how easy it is to reverse.

Use plain words and short sentences. Explain every term I might not know: if I have to ask "what does
that mean?", the question failed. Use a preview to compare code or config side by side when the tool
supports it, and multi-select only when the options combine.

## 4. Ask

- Use the interactive question tool (`AskUserQuestion` in Claude Code, `question` in OpenCode,
  `ask_question` in Antigravity), not prose.
- At most 4 questions per call and 4 options per question, with headers of 12 characters or fewer.
  With more, ask in batches, blockers first. After each batch, write one line ("Recorded: …") and
  adjust the rest: drop the questions my answers made moot and add any they raised.
- Defaults you would apply without asking (low-stakes items) go together into one final question,
  "Apply these defaults?", with the list in the question text.
- If the form is cancelled or interrupted, ask once more. If it fails again, ask in plain text with
  the same content, numbered questions and lettered options, and tell me to answer like "1a, 2b".

## 5. After the answers

- Recap in a table: ID, decision, answer. Then list the open items that need no answer from me.
- Read free-text answers closely: they often redirect the work. If one raises a new question or
  conflicts with an earlier answer, ask it.
- If a plan file is in play and writes are allowed (not plan mode, no hold), record the answers in its
  decisions section (`- [x] D1 <decision>: <answer>, <date>`). Re-read the file first if it changed
  since you last read it.
- An answer approves only what it names. It does not authorize other outward actions.
- Then do what the input says to do after the answers. Without such an instruction, state the next
  step in one line and stop.
