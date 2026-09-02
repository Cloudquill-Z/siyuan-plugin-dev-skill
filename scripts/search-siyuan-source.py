#!/usr/bin/env python3
"""Search the bundled SiYuan source snapshot for plugin-development references."""

from __future__ import annotations

import argparse
import fnmatch
from pathlib import Path
import sys


DEFAULT_EXCLUDES = {
    ".DS_Store",
}

ALIASES = {
    "siyuan.rpc.bind": 'rpc.Set("bind"',
    "siyuan.rpc.unbind": 'rpc.Set("unbind"',
    "siyuan.rpc.broadcast": 'rpc.Set("broadcast"',
    "siyuan.agent.registerCapability": 'agentAPI.Set("registerCapability"',
    "siyuan.agent.unregisterCapability": 'agentAPI.Set("unregisterCapability"',
    "siyuan.storage.get": 'storage.Set("get"',
    "siyuan.storage.put": 'storage.Set("put"',
    "siyuan.server.private": 'server.Set("private"',
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="+", help="Text to search for. Multiple words are joined with spaces.")
    parser.add_argument("--root", default=None, help="Source root. Defaults to ../assets/siyuan-source from this script.")
    parser.add_argument("--glob", default="*", help='File glob such as "*.ts" or "*.go".')
    parser.add_argument("--context", type=int, default=2, help="Context lines before and after each match.")
    parser.add_argument("--limit", type=int, default=40, help="Maximum matches to print.")
    parser.add_argument("--ignore-case", action="store_true", help="Case-insensitive search.")
    return parser.parse_args()


def iter_files(root: Path, pattern: str):
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if path.name in DEFAULT_EXCLUDES:
            continue
        rel = path.relative_to(root)
        if fnmatch.fnmatch(str(rel), pattern) or fnmatch.fnmatch(path.name, pattern):
            yield path


def read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None
    except OSError as exc:
        print(f"warn: cannot read {path}: {exc}", file=sys.stderr)
        return None


def main() -> int:
    args = parse_args()
    script_dir = Path(__file__).resolve().parent
    root = Path(args.root).resolve() if args.root else (script_dir.parent / "assets" / "siyuan-source").resolve()
    if not root.exists():
        print(f"source root not found: {root}", file=sys.stderr)
        return 2

    query = " ".join(args.query)
    source_query = ALIASES.get(query, query)
    needle = query.lower() if args.ignore_case else query
    if source_query != query:
        print(f"alias: {query!r} -> {source_query!r}")
        needle = source_query.lower() if args.ignore_case else source_query
    printed = 0

    for path in iter_files(root, args.glob):
        text = read_text(path)
        if text is None:
            continue
        lines = text.splitlines()
        haystack_lines = [line.lower() for line in lines] if args.ignore_case else lines
        for index, line in enumerate(haystack_lines):
            if needle not in line:
                continue
            rel = path.relative_to(root)
            start = max(0, index - args.context)
            end = min(len(lines), index + args.context + 1)
            print(f"\n{rel}:{index + 1}")
            for line_no in range(start, end):
                marker = ">" if line_no == index else " "
                print(f"{marker} {line_no + 1}: {lines[line_no]}")
            printed += 1
            if printed >= args.limit:
                return 0

    if printed == 0:
        print(f"no matches for {query!r} under {root}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
