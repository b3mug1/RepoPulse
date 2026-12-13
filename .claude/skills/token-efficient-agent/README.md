# Token-Efficient Agent Skill

Universal, progressive-disclosure skill for OpenAI Codex and Claude Code.

## Install in a repository
Copy `token-efficient-agent/` to either or both:

- Codex: `.agents/skills/token-efficient-agent/`
- Claude Code: `.claude/skills/token-efficient-agent/`

For example, from the project root after extracting the archive:

```bash
mkdir -p .agents/skills .claude/skills
cp -R token-efficient-agent .agents/skills/
cp -R token-efficient-agent .claude/skills/
```

Invoke the skill by name in a task prompt, or let the agent select it based on its description if skill discovery is supported.

## Design
The main SKILL.md is intentionally short; eight detailed reference files are loaded only as needed. One optional stdlib Python script prints a bounded repository file map. This reduces the overhead of loading a monolithic instruction file.

## Notes
- Token savings are workload-dependent and not guaranteed.
- The skill cannot override higher-priority instructions or provider context limits.
- Keep project-specific instructions in AGENTS.md / CLAUDE.md.
