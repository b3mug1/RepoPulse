# Subagents and instruction design

## When delegation helps
Use subagents for isolated investigation, independent code review, or parallel modules with clear contracts. Each subagent gets a narrow question, allowed paths, output format, and stop condition.

## When it hurts
Do not spawn subagents for trivial edits, overlapping repository scans, or tasks requiring constant shared context. Delegation can increase total token usage despite shortening the main agent's context.

## Delegation contract
```text
Task: [specific deliverable]
Scope: [files or modules]
Constraints: [invariants and exclusions]
Return: [findings with paths/line numbers, concise recommendation]
Do not: [rewrite unrelated code, dump entire files]
```

## Instructions
Keep global AGENTS.md / CLAUDE.md short: architecture map, build/test commands, hard constraints, and links to deeper docs. Avoid repeating entire skill content in every prompt.

## Planning
For simple tasks, no verbose plan. For complex work, maintain a short list of milestones with explicit acceptance criteria and update only when status changes.
