# Terminal and tool efficiency

## Principle
A command should answer one question. Choose outputs that allow a decision without flooding context.

## Preferred patterns
- `rg -n PATTERN specific/dir -g '*.py'` over `grep -R` from root.
- `git status --short` before reviewing changed files.
- `git diff --stat` before `git diff -- path/to/file`.
- `sed -n 'N,Mp' file` for bounded reading.
- `pytest tests/target.py -q` before broad suite when appropriate.

## Output discipline
- Bound *exploration* output; do not truncate verification to hide failures.
- For large command output, redirect to file and retrieve relevant chunks plus exit code.
- Avoid noisy commands, progress bars, color escapes, and full dependency install logs unless troubleshooting.
- Prefer one well-scoped command to many trial-and-error commands.

## Tool calls
Batch independent cheap checks only when outputs stay readable. Avoid expensive parallel searches that duplicate each other's work. Do not use external tools when local code and known context suffice.
