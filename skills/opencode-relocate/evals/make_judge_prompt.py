#!/usr/bin/env python3
"""Build a triggering-judgment prompt: realistic skill list + the 20 queries."""
import json, sys, pathlib, re

skill = pathlib.Path.home()/".config/opencode/skills/opencode-relocate"
queries = json.load(open(skill/"evals/trigger_evals.json"))

def current_description():
    fm = (skill/"SKILL.md").read_text().split("---")[1]
    d = re.search(r'description: >-\n(.*?)\n(?=\w|$)', fm, re.S).group(1)
    return " ".join(l.strip() for l in d.strip().splitlines())

DESC = sys.argv[1] if len(sys.argv) > 1 else current_description()

# Distractors drawn from the user's real installed skills, so negatives have
# genuine competition rather than an empty field.
DISTRACTORS = [
 ("pdf","Use this skill whenever the user wants to do anything with PDF files: reading or extracting text/tables, merging, splitting, rotating, watermarking, filling forms, OCR."),
 ("pptx","Use this skill any time a .pptx file is involved as input or output: creating decks, reading/parsing slides, editing presentations, templates, speaker notes."),
 ("frontend-design","Create distinctive, production-grade frontend interfaces. Use when the user asks to build web components, pages, dashboards, React components, HTML/CSS layouts, or style any web UI."),
 ("dd-logs","Datadog log management - search, pipelines, archives, and cost control."),
 ("dd-monitors","Datadog monitor management - create, update, mute, and alerting best practices."),
 ("customize-opencode","Use ONLY when the user is editing or creating opencode's own configuration: opencode.json, files under .opencode/ or ~/.config/opencode/. Also for creating opencode agents, subagents, skills, plugins, MCP servers, or permission rules. Not for the user's own application code."),
 ("pr-review","Perform a thorough code review of a GitHub pull request. Trigger when the user pastes a GitHub PR URL or asks to review a specific pull request."),
 ("atlassian-cli","Execute Atlassian operations from the terminal using acli: create Jira issues, transition work items, search with JQL, manage sprints."),
 ("skill-creator","Create new skills, modify and improve existing skills, and measure skill performance with evals."),
 ("find-skills","Helps users discover and install agent skills when they ask how to do X or whether a skill exists for X."),
]

skills = DISTRACTORS + [("opencode-relocate", DESC)]
skills.sort()
listing = "\n".join(f"  <skill>\n    <name>{n}</name>\n    <description>{d}</description>\n  </skill>" for n,d in skills)
qlist = "\n".join(f"{i}. {q['query']}" for i,q in enumerate(queries))

print(f"""You are simulating how a coding agent decides whether to consult a specialized skill.

These skills are installed and available:

<available_skills>
{listing}
</available_skills>

Below are {len(queries)} user messages. For EACH one, decide whether you would load and consult the `opencode-relocate` skill before answering.

Judge exactly as you would in a real session: consult a skill only when it genuinely helps with that specific request. Do not stretch to fit. Many of these should NOT use it. Judge each message independently on its own merits.

USER MESSAGES:
{qlist}

Reply with ONLY a JSON array of {len(queries)} booleans, index-aligned to the numbering above, where true means you would consult opencode-relocate. No prose, no markdown fence. Example: [true, false, ...]""")
