#!/usr/bin/env python3
"""Print a bounded, dependency-free repository file map for agent discovery."""
import argparse
from pathlib import Path

EXCLUDED = {'.git', '.venv', 'venv', 'node_modules', 'dist', 'build', 'target', '.next', '__pycache__', '.pytest_cache', '.mypy_cache'}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root', nargs='?', default='.')
    parser.add_argument('--max-files', type=int, default=120)
    parser.add_argument('--suffix', action='append', help='Filter by suffix, e.g. --suffix .py')
    args = parser.parse_args()
    root = Path(args.root).resolve()
    if not root.is_dir():
        parser.error('root must be a directory')
    count = 0
    for path in sorted(root.rglob('*')):
        if any(part in EXCLUDED for part in path.relative_to(root).parts):
            continue
        if not path.is_file():
            continue
        if args.suffix and path.suffix not in args.suffix:
            continue
        print(path.relative_to(root))
        count += 1
        if count >= args.max_files:
            print(f'... file map capped at {args.max_files}; narrow filters for more')
            break

if __name__ == '__main__':
    main()
