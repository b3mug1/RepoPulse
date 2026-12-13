#!/usr/bin/env python3
"""Print a bounded, dependency-free repository file map for agent discovery."""
import argparse
import subprocess
from collections import Counter
from pathlib import Path

EXCLUDED = {
    '.git', '.venv', 'venv', 'node_modules', 'dist', 'build', 'target', '.next',
    '__pycache__', '.pytest_cache', '.mypy_cache', '.ruff_cache',
}


def git_files(root):
    """Tracked and untracked-but-not-ignored files, or None outside a git repository."""
    command = ['git', '-c', 'core.fsmonitor=false', '-C', str(root),
               'ls-files', '-z', '--cached', '--others', '--exclude-standard']
    try:
        result = subprocess.run(command, capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    names = result.stdout.decode('utf-8', errors='surrogateescape').split('\0')
    return [root / name for name in set(names) if name]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root', nargs='?', default='.')
    parser.add_argument('--max-files', type=int, default=120)
    parser.add_argument('--suffix', action='append', help='Filter by suffix, e.g. --suffix .py')
    args = parser.parse_args()
    root = Path(args.root).resolve()
    if not root.is_dir():
        parser.error('root must be a directory')
    candidates = git_files(root)
    if candidates is None:
        candidates = root.rglob('*')
    files = [
        relative for path, relative in sorted((p, p.relative_to(root)) for p in candidates)
        if not EXCLUDED.intersection(relative.parts)
        and path.is_file()
        and (not args.suffix or path.suffix in args.suffix)
    ]
    for relative in files[:args.max_files]:
        print(relative)
    omitted = files[args.max_files:]
    if omitted:
        folders = Counter(f'{p.parts[0]}/' if len(p.parts) > 1 else '(root)' for p in omitted)
        summary = ', '.join(f'{name} {count}' for name, count in folders.most_common())
        print(f'... {len(omitted)} more not shown: {summary}; pass a subfolder or --suffix')


if __name__ == '__main__':
    main()
