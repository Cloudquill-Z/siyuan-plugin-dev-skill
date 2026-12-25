#!/usr/bin/env python3
"""Fetch live upstream SiYuan / Petal / plugin-sample / bazaar changes or source files on demand.

Designed for when scripts/check-freshness.py reports STALE, or when verifying an API beyond the
bundled snapshot. Pure Python stdlib; resolves baseline.json relative to the skill directory.
Supports gh CLI (high quota), GitHub REST API, raw.githubusercontent.com, and optional mirror
prefixes (--raw-mirror or SIYUAN_RAW_MIRROR) for slow/restricted networks.

Exit codes:
  0 - success
  1 - target not found or invalid usage
  2 - network, timeout, or rate-limit failure (graceful fallback guidance printed)
"""

from __future__ import annotations

import argparse
import base64
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request


SKILL_ROOT = Path(__file__).resolve().parent.parent
BASELINE_PATH = SKILL_ROOT / "baseline.json"
USER_AGENT = "siyuan-plugin-dev-skill/1.0"

REPO_ALIASES = {
    "siyuan": "siyuan-note/siyuan",
    "petal": "siyuan-note/petal",
    "plugin-sample": "siyuan-note/plugin-sample",
    "plugin-sample-vite-svelte": "siyuan-note/plugin-sample-vite-svelte",
    "bazaar": "siyuan-note/bazaar",
}

PLUGIN_RELEVANT_PREFIXES = (
    "app/src/plugin/",
    "app/src/dialog/",
    "app/src/config/setting/",
    "app/src/types/",
    "app/src/menus/",
    "app/src/assets/scss/util/_density.scss",
    "app/src/colorPicker/",
    "app/src/datePicker/",
    "app/src/asset/picker/",
    "kernel/plugin/",
    "kernel/bazaar/",
    "kernel/model/plugin.go",
    "kernel/api/router.go",
    "kernel/api/plugin.go",
    "kernel/server/serve.go",
    "docs/",
)

PLUGIN_KEYWORDS_RE = re.compile(
    r"plugin|petal|kernel\.js|bazaar|marketplace|top\s*bar|status\s*bar|dock|protyle|"
    r"event\s*bus|command\s*palette|breadcrumb|custom\s*block|boot\s*appearance|"
    r"settings\s*window|publish|flashcard|picker|mcp|agent|api|contract|barMainMenu|barWorkspace",
    re.IGNORECASE,
)


def load_baseline() -> dict:
    if BASELINE_PATH.is_file():
        return json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    return {"siyuan": {"repo": "siyuan-note/siyuan", "version": "v3.9.1"}}


def parse_semver(version: str | None) -> tuple[int, int, int, str] | None:
    if not version:
        return None
    m = re.search(r"v?(\d+)\.(\d+)\.(\d+)(?:[-+]([0-9A-Za-z.-]+))?", version.strip())
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4) or "")


def gh_api_json(endpoint: str, timeout: float, no_gh: bool) -> tuple[dict | list | None, str | None]:
    if no_gh or not shutil.which("gh"):
        return None, "gh unavailable"
    try:
        proc = subprocess.run(
            ["gh", "api", endpoint],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return None, f"gh api timed out after {timeout}s"
    except OSError as exc:
        return None, f"gh api error: {exc}"
    if proc.returncode != 0:
        line = (proc.stderr or proc.stdout).strip().splitlines()[:1]
        return None, f"gh api failed: {line[0] if line else proc.returncode}"
    try:
        return json.loads(proc.stdout), None
    except json.JSONDecodeError as exc:
        return None, f"gh api invalid json: {exc}"


def github_api_json(endpoint: str, timeout: float, no_gh: bool) -> tuple[dict | list | None, str | None]:
    data, gh_err = gh_api_json(endpoint, timeout, no_gh)
    if data is not None:
        return data, None

    url = f"https://api.github.com/{endpoint.lstrip('/')}"
    headers = {"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace")), None
    except urllib.error.HTTPError as exc:
        remaining = exc.headers.get("X-RateLimit-Remaining") if exc.headers else None
        if exc.code == 403 and remaining == "0":
            return None, "GitHub API rate limit exceeded (set GITHUB_TOKEN or authenticate `gh auth login`)"
        if exc.code == 404:
            return None, "HTTP 404 Not Found"
        return None, f"HTTP {exc.code}: {exc.reason}"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        detail = f"network error: {exc}"
        if gh_err and not no_gh:
            detail = f"{gh_err}; {detail}"
        return None, detail


