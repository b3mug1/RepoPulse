# Repository Agent Instructions

- Start with `git status --short` and targeted filename or symbol searches; avoid repository-wide reads when a focused search suffices.
- Exclude `.git/`, dependency folders, virtual environments, caches, build output, generated artifacts, and large binaries from routine searches.
- Use the installed `token-efficient-agent` skill and its references only when relevant; `python .agents/skills/token-efficient-agent/scripts/repo_map.py --max-files 120` prints a bounded repository map.
- Make minimal changes consistent with existing architecture. Verify affected behavior with focused checks, expanding based on risk; do not skip essential correctness or security checks.
- Keep progress and completion reports concise and report actual verification results.
