#!/usr/bin/env python3
"""Unattended auto-update pipeline for the siyuan-plugin-dev skill.

Pure Python 3 stdlib; resolves all paths relative to the skill root so any cwd works.
Workflow:
  1. Acquire exclusive file lock (.git/siyuan-auto-update.lock) to block concurrent runs.
  2. Verify git working tree is clean (refuses to overwrite uncommitted edits).
  3. Lightweight check across all tracked upstream sources in baseline.json
     (SiYuan release, Petal/npm siyuan, plugin-sample, plugin-sample-vite-svelte,
      bazaar README.md rules, @frostime/siyuan-plugin-kits) with timeouts & multi-tier fallbacks.
  4. If nothing changed: print one concise line and exit 0 (0 files touched, 0 commits, 0 LLM).
  5. If upstream changed:
     - Stage fresh curated snapshot in a temp dir via shallow sparse git (0 REST API quota).
     - Compute deterministic API surface diff + fetch filtered plugin release highlights.
     - Regenerate references/api-inventory.generated.md, references/upstream-delta.generated.md,
       baseline.json, and marker-bounded baseline blocks in SKILL.md / README.md / source-map.md.
     - Run full self-checks (anchors, markdown/script links, py_compile, search smoke test)
       BEFORE swapping; restore backup automatically on any error.
     - Clean __pycache__, create a clean local git commit, and optionally --push to remotes
       (reporting each remote independently).

Exit codes:
  0  - NO_UPDATE (nothing changed; or --mark-reviewed succeeded with no review pending)
  10 - UPDATED (or UPDATE_AVAILABLE in --check-only mode): deterministic update complete, no LLM review needed
  11 - UPDATED_NEEDS_LLM_REVIEW: deterministic update complete AND references/upstream-delta.generated.md
       contains semantic/API/rule changes recommended for an LLM prose-polish pass
  2  - FAILED / DEGRADED / LOCKED / DIRTY / PUSH_ERROR (repo left intact on update failure)
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import fnmatch
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

try:
    import fcntl
except ImportError:  # pragma: no cover - non-POSIX fallback
    fcntl = None  # type: ignore[assignment]


SKILL_ROOT = Path(__file__).resolve().parent.parent
BASELINE_PATH = SKILL_ROOT / "baseline.json"
USER_AGENT = "siyuan-plugin-dev-skill/2.0"

PLUGIN_KEYWORDS_RE = re.compile(
    r"plugin|petal|kernel\.js|bazaar|marketplace|top\s*bar|status\s*bar|dock|protyle|"
    r"event\s*bus|command\s*palette|breadcrumb|custom\s*block|boot\s*appearance|"
    r"settings\s*window|publish|flashcard|picker|mcp|agent|api|contract|barMainMenu|barWorkspace",
    re.IGNORECASE,
)


def _load_generate_docs():
    mod_path = SKILL_ROOT / "scripts/generate-docs.py"
    spec = importlib.util.spec_from_file_location("siyuan_skill_generate_docs", mod_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {mod_path}")
    mod = importlib.util.module_from_spec(spec)
    # Prevent writing __pycache__ into the skill repo on import
    old_dont_write = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = old_dont_write
    return mod


def parse_semver(version: str | None) -> tuple[int, int, int, str] | None:
    if not version:
        return None
    m = re.search(r"v?(\d+)\.(\d+)\.(\d+)(?:[-+]([0-9A-Za-z.-]+))?", version.strip())
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4) or "")


def compare_semver(a: str | None, b: str | None) -> int | None:
    pa, pb = parse_semver(a), parse_semver(b)
    if pa is None or pb is None:
        return None
    if pa[:3] != pb[:3]:
        return -1 if pa[:3] < pb[:3] else 1
    if pa[3] == pb[3]:
        return 0
    if pa[3] == "":
        return 1
    if pb[3] == "":
        return -1
    return -1 if pa[3] < pb[3] else 1


def git_url_for(repo: str, git_mirror: str | None) -> str:
    base = f"https://github.com/{repo}.git"
    if git_mirror:
        m = git_mirror.rstrip("/")
        if m.endswith("github.com"):
            return f"{m}/{repo}.git"
        return f"{m}/{base}"
    return base


def run_git(args: list[str], cwd: Path | None, timeout: float) -> tuple[bool, str]:
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return False, f"git timed out after {timeout}s"
    except OSError as exc:
        return False, f"git exec error: {exc}"
    if proc.returncode != 0:
        return False, (proc.stderr or proc.stdout).strip()
    return True, proc.stdout.strip()


def gh_api_json(endpoint: str, timeout: float, no_gh: bool) -> tuple[dict | list | None, str | None]:
    if no_gh or not shutil.which("gh"):
        return None, "gh unavailable"
    try:
        proc = subprocess.run(["gh", "api", endpoint], capture_output=True, text=True, timeout=timeout)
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


def http_bytes(url: str, timeout: float, headers: dict[str, str] | None = None) -> tuple[bytes | None, str | None]:
    req_headers = {"User-Agent": USER_AGENT}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read(), None
    except urllib.error.HTTPError as exc:
        remaining = exc.headers.get("X-RateLimit-Remaining") if exc.headers else None
        if exc.code == 403 and remaining == "0":
            return None, "GitHub API rate limit exceeded (HTTP 403)"
        return None, f"HTTP {exc.code}: {exc.reason}"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return None, f"network error: {exc}"


def http_json(url: str, timeout: float, headers: dict[str, str] | None = None) -> tuple[dict | list | None, str | None]:
    raw, err = http_bytes(url, timeout, headers=headers)
    if raw is None:
        return None, err
    try:
        return json.loads(raw.decode("utf-8", errors="replace")), None
    except json.JSONDecodeError as exc:
        return None, f"invalid JSON: {exc}"


def github_api_json(endpoint: str, timeout: float, no_gh: bool) -> tuple[dict | list | None, str | None]:
    data, gh_err = gh_api_json(endpoint, timeout, no_gh)
    if data is not None:
        return data, None
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data, err = http_json(f"https://api.github.com/{endpoint.lstrip('/')}", timeout, headers=headers)
    if data is not None:
        return data, None
    if gh_err and not no_gh:
        return None, f"{gh_err}; {err}"
    return None, err


def github_latest_release_via_redirect(repo: str, timeout: float) -> tuple[str | None, str | None]:
    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    opener = urllib.request.build_opener(_NoRedirect)
    req = urllib.request.Request(f"https://github.com/{repo}/releases/latest", headers={"User-Agent": USER_AGENT}, method="HEAD")
    try:
        opener.open(req, timeout=timeout)
        return None, "no redirect"
    except urllib.error.HTTPError as exc:
        loc = exc.headers.get("Location") if exc.headers else None
        if exc.code in (301, 302, 303, 307, 308) and loc and "/releases/tag/" in loc:
            tag = urllib.parse.unquote(loc.rsplit("/releases/tag/", 1)[1].split("?")[0].strip("/"))
            if tag:
                return tag, None
        return None, f"redirect HTTP {exc.code}"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return None, f"redirect error: {exc}"


def git_ls_remote_latest_tag(repo: str, timeout: float, git_mirror: str | None) -> tuple[str | None, str | None, str | None]:
    ok, out = run_git(["ls-remote", "--tags", "--refs", git_url_for(repo, git_mirror)], None, timeout)
    if not ok:
        return None, None, out[:140]
    best_tag, best_sha, best_tuple = None, None, None
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) != 2 or not parts[1].startswith("refs/tags/"):
            continue
        sha, tag = parts[0], parts[1][len("refs/tags/"):]
        parsed = parse_semver(tag)
        if parsed and parsed[3] == "":
            if best_tuple is None or parsed[:3] > best_tuple:
                best_tuple, best_tag, best_sha = parsed[:3], tag, sha
    if not best_tag:
        return None, None, "no stable tags found"
    return best_tag, best_sha, None


def git_ls_remote_head(repo: str, branch: str, timeout: float, git_mirror: str | None) -> tuple[str | None, str | None]:
    ok, out = run_git(["ls-remote", git_url_for(repo, git_mirror), f"refs/heads/{branch}"], None, timeout)
    if not ok:
        return None, out[:140]
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) == 2 and parts[0]:
            return parts[0], None
    return None, f"branch {branch} not found"


def resolve_latest_release(repo: str, timeout: float, no_gh: bool, git_mirror: str | None) -> dict:
    errors: list[str] = []
    data, err = github_api_json(f"repos/{repo}/releases/latest", timeout, no_gh)
    if isinstance(data, dict) and data.get("tag_name"):
        tag = data["tag_name"]
        # Resolve commit SHA cleanly via git tag ref if available
        sha = None
        ref_data, _ = github_api_json(f"repos/{repo}/commits/{urllib.parse.quote(tag, safe='')}", timeout, no_gh)
        if isinstance(ref_data, dict):
            sha = ref_data.get("sha")
        return {"version": tag, "commit": sha, "publishedAt": data.get("published_at"), "transport": "github-api"}
    if err:
        errors.append(err)

    tag, err = github_latest_release_via_redirect(repo, timeout)
    if tag:
        return {"version": tag, "commit": None, "publishedAt": None, "transport": "github-redirect"}
    if err:
        errors.append(err)

    tag, sha, err = git_ls_remote_latest_tag(repo, timeout, git_mirror)
    if tag:
        return {"version": tag, "commit": sha, "publishedAt": None, "transport": "git-ls-remote"}
    if err:
        errors.append(err)

    return {"version": None, "error": "; ".join(errors)}


def resolve_latest_tag_only(repo: str, timeout: float, no_gh: bool, git_mirror: str | None) -> dict:
    errors: list[str] = []
    data, err = github_api_json(f"repos/{repo}/tags?per_page=20", timeout, no_gh)
    if isinstance(data, list):
        best_tag, best_sha, best_tuple = None, None, None
        for item in data:
            tag = item.get("name") or ""
            parsed = parse_semver(tag)
            if parsed and parsed[3] == "":
                if best_tuple is None or parsed[:3] > best_tuple:
                    best_tuple = parsed[:3]
                    best_tag = tag
                    best_sha = (item.get("commit") or {}).get("sha")
        if best_tag:
            return {"version": best_tag, "commit": best_sha, "transport": "github-api"}
    if err:
        errors.append(err)

    tag, sha, err = git_ls_remote_latest_tag(repo, timeout, git_mirror)
    if tag:
        return {"version": tag, "commit": sha, "transport": "git-ls-remote"}
    if err:
        errors.append(err)
    return {"version": None, "error": "; ".join(errors)}


def resolve_branch_head(repo: str, branch: str, timeout: float, no_gh: bool, git_mirror: str | None) -> dict:
    errors: list[str] = []
    data, err = github_api_json(f"repos/{repo}/commits/{branch}", timeout, no_gh)
    if isinstance(data, dict) and data.get("sha"):
        return {
            "commit": data["sha"],
            "commitDate": ((data.get("commit") or {}).get("author") or {}).get("date"),
            "transport": "github-api",
        }
    if err:
        errors.append(err)

    sha, err = git_ls_remote_head(repo, branch, timeout, git_mirror)
    if sha:
        return {"commit": sha, "commitDate": None, "transport": "git-ls-remote"}
    if err:
        errors.append(err)
    return {"commit": None, "error": "; ".join(errors)}


def resolve_bazaar_rules(repo: str, rules_file: str, timeout: float, no_gh: bool, raw_mirror: str | None) -> dict:
    errors: list[str] = []
    # 1. Path-scoped latest commit via GitHub API
    data, err = github_api_json(f"repos/{repo}/commits?path={urllib.parse.quote(rules_file)}&per_page=1", timeout, no_gh)
    if isinstance(data, list) and data and isinstance(data[0], dict) and data[0].get("sha"):
        sha = data[0]["sha"]
        cdate = ((data[0].get("commit") or {}).get("author") or {}).get("date")
        # Also compute README sha256 if we want content confirmation, or keep commit
        return {"commit": sha, "commitDate": cdate, "readmeSha256": None, "transport": "github-api"}
    if err:
        errors.append(err)

    # 2. Zero-API-quota fallback: fetch raw README.md and hash content
    raw_url = f"https://raw.githubusercontent.com/{repo}/main/{rules_file.lstrip('/')}"
    urls = [f"{raw_mirror.rstrip('/')}/{raw_url}", raw_url] if raw_mirror else [raw_url]
    for url in urls:
        raw, rerr = http_bytes(url, timeout)
        if raw is not None:
            return {
                "commit": None,
                "commitDate": None,
                "readmeSha256": hashlib.sha256(raw).hexdigest(),
                "transport": "raw-sha256",
            }
        if rerr:
            errors.append(rerr)
    return {"commit": None, "readmeSha256": None, "error": "; ".join(errors)}


def resolve_npm_latest(pkg: str, timeout: float) -> dict:
    encoded = urllib.parse.quote(pkg, safe="@/")
    data, err = http_json(f"https://registry.npmjs.org/{encoded}/latest", timeout)
    if isinstance(data, dict) and data.get("version"):
        return {"version": data["version"], "transport": "npm-registry"}
    return {"version": None, "error": err or "npm check failed"}


def fetch_siyuan_release_highlights(repo: str, since_ver: str, until_ver: str, timeout: float, no_gh: bool) -> str:
    since_v = parse_semver(since_ver)
    until_v = parse_semver(until_ver)
    chunks: list[str] = []
    for page in range(1, 3):
        data, err = github_api_json(f"repos/{repo}/releases?per_page=100&page={page}", timeout, no_gh)
        if err or not isinstance(data, list) or not data:
            break
        reached = False
        for rel in data:
            if rel.get("draft") or rel.get("prerelease"):
                continue
            tag = rel.get("tag_name") or ""
            sv = parse_semver(tag)
            if since_v and sv and sv[:3] <= since_v[:3]:
                reached = True
                continue
            if until_v and sv and sv[:3] > until_v[:3]:
                continue
            body = rel.get("body") or ""
            keep: list[str] = []
            h2 = h3 = ""
            keep_sec = {"upgrade notice", "abolishment", "development", "breaking changes"}
            for line in body.splitlines():
                s = line.strip()
                if s.startswith("## "):
                    h2, h3 = s[3:].strip().lower(), ""
                    if h2 in keep_sec:
                        keep.append(line)
                    continue
                if s.startswith("### "):
                    h3 = s[4:].strip().lower()
                    if h3 in keep_sec:
                        keep.append(line)
                    continue
                if h2 in keep_sec or h3 in keep_sec:
                    if s:
                        keep.append(line)
                elif s.startswith(("* ", "- ")) and PLUGIN_KEYWORDS_RE.search(s):
                    keep.append(line)
            if keep:
                chunks.append(f"### {tag} ({(rel.get('published_at') or '')[:10]})\n" + "\n".join(keep[:40]))
        if reached:
            break
    return "\n\n".join(chunks)


def sparse_checkout_repo(repo: str, ref: str, paths: list[str], dest: Path, timeout: float, git_mirror: str | None) -> tuple[bool, str]:
    url = git_url_for(repo, git_mirror)
    ok, msg = run_git(
        ["clone", "--depth", "1", "--branch", ref, "--filter=blob:none", "--no-checkout", url, str(dest)],
        None,
        timeout,
    )
    if not ok:
        return False, f"clone {repo}@{ref} failed: {msg}"
    sparse_args = ["sparse-checkout", "set", "--no-cone"] + [f"/{p.lstrip('/')}" for p in paths]
    ok, msg = run_git(sparse_args, dest, timeout)
    if not ok:
        return False, f"sparse-checkout {repo} failed: {msg}"
    ok, msg = run_git(["checkout", "--quiet"], dest, timeout)
    if not ok:
        return False, f"checkout {repo} failed: {msg}"
    ok, sha = run_git(["rev-parse", "HEAD"], dest, 15)
    return True, sha if ok else ""


def should_exclude(rel_posix: str, name: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(name, p) or fnmatch.fnmatch(rel_posix, p) for p in patterns)


def copy_curated(src_root: Path, dst_root: Path, paths: list[str], excludes: list[str]) -> tuple[int, list[str]]:
    count = 0
    missing: list[str] = []
    for rel in paths:
        src = src_root / rel
        if not src.exists():
            missing.append(rel)
            continue
        if src.is_file():
            rel_posix = src.relative_to(src_root).as_posix()
            if should_exclude(rel_posix, src.name, excludes):
                continue
            dst = dst_root / rel_posix
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            count += 1
        elif src.is_dir():
            for f in sorted(src.rglob("*")):
                if not f.is_file():
                    continue
                rel_posix = f.relative_to(src_root).as_posix()
                if should_exclude(rel_posix, f.name, excludes):
                    continue
                dst = dst_root / rel_posix
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, dst)
                count += 1
    return count, missing


def clean_pycache(root: Path) -> None:
    for p in list(root.rglob("__pycache__")):
        if ".git" not in p.parts:
            shutil.rmtree(p, ignore_errors=True)
    for p in list(root.rglob("*.pyc")):
        if ".git" not in p.parts:
            p.unlink(missing_ok=True)


def acquire_lock(skill_root: Path):
    git_dir = skill_root / ".git"
    lock_path = (git_dir if git_dir.is_dir() else skill_root) / "siyuan-auto-update.lock"
    fh = open(lock_path, "w", encoding="utf-8")
    if fcntl is not None:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            fh.close()
            return None
    fh.write(f"pid={os.getpid()}\n")
    fh.flush()
    return fh


def check_clean_worktree(skill_root: Path) -> tuple[bool, list[str]]:
    ok, out = run_git(["status", "--porcelain"], skill_root, 15)
    if not ok:
        return False, [f"git status failed: {out}"]
    dirty = [line for line in out.splitlines() if line.strip()]
    return len(dirty) == 0, dirty


def check_all_upstreams(baseline: dict, args: argparse.Namespace) -> tuple[dict, list[dict], list[str], bool]:
    """Probe all tracked upstream sources concurrently. Returns (upstream_info, changes, warnings, fatal_degraded)."""
    upstream: dict = {}
    changes: list[dict] = []
    warnings: list[str] = []
    core_ok = False

    bz_cfg = baseline["bazaar"]
    with ThreadPoolExecutor(max_workers=6) as pool:
        f_sy = pool.submit(resolve_latest_release, baseline["siyuan"]["repo"], args.timeout, args.no_gh, args.git_mirror)
        f_pt = pool.submit(resolve_latest_tag_only, baseline["petal"]["repo"], args.timeout, args.no_gh, args.git_mirror)
        f_npm_sy = pool.submit(resolve_npm_latest, baseline["petal"]["npmPackage"], args.timeout)
        f_ps_head = pool.submit(resolve_branch_head, baseline["pluginSample"]["repo"], "main", args.timeout, args.no_gh, args.git_mirror)
        f_ps_rel = pool.submit(resolve_latest_release, baseline["pluginSample"]["repo"], args.timeout, args.no_gh, args.git_mirror)
        f_vs_head = pool.submit(resolve_branch_head, baseline["pluginSampleViteSvelte"]["repo"], "main", args.timeout, args.no_gh, args.git_mirror)
        f_bz = pool.submit(resolve_bazaar_rules, bz_cfg["repo"], bz_cfg.get("rulesFile", "README.md"), args.timeout, args.no_gh, args.raw_mirror)
        f_kits = pool.submit(resolve_npm_latest, baseline["pluginKits"]["npmPackage"], args.timeout)

        sy = f_sy.result()
        pt = f_pt.result()
        npm_sy = f_npm_sy.result()
        ps_head = f_ps_head.result()
        ps_rel = f_ps_rel.result()
        vs_head = f_vs_head.result()
        bz = f_bz.result()
        kits = f_kits.result()

    # 1. SiYuan latest stable release (core)
    upstream["siyuan"] = sy
    if sy.get("version"):
        core_ok = True
        cmp = compare_semver(sy["version"], baseline["siyuan"]["version"])
        if cmp is not None and cmp > 0:
            changes.append({
                "source": "siyuan",
                "old": baseline["siyuan"]["version"],
                "new": sy["version"],
                "semantic": True,
            })
    else:
        warnings.append(f"siyuan check failed: {sy.get('error')}")

    # 2. Petal latest stable tag + npm siyuan (core)
    upstream["petal"] = pt
    upstream["siyuanNpm"] = npm_sy
    if pt.get("version"):
        core_ok = True
        cmp = compare_semver(pt["version"], baseline["petal"]["version"])
        if cmp is not None and cmp > 0:
            changes.append({
                "source": "petal",
                "old": baseline["petal"]["version"],
                "new": pt["version"],
                "semantic": True,
            })
    else:
        warnings.append(f"petal check failed: {pt.get('error')}")
    if npm_sy.get("version"):
        cmp_n = compare_semver(npm_sy["version"], baseline["petal"]["npmVersion"])
        if cmp_n is not None and cmp_n > 0 and not any(c["source"] == "petal" for c in changes):
            changes.append({
                "source": "siyuanNpm",
                "old": baseline["petal"]["npmVersion"],
                "new": npm_sy["version"],
                "semantic": True,
            })
    else:
        warnings.append(f"npm siyuan check failed: {npm_sy.get('error')}")

    # 3. plugin-sample main HEAD & latest release
    upstream["pluginSample"] = {"head": ps_head, "release": ps_rel}
    if ps_head.get("commit"):
        if ps_head["commit"] != baseline["pluginSample"]["commit"]:
            changes.append({
                "source": "pluginSample",
                "old": baseline["pluginSample"]["commit"][:7],
                "new": ps_head["commit"][:7],
                "semantic": True,
            })
    else:
        warnings.append(f"plugin-sample head check failed: {ps_head.get('error')}")
    if ps_rel.get("version"):
        cmp_pr = compare_semver(ps_rel["version"], baseline["pluginSample"]["release"])
        if cmp_pr is not None and cmp_pr > 0 and not any(c["source"] == "pluginSample" for c in changes):
            changes.append({
                "source": "pluginSampleRelease",
                "old": baseline["pluginSample"]["release"],
                "new": ps_rel["version"],
                "semantic": True,
            })

    # 4. plugin-sample-vite-svelte main HEAD
    upstream["pluginSampleViteSvelte"] = vs_head
    if vs_head.get("commit"):
        if vs_head["commit"] != baseline["pluginSampleViteSvelte"]["commit"]:
            changes.append({
                "source": "pluginSampleViteSvelte",
                "old": baseline["pluginSampleViteSvelte"]["commit"][:7],
                "new": vs_head["commit"][:7],
                "semantic": False,
            })
    else:
        warnings.append(f"plugin-sample-vite-svelte check failed: {vs_head.get('error')}")

    # 5. bazaar README.md rules (avoids hourly plugins.txt noise)
    upstream["bazaar"] = bz
    if bz.get("commit"):
        if bz["commit"] != bz_cfg.get("commit"):
            changes.append({
                "source": "bazaarRules",
                "old": (bz_cfg.get("commit") or "")[:7],
                "new": bz["commit"][:7],
                "semantic": True,
            })
    elif bz.get("readmeSha256"):
        if bz["readmeSha256"] != bz_cfg.get("readmeSha256"):
            changes.append({
                "source": "bazaarRules",
                "old": (bz_cfg.get("readmeSha256") or "")[:12],
                "new": bz["readmeSha256"][:12],
                "semantic": True,
            })
    else:
        warnings.append(f"bazaar rules check failed: {bz.get('error')}")

    # 6. @frostime/siyuan-plugin-kits npm version
    upstream["pluginKits"] = kits
    if kits.get("version"):
        cmp_k = compare_semver(kits["version"], baseline["pluginKits"]["npmVersion"])
        if cmp_k is not None and cmp_k > 0:
            changes.append({
                "source": "pluginKits",
                "old": baseline["pluginKits"]["npmVersion"],
                "new": kits["version"],
                "semantic": False,
            })
    else:
        warnings.append(f"plugin-kits check failed: {kits.get('error')}")

    fatal_degraded = not core_ok
    return upstream, changes, warnings, fatal_degraded


def push_to_remotes(skill_root: Path, remotes: list[str], timeout: float) -> tuple[bool, list[dict]]:
    ok_branch, branch = run_git(["rev-parse", "--abbrev-ref", "HEAD"], skill_root, 10)
    if not ok_branch or not branch or branch == "HEAD":
        return False, [{"remote": "*", "ok": False, "message": f"cannot determine branch: {branch}"}]
    results: list[dict] = []
    all_ok = True
    for remote in remotes:
        remote = remote.strip()
        if not remote:
            continue
        ok, msg = run_git(["push", remote, f"HEAD:{branch}"], skill_root, timeout)
        results.append({"remote": remote, "ok": ok, "message": msg or "pushed"})
        if not ok:
            all_ok = False
    return all_ok, results


def commit_changes(skill_root: Path, message: str) -> tuple[bool, str | None, str]:
    clean_pycache(skill_root)
    ok_st, st_out = run_git(["status", "--porcelain"], skill_root, 15)
    if not ok_st:
        return False, None, f"git status failed: {st_out}"
    if not st_out.strip():
        return True, None, "no changes to commit"
    ok_add, add_out = run_git(["add", "-A"], skill_root, 20)
    if not ok_add:
        return False, None, f"git add failed: {add_out}"
    ok_cm, cm_out = run_git(["commit", "-m", message], skill_root, 20)
    if not ok_cm:
        return False, None, f"git commit failed: {cm_out}"
    ok_sha, sha = run_git(["rev-parse", "--short", "HEAD"], skill_root, 10)
    return True, sha if ok_sha else "HEAD", cm_out


def emit_output(payload: dict, as_json: bool, one_liner: str) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(one_liner)


def handle_mark_reviewed(args: argparse.Namespace, baseline: dict, gen_mod) -> int:
    clean_pycache(SKILL_ROOT)
    today = date.today().isoformat()
    baseline.setdefault("review", {})
    baseline["review"]["pendingProseReview"] = False
    baseline["review"]["lastReviewedAt"] = today

    source_root = (SKILL_ROOT / baseline["snapshot"]["path"]).resolve()
    delta_md = gen_mod.render_upstream_delta_md(baseline, [], None, "", False)
    delta_path = SKILL_ROOT / "references/upstream-delta.generated.md"
    errors = gen_mod.validate_skill_tree(SKILL_ROOT, source_root, staged_docs={delta_path: delta_md})
    if errors:
        payload = {"status": "failed", "errors": errors}
        emit_output(payload, args.json, f"FAILED: self-check failed ({'; '.join(errors[:3])})")
        return 2

    BASELINE_PATH.write_text(json.dumps(baseline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    delta_path.write_text(delta_md, encoding="utf-8")
    gen_mod.sync_baseline_markers(SKILL_ROOT, baseline)

    commit_sha = None
    if not args.no_commit:
        ok, commit_sha, msg = commit_changes(
            SKILL_ROOT,
            f"chore: mark prose review complete for SiYuan {baseline['siyuan']['version']}",
        )
        if not ok:
            emit_output({"status": "failed", "error": msg}, args.json, f"FAILED: {msg}")
            return 2

    push_results: list[dict] = []
    if args.push:
        remotes = [r.strip() for r in args.remotes.split(",") if r.strip()]
        ok_push, push_results = push_to_remotes(SKILL_ROOT, remotes, args.git_timeout)
        if not ok_push:
            summary = ", ".join(f"{r['remote']}={'OK' if r['ok'] else 'FAIL(' + r['message'][:60] + ')'}" for r in push_results)
            emit_output(
                {"status": "push_failed", "commit": commit_sha, "push": push_results},
                args.json,
                f"PUSH_FAILED commit={commit_sha} [{summary}]",
            )
            return 2

    payload = {"status": "reviewed", "commit": commit_sha, "push": push_results}
    emit_output(
        payload,
        args.json,
        f"REVIEWED baseline={baseline['siyuan']['version']} commit={commit_sha or 'none'}"
        + (f" pushed={','.join(r['remote'] for r in push_results)}" if push_results else ""),
    )
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check-only", action="store_true", help="Lightweight preflight only (0=no update, 10=update available, 2=error/degraded).")
    parser.add_argument("--push", action="store_true", help="Push committed update to configured remotes (default off for safe testing).")
    parser.add_argument("--remotes", default="origin,github", help="Comma-separated remotes for --push (default: origin,github).")
    parser.add_argument("--no-commit", action="store_true", help="Update files and self-check without creating a git commit.")
    parser.add_argument("--mark-reviewed", action="store_true", help="Clear pendingProseReview after LLM prose polish, self-check, commit, and optionally --push.")
    parser.add_argument("--force", action="store_true", help="Force snapshot sync & doc regeneration even if baseline matches upstream.")
    parser.add_argument("--timeout", type=float, default=12.0, help="HTTP/API check timeout in seconds (default: 12).")
    parser.add_argument("--git-timeout", type=float, default=90.0, help="Git clone/push timeout in seconds (default: 90).")
    parser.add_argument("--no-gh", action="store_true", help="Skip gh CLI (forces REST/redirect/git fallbacks).")
    parser.add_argument("--raw-mirror", default=os.environ.get("SIYUAN_RAW_MIRROR"), help="Optional mirror prefix for raw.githubusercontent.com.")
    parser.add_argument("--git-mirror", default=os.environ.get("SIYUAN_GIT_MIRROR"), help="Optional mirror prefix for github.com git clones.")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not BASELINE_PATH.is_file():
        emit_output({"status": "failed", "error": f"baseline.json missing at {BASELINE_PATH}"}, args.json, "FAILED: baseline.json missing")
        return 2

    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))

    # --check-only is read-only and does not need git mutation or lock
    if args.check_only:
        upstream, changes, warnings, fatal_degraded = check_all_upstreams(baseline, args)
        if fatal_degraded:
            payload = {"status": "degraded", "warnings": warnings, "upstream": upstream}
            emit_output(payload, args.json, f"DEGRADED: {'; '.join(warnings[:2])}")
            return 2
        if not changes:
            payload = {"status": "no_update", "baseline": baseline["siyuan"]["version"], "warnings": warnings}
            emit_output(
                payload,
                args.json,
                f"NO_UPDATE siyuan={baseline['siyuan']['version']} petal={baseline['petal']['version']} "
                f"sample={baseline['pluginSample']['commit'][:7]} bazaar={baseline['bazaar']['commit'][:7]} "
                f"kits={baseline['pluginKits']['npmVersion']}",
            )
            return 0
        summary = ", ".join(f"{c['source']}:{c['old']}->{c['new']}" for c in changes)
        payload = {"status": "update_available", "changes": changes, "warnings": warnings}
        emit_output(payload, args.json, f"UPDATE_AVAILABLE [{summary}]")
        return 10

    # Mutating modes require exclusive lock
    lock_fh = acquire_lock(SKILL_ROOT)
    if lock_fh is None:
        emit_output({"status": "locked"}, args.json, "LOCKED: another auto-update run is already in progress")
        return 2

    try:
        gen_mod = _load_generate_docs()

        if args.mark_reviewed:
            return handle_mark_reviewed(args, baseline, gen_mod)

        # Refuse to overwrite uncommitted user edits
        clean_pycache(SKILL_ROOT)
        is_clean, dirty_lines = check_clean_worktree(SKILL_ROOT)
        if not is_clean:
            payload = {"status": "dirty", "dirtyFiles": dirty_lines[:20]}
            emit_output(
                payload,
                args.json,
                f"DIRTY_WORKTREE: refusing to overwrite {len(dirty_lines)} uncommitted change(s) (first: {dirty_lines[0]})",
            )
            return 2

        upstream, changes, warnings, fatal_degraded = check_all_upstreams(baseline, args)
        if fatal_degraded:
            payload = {"status": "degraded", "warnings": warnings, "upstream": upstream}
            emit_output(payload, args.json, f"DEGRADED: {'; '.join(warnings[:2])}")
            return 2

        if not changes and not args.force:
            payload = {"status": "no_update", "baseline": baseline["siyuan"]["version"], "warnings": warnings}
            emit_output(
                payload,
                args.json,
                f"NO_UPDATE siyuan={baseline['siyuan']['version']} petal={baseline['petal']['version']} "
                f"sample={baseline['pluginSample']['commit'][:7]} bazaar={baseline['bazaar']['commit'][:7]} "
                f"kits={baseline['pluginKits']['npmVersion']}",
            )
            return 0

        # Stage new snapshot and generated docs completely in temp dir before touching repo
        snap_cfg = baseline["snapshot"]
        target_source_dir = (SKILL_ROOT / snap_cfg["path"]).resolve()
        old_inv = gen_mod.extract_inventory(target_source_dir) if target_source_dir.is_dir() else {}

        new_baseline = json.loads(json.dumps(baseline))
        today = date.today().isoformat()
        new_baseline["syncedAt"] = today

        new_sy_ver = (upstream.get("siyuan") or {}).get("version") or baseline["siyuan"]["version"]
        new_pt_ver = (upstream.get("petal") or {}).get("version") or baseline["petal"]["version"]
        new_npm_sy = (upstream.get("siyuanNpm") or {}).get("version") or new_pt_ver.lstrip("v")

        tmp_root = Path(tempfile.mkdtemp(prefix="siyuan-auto-update-"))
        try:
            staged_source = tmp_root / "siyuan-source"
            staged_source.mkdir(parents=True, exist_ok=True)

            # Decide whether snapshot files need cloning (if siyuan, petal, pluginSample changed or --force)
            changed_sources = {c["source"] for c in changes}
            need_siyuan_clone = args.force or "siyuan" in changed_sources or not target_source_dir.is_dir()
            need_petal_clone = args.force or "petal" in changed_sources or not (target_source_dir / "petal").is_dir()
            need_sample_clone = args.force or "pluginSample" in changed_sources or "pluginSampleRelease" in changed_sources or not (target_source_dir / "plugin-sample").is_dir()

            if need_siyuan_clone:
                sy_clone = tmp_root / "siyuan-clone"
                ok, sha = sparse_checkout_repo(
                    baseline["siyuan"]["repo"], new_sy_ver, snap_cfg["siyuanPaths"], sy_clone, args.git_timeout, args.git_mirror
                )
                if not ok:
                    emit_output({"status": "failed", "error": sha}, args.json, f"FAILED: {sha}")
                    return 2
                _, missing = copy_curated(sy_clone, staged_source, snap_cfg["siyuanPaths"], snap_cfg.get("excludePatterns", []))
                if missing:
                    warnings.append(f"missing optional paths in {new_sy_ver}: {missing[:5]}")
                new_baseline["siyuan"]["version"] = new_sy_ver
                if sha:
                    new_baseline["siyuan"]["commit"] = sha
                if (upstream.get("siyuan") or {}).get("publishedAt"):
                    new_baseline["siyuan"]["publishedAt"] = upstream["siyuan"]["publishedAt"]
            else:
                shutil.copytree(target_source_dir, staged_source, dirs_exist_ok=True)

            # Petal companion files
            petal_files = snap_cfg.get("petalFiles") or []
            if need_petal_clone and petal_files:
                pt_clone = tmp_root / "petal-clone"
                ok, sha = sparse_checkout_repo(
                    baseline["petal"]["repo"], new_pt_ver, petal_files, pt_clone, args.git_timeout, args.git_mirror
                )
                if not ok:
                    emit_output({"status": "failed", "error": sha}, args.json, f"FAILED: {sha}")
                    return 2
                petal_dst = staged_source / "petal"
                petal_dst.mkdir(parents=True, exist_ok=True)
                for pf in petal_files:
                    if (pt_clone / pf).is_file():
                        shutil.copy2(pt_clone / pf, petal_dst / pf)
                new_baseline["petal"]["version"] = new_pt_ver
                new_baseline["petal"]["npmVersion"] = new_npm_sy
                if sha:
                    new_baseline["petal"]["commit"] = sha
            elif not need_petal_clone and (target_source_dir / "petal").is_dir() and not (staged_source / "petal").is_dir():
                shutil.copytree(target_source_dir / "petal", staged_source / "petal", dirs_exist_ok=True)
            if (upstream.get("siyuanNpm") or {}).get("version"):
                new_baseline["petal"]["npmVersion"] = upstream["siyuanNpm"]["version"]

            # plugin-sample companion files
            sample_files = snap_cfg.get("pluginSampleFiles") or []
            if need_sample_clone and sample_files:
                ps_clone = tmp_root / "sample-clone"
                ok, sha = sparse_checkout_repo(
                    baseline["pluginSample"]["repo"], "main", sample_files, ps_clone, args.git_timeout, args.git_mirror
                )
                if not ok:
                    emit_output({"status": "failed", "error": sha}, args.json, f"FAILED: {sha}")
                    return 2
                sample_dst = staged_source / "plugin-sample"
                sample_dst.mkdir(parents=True, exist_ok=True)
                for sf in sample_files:
                    src_f = ps_clone / sf
                    if src_f.is_file():
                        dst_f = sample_dst / sf
                        dst_f.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(src_f, dst_f)
                if sha:
                    new_baseline["pluginSample"]["commit"] = sha
            elif not need_sample_clone and (target_source_dir / "plugin-sample").is_dir() and not (staged_source / "plugin-sample").is_dir():
                shutil.copytree(target_source_dir / "plugin-sample", staged_source / "plugin-sample", dirs_exist_ok=True)

            ps_up = upstream.get("pluginSample") or {}
            if (ps_up.get("release") or {}).get("version"):
                new_baseline["pluginSample"]["release"] = ps_up["release"]["version"]
            if (ps_up.get("head") or {}).get("commit"):
                new_baseline["pluginSample"]["commit"] = ps_up["head"]["commit"]
            if (ps_up.get("head") or {}).get("commitDate"):
                new_baseline["pluginSample"]["commitDate"] = ps_up["head"]["commitDate"]

            vs_up = upstream.get("pluginSampleViteSvelte") or {}
            if vs_up.get("commit"):
                new_baseline["pluginSampleViteSvelte"]["commit"] = vs_up["commit"]
            if vs_up.get("commitDate"):
                new_baseline["pluginSampleViteSvelte"]["commitDate"] = vs_up["commitDate"]

            bz_up = upstream.get("bazaar") or {}
            if bz_up.get("commit"):
                new_baseline["bazaar"]["commit"] = bz_up["commit"]
            if bz_up.get("commitDate"):
                new_baseline["bazaar"]["commitDate"] = bz_up["commitDate"]
            if bz_up.get("readmeSha256"):
                new_baseline["bazaar"]["readmeSha256"] = bz_up["readmeSha256"]
            elif "bazaarRules" in changed_sources:
                raw_url = f"https://raw.githubusercontent.com/{baseline['bazaar']['repo']}/main/{baseline['bazaar'].get('rulesFile', 'README.md')}"
                raw_b, _ = http_bytes(raw_url, args.timeout)
                if raw_b is not None:
                    new_baseline["bazaar"]["readmeSha256"] = hashlib.sha256(raw_b).hexdigest()

            kits_up = upstream.get("pluginKits") or {}
            if kits_up.get("version"):
                new_baseline["pluginKits"]["npmVersion"] = kits_up["version"]

            # Compute deterministic inventory & API surface diff
            new_inv = gen_mod.extract_inventory(staged_source)
            inv_diff = gen_mod.diff_inventories(old_inv, new_inv) if old_inv else None

            needs_prose_review = bool(
                any(c.get("semantic") for c in changes)
                or (inv_diff and inv_diff.get("hasSurfaceChanges"))
            )
            new_baseline.setdefault("review", {})
            new_baseline["review"]["lastAutoUpdateAt"] = today
            if needs_prose_review:
                new_baseline["review"]["pendingProseReview"] = True

            release_highlights = ""
            if "siyuan" in changed_sources:
                release_highlights = fetch_siyuan_release_highlights(
                    baseline["siyuan"]["repo"], baseline["siyuan"]["version"], new_sy_ver, args.timeout, args.no_gh
                )

            inv_md = gen_mod.render_api_inventory_md(new_baseline, new_inv)
            delta_md = gen_mod.render_upstream_delta_md(
                new_baseline, changes, inv_diff, release_highlights, needs_prose_review
            )

            staged_docs = {
                SKILL_ROOT / "references/api-inventory.generated.md": inv_md,
                SKILL_ROOT / "references/upstream-delta.generated.md": delta_md,
            }

            # Self-validate BEFORE mutating the live repo
            errors = gen_mod.validate_skill_tree(SKILL_ROOT, staged_source, staged_docs=staged_docs)
            if errors:
                payload = {"status": "failed", "stage": "validation", "errors": errors}
                emit_output(payload, args.json, f"FAILED: self-check failed ({'; '.join(errors[:3])}); repo untouched")
                return 2

            # Atomic-ish swap with rollback backup
            backup_root = tmp_root / "backup"
            backup_root.mkdir(parents=True, exist_ok=True)
            backed_up_files: list[tuple[Path, Path | None]] = []
            swapped_source = False
            try:
                if target_source_dir.exists():
                    shutil.move(str(target_source_dir), str(backup_root / "siyuan-source"))
                shutil.move(str(staged_source), str(target_source_dir))
                swapped_source = True

                for doc_path, content in staged_docs.items():
                    if doc_path.is_file():
                        bk = backup_root / doc_path.name
                        shutil.copy2(doc_path, bk)
                        backed_up_files.append((doc_path, bk))
                    else:
                        backed_up_files.append((doc_path, None))
                    doc_path.write_text(content, encoding="utf-8")

                bk_base = backup_root / "baseline.json"
                shutil.copy2(BASELINE_PATH, bk_base)
                backed_up_files.append((BASELINE_PATH, bk_base))
                BASELINE_PATH.write_text(json.dumps(new_baseline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

                for marker_rel in ("SKILL.md", "README.md", "references/source-map.md"):
                    mp = SKILL_ROOT / marker_rel
                    if mp.is_file():
                        bk = backup_root / marker_rel.replace("/", "__")
                        shutil.copy2(mp, bk)
                        backed_up_files.append((mp, bk))
                gen_mod.sync_baseline_markers(SKILL_ROOT, new_baseline)
            except Exception as exc:
                # Roll back every mutated path
                if swapped_source:
                    shutil.rmtree(target_source_dir, ignore_errors=True)
                    if (backup_root / "siyuan-source").exists():
                        shutil.move(str(backup_root / "siyuan-source"), str(target_source_dir))
                for dst, bk in backed_up_files:
                    if bk and bk.exists():
                        shutil.copy2(bk, dst)
                    elif bk is None and dst.exists():
                        dst.unlink(missing_ok=True)
                emit_output({"status": "failed", "error": str(exc)}, args.json, f"FAILED: swap rolled back ({exc})")
                return 2

            # Commit
            change_summary = ", ".join(f"{c['source']} {c['old']}->{c['new']}" for c in changes) or "forced refresh"
            commit_sha = None
            if not args.no_commit:
                ok_cm, commit_sha, cm_msg = commit_changes(
                    SKILL_ROOT,
                    f"chore(auto-update): {change_summary}",
                )
                if not ok_cm:
                    emit_output({"status": "failed", "error": cm_msg}, args.json, f"FAILED: {cm_msg}")
                    return 2

            # Optional dual-remote push
            push_results: list[dict] = []
            if args.push and commit_sha:
                remotes = [r.strip() for r in args.remotes.split(",") if r.strip()]
                ok_push, push_results = push_to_remotes(SKILL_ROOT, remotes, args.git_timeout)
                if not ok_push:
                    summary = ", ".join(
                        f"{r['remote']}={'OK' if r['ok'] else 'FAIL(' + r['message'][:60] + ')'}" for r in push_results
                    )
                    payload = {
                        "status": "push_failed",
                        "commit": commit_sha,
                        "changes": changes,
                        "needsProseReview": needs_prose_review,
                        "push": push_results,
                    }
                    emit_output(payload, args.json, f"PUSH_FAILED commit={commit_sha} [{summary}]")
                    return 2

            status = "updated_needs_llm_review" if needs_prose_review else "updated"
            exit_code = 11 if needs_prose_review else 10
            payload = {
                "status": status,
                "changes": changes,
                "commit": commit_sha,
                "needsProseReview": needs_prose_review,
                "handoffFile": "references/upstream-delta.generated.md" if needs_prose_review else None,
                "push": push_results,
                "warnings": warnings,
            }
            push_note = (
                " pushed=" + ",".join(r["remote"] for r in push_results)
                if push_results
                else ""
            )
            emit_output(
                payload,
                args.json,
                f"{status.upper()} [{change_summary}] commit={commit_sha or 'none'}{push_note}",
            )
            return exit_code
        finally:
            shutil.rmtree(tmp_root, ignore_errors=True)
    finally:
        if fcntl is not None:
            try:
                fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
        lock_fh.close()


if __name__ == "__main__":
    raise SystemExit(main())