def fetch_raw_text(repo: str, ref: str, path: str, timeout: float, no_gh: bool, raw_mirror: str | None) -> tuple[str | None, str | None, str]:
    clean_path = path.lstrip("/")
    # 1. Try gh api contents when available (authenticated, handles corporate proxies well)
    if not no_gh and shutil.which("gh"):
        ep = f"repos/{repo}/contents/{urllib.parse.quote(clean_path, safe='/')}?ref={urllib.parse.quote(ref, safe='')}"
        data, err = gh_api_json(ep, timeout, no_gh=False)
        if isinstance(data, dict) and data.get("encoding") == "base64" and isinstance(data.get("content"), str):
            try:
                return base64.b64decode(data["content"]).decode("utf-8", errors="replace"), None, "gh-api"
            except Exception:
                pass
        if err and "404" in err:
            return None, err, "gh-api"

    # 2. Direct raw.githubusercontent.com (or configured mirror)
    raw_url = f"https://raw.githubusercontent.com/{repo}/{urllib.parse.quote(ref, safe='')}/{urllib.parse.quote(clean_path, safe='/')}"
    urls = []
    if raw_mirror:
        mirror = raw_mirror.rstrip("/")
        urls.append((f"{mirror}/{raw_url}", "raw-mirror"))
    urls.append((raw_url, "raw-github"))

    last_err = "unknown error"
    for url, transport in urls:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", errors="replace"), None, transport
        except urllib.error.HTTPError as exc:
            last_err = f"HTTP {exc.code}: {exc.reason}"
            if exc.code == 404:
                return None, last_err, transport
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = f"network error ({transport}): {exc}"
    return None, last_err, "failed"


def extract_plugin_sections(body: str) -> str:
    """Keep Upgrade notice, Abolishment, Development sections, and plugin-relevant bullets."""
    lines = body.splitlines()
    keep: list[str] = []
    current_h2 = ""
    current_h3 = ""
    keep_all_sections = {"upgrade notice", "abolishment", "development", "breaking changes"}
    for line in lines:
        s = line.strip()
        if s.startswith("## "):
            current_h2 = s[3:].strip().lower()
            current_h3 = ""
            if current_h2 in keep_all_sections:
                keep.append(line)
            continue
        if s.startswith("### "):
            current_h3 = s[4:].strip().lower()
            if current_h3 in keep_all_sections:
                keep.append(line)
            continue
        if current_h2 in keep_all_sections or current_h3 in keep_all_sections:
            if s:
                keep.append(line)
        elif s.startswith(("* ", "- ")) and PLUGIN_KEYWORDS_RE.search(s):
            keep.append(line)
    return "\n".join(keep).strip()


def cmd_releases(args: argparse.Namespace, baseline: dict) -> int:
    repo = REPO_ALIASES.get(args.repo, args.repo)
    since = args.since or baseline["siyuan"]["version"]
    since_v = parse_semver(since)
    until_v = parse_semver(args.until) if args.until and args.until != "latest" else None

    releases: list[dict] = []
    for page in range(1, args.max_pages + 1):
        data, err = github_api_json(f"repos/{repo}/releases?per_page=100&page={page}", args.timeout, args.no_gh)
        if err:
            print(f"error: failed to fetch releases for {repo}: {err}", file=sys.stderr)
            print("fallback: check local assets/siyuan-source or run with GITHUB_TOKEN / `gh auth login`.", file=sys.stderr)
            return 2
        if not isinstance(data, list) or not data:
            break
        reached_since = False
        for rel in data:
            if rel.get("draft"):
                continue
            if rel.get("prerelease") and not args.include_prerelease:
                continue
            tag = rel.get("tag_name") or ""
            sv = parse_semver(tag)
            if since_v and sv and sv[:3] <= since_v[:3]:
                reached_since = True
                continue
            if until_v and sv and sv[:3] > until_v[:3]:
                continue
            releases.append(rel)
        if reached_since:
            break

    if args.json:
        out = [
            {
                "tag": r.get("tag_name"),
                "publishedAt": r.get("published_at"),
                "url": r.get("html_url"),
                "body": extract_plugin_sections(r.get("body") or "") if args.plugin_only else (r.get("body") or ""),
            }
            for r in releases
        ]
        print(json.dumps({"repo": repo, "since": since, "count": len(out), "releases": out}, ensure_ascii=False, indent=2))
        return 0

    if not releases:
        print(f"No newer releases found for {repo} after {since}.")
        return 0

    print(f"# {repo} releases after {since} ({len(releases)} found)\n")
    for rel in releases:
        tag = rel.get("tag_name", "")
        pub = (rel.get("published_at") or "")[:10]
        body = rel.get("body") or ""
        if args.plugin_only:
            body = extract_plugin_sections(body) or "(no plugin/API-specific highlights matched)"
        print(f"## {tag} ({pub})\n{body}\n")
    return 0


