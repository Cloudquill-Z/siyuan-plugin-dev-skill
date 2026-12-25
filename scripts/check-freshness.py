#!/usr/bin/env python3
"""Check whether this skill's SiYuan baseline is up to date against upstream, a target project, or a running SiYuan instance.

Uses only the Python standard library. Resolves all paths relative to the skill root.
Exit codes:
  0 - fresh (baseline matches upstream and covers target project / running instance)
  1 - stale (upstream, target project minAppVersion, or running SiYuan is newer than baseline)
  2 - degraded (network / rate-limit / offline prevented upstream verification; offline guidance printed)
"""

from __future__ import annotations

import argparse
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


def parse_semver(version: str | None) -> tuple[int, int, int, str] | None:
    if not version:
        return None
    m = re.search(r"v?(\d+)\.(\d+)\.(\d+)(?:[-+]([0-9A-Za-z.-]+))?", version.strip())
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4) or "")


def compare_semver(a: str | None, b: str | None) -> int | None:
    """Compare two semver strings; returns -1 (a < b), 0 (a == b), 1 (a > b), or None if unparseable."""
    pa, pb = parse_semver(a), parse_semver(b)
    if pa is None or pb is None:
        return None
    if pa[:3] != pb[:3]:
        return -1 if pa[:3] < pb[:3] else 1
    # Release > prerelease when major.minor.patch match
    if pa[3] == pb[3]:
        return 0
    if pa[3] == "":
        return 1
    if pb[3] == "":
        return -1
    return -1 if pa[3] < pb[3] else 1


def load_baseline() -> dict:
    if not BASELINE_PATH.is_file():
        raise FileNotFoundError(f"baseline.json not found at {BASELINE_PATH}")
    return json.loads(BASELINE_PATH.read_text(encoding="utf-8"))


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
        return None, f"gh api exec error: {exc}"
    if proc.returncode != 0:
        msg = (proc.stderr or proc.stdout).strip().splitlines()[:1]
        return None, f"gh api failed: {msg[0] if msg else proc.returncode}"
    try:
        return json.loads(proc.stdout), None
    except json.JSONDecodeError as exc:
        return None, f"gh api invalid json: {exc}"


def http_json(url: str, timeout: float, headers: dict[str, str] | None = None, method: str = "GET", body: bytes | None = None) -> tuple[dict | list | None, str | None]:
    req_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, data=body, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw), None
    except urllib.error.HTTPError as exc:
        remaining = exc.headers.get("X-RateLimit-Remaining") if exc.headers else None
        if exc.code == 403 and remaining == "0":
            return None, "GitHub API rate limit exceeded (HTTP 403)"
        return None, f"HTTP {exc.code}: {exc.reason}"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return None, f"network error: {exc}"
    except json.JSONDecodeError as exc:
        return None, f"invalid JSON response: {exc}"


def github_latest_release_via_redirect(repo: str, timeout: float) -> tuple[str | None, str | None]:
    """Zero-API-quota fallback: follow https://github.com/<repo>/releases/latest redirect to extract the tag."""
    url = f"https://github.com/{repo}/releases/latest"

    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    opener = urllib.request.build_opener(_NoRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT}, method="HEAD")
    try:
        opener.open(req, timeout=timeout)
        return None, "no redirect on /releases/latest"
    except urllib.error.HTTPError as exc:
        loc = exc.headers.get("Location") if exc.headers else None
        if exc.code in (301, 302, 303, 307, 308) and loc and "/releases/tag/" in loc:
            tag = urllib.parse.unquote(loc.rsplit("/releases/tag/", 1)[1].split("?")[0].strip("/"))
            if tag:
                return tag, None
        return None, f"redirect probe HTTP {exc.code}"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return None, f"redirect probe failed: {exc}"


def git_latest_stable_tag(repo: str, timeout: float) -> tuple[str | None, str | None]:
    """Zero-API-quota fallback using git ls-remote --tags."""
    if not shutil.which("git"):
        return None, "git unavailable"
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    try:
        proc = subprocess.run(
            ["git", "ls-remote", "--tags", "--refs", f"https://github.com/{repo}.git"],
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return None, f"git ls-remote timed out after {timeout}s"
    except OSError as exc:
        return None, f"git exec error: {exc}"
    if proc.returncode != 0:
        return None, f"git ls-remote failed: {(proc.stderr or '').strip()[:120]}"
    best_tag = None
    best_tuple = None
    for line in proc.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) != 2 or not parts[1].startswith("refs/tags/"):
            continue
        tag = parts[1][len("refs/tags/"):]
        parsed = parse_semver(tag)
        if parsed and parsed[3] == "":
            if best_tuple is None or parsed[:3] > best_tuple:
                best_tuple = parsed[:3]
                best_tag = tag
    if not best_tag:
        return None, "no stable semver tags found"
    return best_tag, None


