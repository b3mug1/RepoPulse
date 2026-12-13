# Context, compaction, and handoffs

## Context hygiene
- Retain facts that change next actions: goal, constraints, architecture, files touched, decisions, commands/results, unresolved risks.
- Drop repeated explanations, obsolete hypotheses, raw tool logs, unrelated file contents.
- Avoid repeating the user's request in each update.
- Keep a concise checkpoint when the task spans phases or context is nearing limits.

## Checkpoint template
```text
Goal:
Constraints:
Relevant files/symbols:
Changes made:
Verification (commands + outcomes):
Known issues:
Next 1–3 actions:
```

## Claude Code
If available, use `/context` to inspect context and `/compact` when accumulated conversation becomes costly. Do not compact reflexively every few messages; compaction itself can lose details and incur overhead. Prefer scoped context and fresh tasks where safe.

## Codex
Use concise `AGENTS.md` and narrowly scoped task instructions. Rely on supported session controls rather than assuming Claude-specific slash commands exist.

## Durable state
If user permits project artifacts, keep a short checkpoint file for multi-day tasks. Never write secrets, tokens, or private data into checkpoints.