def cmd_compare(args: argparse.Namespace, baseline: dict) -> int:
    repo = REPO_ALIASES.get(args.repo, args.repo)
    base = args.base or baseline["siyuan"]["version"]
    head = args.head
    if head == "latest":
        latest_data, err = github_api_json(f"repos/{repo}/releases/latest", args.timeout, args.no_gh)
        if err or not isinstance(latest_data, dict) or not latest_data.get("tag_name"):
            print(f"error: could not resolve latest release for {repo}: {err}", file=sys.stderr)
            return 2
        head = latest_data["tag_name"]

    data, err = github_api_json(
        f"repos/{repo}/compare/{urllib.parse.quote(base, safe='')}...{urllib.parse.quote(head, safe='')}",
        args.timeout,
        args.no_gh,
    )
    if err or not isinstance(data, dict):
        print(f"error: compare {base}...{head} failed: {err}", file=sys.stderr)
        print(f"fallback: inspect https://github.com/{repo}/compare/{base}...{head} or use local git.", file=sys.stderr)
        return 2

    files = data.get("files") or []
    if not args.all_files:
        files = [
            f for f in files
            if any((f.get("filename") or "").startswith(p) for p in PLUGIN_RELEVANT_PREFIXES)
            and not (f.get("filename") or "").endswith((".test.ts", "_test.go"))
        ]
    summary = {
        "repo": repo,
        "base": base,
        "head": head,
        "status": data.get("status"),
        "aheadBy": data.get("ahead_by"),
        "totalFilesReturned": len(data.get("files") or []),
        "matchedFiles": [
            {
                "filename": f.get("filename"),
                "status": f.get("status"),
                "additions": f.get("additions"),
                "deletions": f.get("deletions"),
            }
            for f in files[: args.limit]
        ],
    }
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    print(f"# Compare {repo} {base}...{head} (status={summary['status']}, ahead_by={summary['aheadBy']})")
    if summary["totalFilesReturned"] >= 300:
        print(
            "warn: GitHub compare API caps response at 300 files, so plugin/kernel paths later alphabetically may be truncated.\n"
            "      Use `fetch-upstream.py releases --plugin-only` or `fetch-upstream.py compare --repo petal --base <old> --head <new>` for complete coverage."
        )
    print(f"Matched plugin-relevant files: {len(files)} (showing up to {args.limit})")
    for f in summary["matchedFiles"]:
        print(f"  [{f['status']:8s}] +{f['additions']:<4d} -{f['deletions']:<4d} {f['filename']}")
    return 0


def cmd_file(args: argparse.Namespace, baseline: dict) -> int:
    repo = REPO_ALIASES.get(args.repo, args.repo)
    ref = args.ref
    if not ref:
        if repo == baseline["siyuan"]["repo"]:
            ref = baseline["siyuan"]["version"]
        elif repo == baseline.get("petal", {}).get("repo"):
            ref = baseline["petal"]["version"]
        else:
            ref = "main"

    text, err, transport = fetch_raw_text(repo, ref, args.path, args.timeout, args.no_gh, args.raw_mirror)
    if text is None:
        print(f"error: failed to fetch {repo}@{ref}:{args.path}: {err}", file=sys.stderr)
        print("fallback: try --raw-mirror / SIYUAN_RAW_MIRROR, or search local assets/siyuan-source.", file=sys.stderr)
        return 1 if err and "404" in err else 2

    lines = text.splitlines()
    start = max(1, args.start_line or 1)
    end = min(len(lines), args.end_line or len(lines))
    print(f"# {repo}@{ref}:{args.path} (lines {start}-{end} of {len(lines)}, via {transport})")
    for idx in range(start - 1, end):
        print(f"{idx + 1}: {lines[idx]}")
    return 0