def fetch_github_latest_release(repo: str, timeout: float, no_gh: bool) -> dict:
    errors: list[str] = []
    # 1. gh api (authenticated, 5000/hr)
    data, err = gh_api_json(f"repos/{repo}/releases/latest", timeout, no_gh)
    if isinstance(data, dict) and data.get("tag_name"):
        return {
            "version": data["tag_name"],
            "publishedAt": data.get("published_at"),
            "transport": "gh-api",
        }
    if err and not no_gh:
        errors.append(err)

    # 2. Direct GitHub REST API (uses GITHUB_TOKEN / GH_TOKEN if present)
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data, err = http_json(f"https://api.github.com/repos/{repo}/releases/latest", timeout, headers=headers)
    if isinstance(data, dict) and data.get("tag_name"):
        return {
            "version": data["tag_name"],
            "publishedAt": data.get("published_at"),
            "transport": "github-rest-auth" if token else "github-rest-anon",
        }
    if err:
        errors.append(err)

    # 3. Web redirect fallback (no API rate limit)
    tag, err = github_latest_release_via_redirect(repo, timeout)
    if tag:
        return {"version": tag, "publishedAt": None, "transport": "github-redirect"}
    if err:
        errors.append(err)

    # 4. git ls-remote fallback (no API rate limit)
    tag, err = git_latest_stable_tag(repo, timeout)
    if tag:
        return {"version": tag, "publishedAt": None, "transport": "git-ls-remote"}
    if err:
        errors.append(err)

    return {"version": None, "error": "; ".join(errors)}


def fetch_npm_latest(pkg: str, timeout: float) -> dict:
    encoded = urllib.parse.quote(pkg, safe="@/")
    data, err = http_json(f"https://registry.npmjs.org/{encoded}/latest", timeout)
    if isinstance(data, dict) and data.get("version"):
        return {"version": data["version"], "transport": "npm-registry"}
    return {"version": None, "error": err or "unknown npm error"}


def probe_siyuan_instance(base_url: str, token: str | None, timeout: float) -> dict:
    url = base_url.rstrip("/") + "/api/system/version"
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Token {token}"
    data, err = http_json(url, timeout, headers=headers, method="POST", body=b"{}")
    if isinstance(data, dict) and data.get("code") == 0 and isinstance(data.get("data"), str):
        return {"url": base_url, "version": data["data"], "ok": True}
    return {"url": base_url, "version": None, "ok": False, "error": err or f"unexpected payload: {data}"}


