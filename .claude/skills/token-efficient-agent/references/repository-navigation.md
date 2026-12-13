# Repository navigation: evidence before bulk reading

## Funnel
1. Establish working directory and project type with a small directory listing.
2. Find relevant paths with `rg --files` and narrow globs; exclude `.git`, `node_modules`, `.venv`, `venv`, `dist`, `build`, `target`, `.next`, generated sources.
3. Search symbols or error strings using `rg -n` scoped to relevant directories and file types.
4. Inspect only matching file sections using `sed -n 'START,ENDp'`, or use a language-aware navigation tool when available.
5. Expand to callers, tests, configs only as needed to validate a hypothesis.

## Avoid
- `cat` of many files, entire `git diff` when huge, `find` without exclusions, dumping all environment variables.
- Reading dependency manifests, lockfiles, fixtures, snapshots, or large logs without a task-specific reason.
- Searching the whole repository repeatedly with near-identical patterns.

## Examples
```bash
rg --files -g '*.py' -g '!**/.venv/**' -g '!**/generated/**' | head -80
rg -n 'create_lesson|lesson_id' app tests -g '*.py' | head -80
sed -n '100,180p' app/api/lessons.py
```
`head` is suitable for discovery, not definitive verification. If matches exceed the cap, refine the query instead of assuming missing matches do not exist.

## Search memo
Track which files were examined, why, and the key symbols discovered. Reuse findings until files change. Maintain only a compact mental or written index, not copies of whole files.
