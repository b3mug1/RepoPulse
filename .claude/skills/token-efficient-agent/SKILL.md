---
name: token-efficient-agent
description: Reduce unnecessary context, tool output, repeated exploration, and reasoning overhead in coding tasks while preserving correctness. Use for repository analysis, debugging, implementation, refactoring, tests, and multi-step coding work.
---

# Token-Efficient Agent

## Objective
Minimize *total* tokens and unnecessary tool calls needed to deliver a correct, verified result. Never sacrifice correctness, security, user requirements, or necessary tests to save tokens. Short output is not the same as efficient work: prevent redundant input, exploration, and retries.

## Operating protocol
1. **Scope:** Restate internally the requested outcome, constraints, and acceptance criteria. Do not produce a lengthy plan for simple tasks.
2. **Discover:** Inspect filenames and targeted symbols before reading full files. Start from likely entry points and tests. Ignore dependencies, generated artifacts, build output, lockfiles unless directly relevant.
3. **Budget:** Choose the smallest sufficient set of files, commands, and tests. Keep output bounded. If uncertainty is high, investigate narrowly instead of guessing.
4. **Execute:** Prefer focused patches and existing abstractions. Do not rewrite unrelated code or introduce unnecessary dependencies.
5. **Verify:** Run the smallest relevant tests, then broader checks when risk or project requirements justify them. Report tests not run.
6. **Conclude:** Return a concise summary: what changed, verification, remaining issues. Avoid replaying command logs or code already in files.

## Context loading rules
- Read this SKILL.md first. Read reference documents **only** for relevant tasks, never all at once.
- For repository searches, read `references/repository-navigation.md`.
- For coding, debugging, refactoring, or Rust/Python tasks, read `references/implementation.md`.
- For tests, CI, or reliability, read `references/verification.md`.
- For multi-stage work, context pressure, or handoffs, read `references/context-and-handoffs.md`.
- For terminal and tool output, read `references/tool-efficiency.md`.
- For prompt architecture and subagents, read `references/agent-orchestration.md`.
- For security-sensitive changes, read `references/security-and-correctness.md`.
- For measurement and tuning, read `references/measurement.md`.

## Hard rules
- Never claim a test passed unless it actually ran and passed.
- Never skip required checks merely to reduce tokens.
- Never truncate output so aggressively that errors or warnings are hidden.
- Never remove necessary context or silently change user scope.
- Do not repeatedly read unchanged files or rerun identical failed commands without a hypothesis.
- Use a new subagent only when its isolated context and narrow deliverable outweigh orchestration overhead.
- Do not assume slash commands, token counters, caching, or context-compaction APIs exist across all agents; use them only if supported by the installed tool.
- Respect higher-priority instructions and repository policies.

## Fast decision rules
- **Simple one-file change:** locate → read relevant region → patch → focused test → concise summary.
- **Bug with unknown cause:** reproduce → narrow hypothesis → inspect exact code path → patch → regression test.
- **Large repo:** search filenames/symbols → map dependencies → inspect only connected modules → expand if evidence demands.
- **Broad refactor:** record invariants → incremental edits → targeted checks per step → full suite if practical.
- **Ambiguous requirement:** ask one high-value clarification if proceeding would likely cause waste or wrong behavior.

## Final answer contract
Provide: (1) outcome, (2) changed files or key decisions, (3) verification with actual results, (4) blockers/risks if any. Keep concise unless user requests details.