def inspect_project(project_dir: Path) -> dict:
    info: dict = {"path": str(project_dir), "pluginJson": None, "packageJson": None}
    plugin_json = project_dir / "plugin.json"
    if plugin_json.is_file():
        try:
            pj = json.loads(plugin_json.read_text(encoding="utf-8"))
            info["pluginJson"] = {
                "name": pj.get("name"),
                "version": pj.get("version"),
                "minAppVersion": pj.get("minAppVersion"),
                "hasKernels": bool(pj.get("kernels")),
                "settingsWindow": bool(pj.get("settingsWindow")),
                "hasPublish": bool(pj.get("publish")),
                "hasBootAppearances": bool(pj.get("bootAppearances")),
            }
        except (OSError, json.JSONDecodeError) as exc:
            info["pluginJsonError"] = str(exc)

    pkg_json = project_dir / "package.json"
    if pkg_json.is_file():
        try:
            pk = json.loads(pkg_json.read_text(encoding="utf-8"))
            deps = {}
            deps.update(pk.get("dependencies") or {})
            deps.update(pk.get("devDependencies") or {})
            info["packageJson"] = {
                "siyuanSdk": deps.get("siyuan"),
                "pluginKits": deps.get("@frostime/siyuan-plugin-kits"),
            }
        except (OSError, json.JSONDecodeError) as exc:
            info["packageJsonError"] = str(exc)

    installed_pkg = project_dir / "node_modules" / "siyuan" / "package.json"
    if installed_pkg.is_file():
        try:
            ip = json.loads(installed_pkg.read_text(encoding="utf-8"))
            info["installedSiyuanSdk"] = ip.get("version")
        except (OSError, json.JSONDecodeError):
            pass
    return info


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", default=None, help="Optional plugin project directory to inspect plugin.json and package.json.")
    parser.add_argument("--siyuan-url", default=os.environ.get("SIYUAN_API_URL"), help="Optional running SiYuan URL (e.g. http://127.0.0.1:6806) to query /api/system/version.")
    parser.add_argument("--token", default=os.environ.get("SIYUAN_API_TOKEN"), help="Optional SiYuan API token if the instance requires auth.")
    parser.add_argument("--check-ecosystem", action="store_true", help="Also check latest plugin-sample release, siyuan npm SDK, and @frostime/siyuan-plugin-kits.")
    parser.add_argument("--offline", action="store_true", help="Skip all network checks; only report local baseline and project inspection.")
    parser.add_argument("--no-gh", action="store_true", help="Skip gh CLI even if installed (forces REST/redirect/git fallbacks).")
    parser.add_argument("--timeout", type=float, default=8.0, help="Per-request timeout in seconds (default: 8).")
    parser.add_argument("--baseline-override", default=None, help="Override baseline SiYuan version for testing (e.g. v3.8.2).")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        baseline = load_baseline()
    except Exception as exc:
        print(f"error: failed to load baseline.json: {exc}", file=sys.stderr)
        return 2

    base_ver = args.baseline_override or baseline["siyuan"]["version"]
    snapshot_dir = SKILL_ROOT / baseline.get("snapshot", {}).get("path", "assets/siyuan-source")

    report: dict = {
        "skillRoot": str(SKILL_ROOT),
        "baseline": {
            "syncedAt": baseline.get("syncedAt"),
            "siyuan": base_ver,
            "siyuanCommit": baseline["siyuan"].get("commit"),
            "petal": baseline["petal"].get("version"),
            "siyuanNpm": baseline["petal"].get("npmVersion"),
            "pluginSample": baseline["pluginSample"].get("release"),
            "pluginKits": baseline["pluginKits"].get("npmVersion"),
            "snapshotPresent": snapshot_dir.is_dir(),
        },
        "upstream": {},
        "reasons": [],
        "warnings": [],
        "nextSteps": [],
    }

    stale = False
    degraded = False

    if args.project:
        proj = inspect_project(Path(args.project).resolve())
        report["project"] = proj
        pj = proj.get("pluginJson") or {}
        min_app = pj.get("minAppVersion")
        if min_app:
            cmp_min = compare_semver(min_app, base_ver)
            if cmp_min is not None and cmp_min > 0:
                stale = True
                report["reasons"].append(
                    f"Target plugin.json minAppVersion ({min_app}) is newer than skill baseline ({base_ver})."
                )
        installed_sdk = proj.get("installedSiyuanSdk")
        if installed_sdk:
            cmp_sdk = compare_semver(installed_sdk, baseline["petal"].get("npmVersion"))
            if cmp_sdk is not None and cmp_sdk > 0:
                stale = True
                report["reasons"].append(
                    f"Project installed siyuan SDK ({installed_sdk}) is newer than skill baseline ({baseline['petal'].get('npmVersion')})."
                )

    if args.siyuan_url and not args.offline:
        inst = probe_siyuan_instance(args.siyuan_url, args.token, args.timeout)
        report["runningSiYuan"] = inst
        if inst["ok"]:
            cmp_inst = compare_semver(inst["version"], base_ver)
            if cmp_inst is not None and cmp_inst > 0:
                stale = True
                report["reasons"].append(
                    f"Running SiYuan instance (v{inst['version']}) is newer than skill baseline ({base_ver})."
                )
        else:
            report["warnings"].append(f"Could not query running SiYuan at {args.siyuan_url}: {inst['error']}")

    if args.offline:
        degraded = True
        report["warnings"].append("Offline mode enabled: skipped upstream GitHub/npm checks.")
    else:
        sy = fetch_github_latest_release(baseline["siyuan"]["repo"], args.timeout, args.no_gh)
        report["upstream"]["siyuan"] = sy
        if sy.get("version"):
            cmp_up = compare_semver(sy["version"], base_ver)
            if cmp_up is not None and cmp_up > 0:
                stale = True
                report["reasons"].append(
                    f"Upstream SiYuan latest release ({sy['version']}) is newer than skill baseline ({base_ver})."
                )
                report["upstream"]["compareUrl"] = (
                    f"https://github.com/{baseline['siyuan']['repo']}/compare/{base_ver}...{sy['version']}"
                )
        else:
            degraded = True
            report["warnings"].append(f"Upstream SiYuan check failed: {sy.get('error')}")

        if args.check_ecosystem:
            ps = fetch_github_latest_release(baseline["pluginSample"]["repo"], args.timeout, args.no_gh)
            report["upstream"]["pluginSample"] = ps
            if ps.get("version"):
                cmp_ps = compare_semver(ps["version"], baseline["pluginSample"].get("release"))
                if cmp_ps is not None and cmp_ps > 0:
                    stale = True
                    report["reasons"].append(
                        f"Upstream plugin-sample ({ps['version']}) is newer than baseline ({baseline['pluginSample'].get('release')})."
                    )
            else:
                report["warnings"].append(f"plugin-sample check failed: {ps.get('error')}")

            npm_sy = fetch_npm_latest("siyuan", args.timeout)
            report["upstream"]["siyuanNpm"] = npm_sy
            if npm_sy.get("version"):
                cmp_npm = compare_semver(npm_sy["version"], baseline["petal"].get("npmVersion"))
                if cmp_npm is not None and cmp_npm > 0:
                    stale = True
                    report["reasons"].append(
                        f"npm package 'siyuan' ({npm_sy['version']}) is newer than baseline ({baseline['petal'].get('npmVersion')})."
                    )
            else:
                report["warnings"].append(f"npm siyuan check failed: {npm_sy.get('error')}")

            npm_kits = fetch_npm_latest(baseline["pluginKits"]["npmPackage"], args.timeout)
            report["upstream"]["pluginKits"] = npm_kits
            if npm_kits.get("version"):
                cmp_kits = compare_semver(npm_kits["version"], baseline["pluginKits"].get("npmVersion"))
                if cmp_kits is not None and cmp_kits > 0:
                    report["warnings"].append(
                        f"@frostime/siyuan-plugin-kits ({npm_kits['version']}) is newer than baseline ({baseline['pluginKits'].get('npmVersion')})."
                    )

    if stale:
        status = "stale"
        exit_code = 1
        target_tag = (report["upstream"].get("siyuan") or {}).get("version") or "latest"
        report["nextSteps"] = [
            f"Inspect plugin-relevant release notes: python3 scripts/fetch-upstream.py releases --since {base_ver} --plugin-only",
            f"List changed plugin/kernel/bazaar files: python3 scripts/fetch-upstream.py compare --base {base_ver} --head {target_tag}",
            "Verify exact signatures against the project's installed node_modules/siyuan or fetch live files via: python3 scripts/fetch-upstream.py file <path>",
            f"To refresh this skill's local snapshot (when authorized): python3 scripts/sync-snapshot.py --ref {target_tag}",
        ]
    elif degraded:
        status = "degraded"
        exit_code = 2
        report["nextSteps"] = [
            "Network/GitHub check was skipped or unavailable. Fall back to local verification:",
            "1. Inspect the target project's installed node_modules/siyuan/siyuan.d.ts and kernel.d.ts.",
            "2. Query a local/LAN SiYuan instance if explicitly authorized: --siyuan-url http://127.0.0.1:6806",
            "3. Search this skill's bundled snapshot: python3 scripts/search-siyuan-source.py <symbol>",
            "4. Note in your output that upstream freshness could not be verified online.",
        ]
    else:
        status = "fresh"
        exit_code = 0
        report["nextSteps"] = [
            "Skill baseline matches latest upstream SiYuan; bundled snapshot and references are current.",
        ]

    report["status"] = status

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"Status: {status.upper()}")
        print(
            f"Baseline: SiYuan {base_ver} (synced {report['baseline']['syncedAt']}) | "
            f"siyuan npm {report['baseline']['siyuanNpm']} | plugin-sample {report['baseline']['pluginSample']}"
        )
        up_sy = report["upstream"].get("siyuan")
        if up_sy and up_sy.get("version"):
            print(f"Upstream: SiYuan {up_sy['version']} (via {up_sy['transport']})")
        if "runningSiYuan" in report and report["runningSiYuan"].get("ok"):
            print(f"Running SiYuan: v{report['runningSiYuan']['version']} ({report['runningSiYuan']['url']})")
        if "project" in report:
            pj = report["project"].get("pluginJson") or {}
            pk = report["project"].get("packageJson") or {}
            print(
                f"Project: minAppVersion={pj.get('minAppVersion') or 'unset'} | "
                f"package.json siyuan={pk.get('siyuanSdk') or 'unset'} | "
                f"installed={report['project'].get('installedSiyuanSdk') or 'not installed'}"
            )
        for r in report["reasons"]:
            print(f"  [!] {r}")
        for w in report["warnings"]:
            print(f"  [warn] {w}")
        if report["nextSteps"]:
            print("Next steps:")
            for step in report["nextSteps"]:
                print(f"  - {step}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