def cmd_search(args: argparse.Namespace, baseline: dict) -> int:
    repo = REPO_ALIASES.get(args.repo, args.repo)
    q = f"{args.query} repo:{repo}"
    if args.path_filter:
        q += f" path:{args.path_filter}"
    ep = f"search/code?q={urllib.parse.quote(q)}&per_page={min(args.limit, 30)}"
    data, err = github_api_json(ep, args.timeout, args.no_gh)
    if err or not isinstance(data, dict):
        print(f"error: GitHub code search failed: {err}", file=sys.stderr)
        print("fallback: GitHub code search requires authentication (`gh auth login` or GITHUB_TOKEN). Use local `python3 scripts/search-siyuan-source.py` instead.", file=sys.stderr)
        return 2

    items = data.get("items") or []
    if args.json:
        print(json.dumps({
            "repo": repo,
            "query": args.query,
            "totalCount": data.get("total_count", 0),
            "items": [{"path": i.get("path"), "url": i.get("html_url")} for i in items],
        }, ensure_ascii=False, indent=2))
        return 0

    print(f"# GitHub code search in {repo} for {args.query!r} (total={data.get('total_count', 0)})")
    for item in items:
        print(f"  - {item.get('path')}  ({item.get('html_url')})")
    if not items:
        return 1
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--timeout", type=float, default=12.0, help="Per-request timeout in seconds (default: 12).")
    parser.add_argument("--no-gh", action="store_true", help="Skip gh CLI and use direct HTTP requests.")
    parser.add_argument("--raw-mirror", default=os.environ.get("SIYUAN_RAW_MIRROR"), help="Optional URL prefix mirror for raw.githubusercontent.com.")
    parser.add_argument("--json", action="store_true", help="Output JSON where supported.")

    sub = parser.add_subparsers(dest="command", required=True)

    p_rel = sub.add_parser("releases", help="Fetch release notes since a tag (default: baseline version).")
    p_rel.add_argument("--repo", default="siyuan", help="Repo alias (siyuan, petal, plugin-sample, bazaar) or owner/repo.")
    p_rel.add_argument("--since", default=None, help="Starting tag (exclusive). Defaults to baseline.json SiYuan version.")
    p_rel.add_argument("--until", default="latest", help="Ending tag (inclusive) or 'latest'.")
    p_rel.add_argument("--plugin-only", action="store_true", help="Filter to Upgrade notice, Abolishment, Development, and plugin/API bullets.")
    p_rel.add_argument("--include-prerelease", action="store_true", help="Include alpha/beta/rc releases.")
    p_rel.add_argument("--max-pages", type=int, default=3, help="Maximum release API pages to scan (default: 3).")

    p_cmp = sub.add_parser("compare", help="List changed plugin-relevant files between two refs.")
    p_cmp.add_argument("--repo", default="siyuan", help="Repo alias or owner/repo.")
    p_cmp.add_argument("--base", default=None, help="Base ref (defaults to baseline.json SiYuan version).")
    p_cmp.add_argument("--head", default="latest", help="Head ref or 'latest' release tag.")
    p_cmp.add_argument("--all-files", action="store_true", help="Do not filter to plugin-relevant paths.")
    p_cmp.add_argument("--limit", type=int, default=80, help="Maximum files to print.")

    p_file = sub.add_parser("file", help="Fetch a single file from an upstream repo at a given ref.")
    p_file.add_argument("path", help="Repo-relative path (e.g. app/src/plugin/API.ts or plugin.json).")
    p_file.add_argument("--repo", default="siyuan", help="Repo alias (siyuan, petal, plugin-sample, bazaar) or owner/repo.")
    p_file.add_argument("--ref", default=None, help="Git ref/tag/branch (defaults to baseline tag for siyuan/petal, or main).")
    p_file.add_argument("--start-line", type=int, default=None, help="1-indexed start line.")
    p_file.add_argument("--end-line", type=int, default=None, help="1-indexed end line.")

    p_search = sub.add_parser("search", help="Search upstream GitHub code (requires gh auth or GITHUB_TOKEN).")
    p_search.add_argument("query", help="Code search query.")
    p_search.add_argument("--repo", default="siyuan", help="Repo alias or owner/repo.")
    p_search.add_argument("--path-filter", default=None, help="Optional path prefix filter (e.g. app/src/plugin).")
    p_search.add_argument("--limit", type=int, default=15, help="Maximum results (up to 30).")

    return parser.parse_args()


def main() -> int:
    args = parse_args()
    baseline = load_baseline()
    if args.command == "releases":
        return cmd_releases(args, baseline)
    if args.command == "compare":
        return cmd_compare(args, baseline)
    if args.command == "file":
        return cmd_file(args, baseline)
    if args.command == "search":
        return cmd_search(args, baseline)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
