#!/usr/bin/env python3
"""Refresh the curated local SiYuan, Petal, and official plugin-sample snapshot under assets/siyuan-source/ and update baseline.json.

Uses git shallow sparse-checkout (zero GitHub REST API quota) or an existing local checkout
(--local-siyuan / --local-petal-dir / --local-sample-dir). Stages into a temporary directory and
validates required anchor files before swapping, so a failed or interrupted sync never corrupts
the existing snapshot.
"""

from __future__ import annotations

import argparse
from datetime import date
import fnmatch
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


SKILL_ROOT = Path(__file__).resolve().parent.parent
BASELINE_PATH = SKILL_ROOT / "baseline.json"
REQUIRED_ANCHORS = (
    "app/src/plugin/index.ts",
    "app/src/plugin/API.ts",
    "kernel/plugin/plugin.go",
    "kernel/bazaar/package.go",
)


def load_baseline() -> dict:
    return json.loads(BASELINE_PATH.read_text(encoding="utf-8"))


def should_exclude(rel_posix: str, name: str, patterns: list[str]) -> bool:
    for pat in patterns:
        if fnmatch.fnmatch(name, pat) or fnmatch.fnmatch(rel_posix, pat):
            return True
    return False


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


def sparse_checkout_repo(repo: str, ref: str, paths: list[str], dest: Path, timeout: float, git_mirror: str | None = None) -> tuple[bool, str]:
    base = f"https://github.com/{repo}.git"
    if git_mirror:
        m = git_mirror.rstrip("/")
        url = f"{m}/{repo}.git" if m.endswith("github.com") else f"{m}/{base}"
    else:
        url = base
    ok, msg = run_git(
        ["clone", "--depth", "1", "--branch", ref, "--filter=blob:none", "--no-checkout", url, str(dest)],
        cwd=None,
        timeout=timeout,
    )
    if not ok:
        return False, f"clone failed for {repo}@{ref}: {msg}"
    sparse_args = ["sparse-checkout", "set", "--no-cone"] + [f"/{p.lstrip('/')}" for p in paths]
    ok, msg = run_git(sparse_args, cwd=dest, timeout=timeout)
    if not ok:
        return False, f"sparse-checkout failed for {repo}: {msg}"
    ok, msg = run_git(["checkout", "--quiet"], cwd=dest, timeout=timeout)
    if not ok:
        return False, f"checkout failed for {repo}: {msg}"
    ok, sha = run_git(["rev-parse", "HEAD"], cwd=dest, timeout=15)
    return True, sha if ok else ""


def copy_curated(src_root: Path, dst_root: Path, paths: list[str], excludes: list[str]) -> tuple[int, int, list[str]]:
    copied_files = 0
    copied_bytes = 0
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
            copied_files += 1
            copied_bytes += src.stat().st_size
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
                copied_files += 1
                copied_bytes += f.stat().st_size
    return copied_files, copied_bytes, missing


def sync_companion_files(
    label: str,
    repo: str,
    ref: str,
    files: list[str],
    local_dir: str | None,
    stage_subdir: Path,
    existing_subdir: Path,
    tmp_clone: Path,
    timeout: float,
    git_mirror: str | None = None,
) -> tuple[int, int, str]:
    """Sync a small set of official companion files (e.g. petal .d.ts or plugin-sample examples)."""
    copied = 0
    total_bytes = 0
    sha = ""
    stage_subdir.mkdir(parents=True, exist_ok=True)

    if local_dir:
        src_root = Path(local_dir).resolve()
        ok, s = run_git(["rev-parse", "HEAD"], cwd=src_root, timeout=10)
        if ok and s:
            sha = s
    else:
        ok, res = sparse_checkout_repo(repo, ref, files, tmp_clone, timeout, git_mirror)
        if not ok:
            print(f"warn: {label} sync failed ({res}); keeping existing files if present.", file=sys.stderr)
            if existing_subdir.is_dir():
                shutil.copytree(existing_subdir, stage_subdir, dirs_exist_ok=True)
            return 0, 0, ""
        sha = res
        src_root = tmp_clone

    for rel in files:
        cand = src_root / rel
        if not cand.is_file():
            print(f"warn: {label} file missing: {rel}", file=sys.stderr)
            continue
        dst = stage_subdir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(cand, dst)
        copied += 1
        total_bytes += cand.stat().st_size
    return copied, total_bytes, sha


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ref", default=None, help="SiYuan git tag/branch to sync (defaults to baseline.json version).")
    parser.add_argument("--petal-ref", default=None, help="Petal git tag/branch to sync (defaults to baseline.json petal.version).")
    parser.add_argument("--sample-ref", default="main", help="plugin-sample git branch/tag to sync (default: main).")
    parser.add_argument("--local-siyuan", default=None, help="Use an existing local SiYuan checkout instead of cloning from GitHub.")
    parser.add_argument("--local-petal-dir", default=None, help="Use an existing local directory containing petal files.")
    parser.add_argument("--local-sample-dir", default=None, help="Use an existing local directory containing plugin-sample files.")
    parser.add_argument("--skip-petal", action="store_true", help="Skip syncing petal .d.ts files.")
    parser.add_argument("--skip-sample", action="store_true", help="Skip syncing official plugin-sample examples.")
    parser.add_argument("--timeout", type=float, default=90.0, help="Git operation timeout in seconds (default: 90).")
    parser.add_argument("--git-mirror", default=os.environ.get("SIYUAN_GIT_MIRROR"), help="Optional mirror prefix for github.com clones.")
    parser.add_argument("--dry-run", action="store_true", help="Print plan without modifying assets/ or baseline.json.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not BASELINE_PATH.is_file():
        print(f"error: baseline.json not found at {BASELINE_PATH}", file=sys.stderr)
        return 2

    baseline = load_baseline()
    snap_cfg = baseline["snapshot"]
    siyuan_repo = baseline["siyuan"]["repo"]
    siyuan_ref = args.ref or baseline["siyuan"]["version"]
    petal_repo = baseline["petal"]["repo"]
    petal_ref = args.petal_ref or baseline["petal"]["version"]
    sample_repo = baseline["pluginSample"]["repo"]
    sample_ref = args.sample_ref
    target_dir = (SKILL_ROOT / snap_cfg["path"]).resolve()

    if args.dry_run:
        print("Dry run:")
        print(f"  Skill root    : {SKILL_ROOT}")
        print(f"  Target dir    : {target_dir}")
        print(f"  SiYuan        : {args.local_siyuan or f'{siyuan_repo}@{siyuan_ref}'} ({len(snap_cfg['siyuanPaths'])} curated paths)")
        if not args.skip_petal:
            print(f"  Petal         : {args.local_petal_dir or f'{petal_repo}@{petal_ref}'} ({snap_cfg.get('petalFiles', [])})")
        if not args.skip_sample:
            print(f"  plugin-sample : {args.local_sample_dir or f'{sample_repo}@{sample_ref}'} ({snap_cfg.get('pluginSampleFiles', [])})")
        return 0

    tmp_root = Path(tempfile.mkdtemp(prefix="siyuan-skill-sync-"))
    try:
        stage_dir = tmp_root / "stage"
        stage_dir.mkdir(parents=True, exist_ok=True)

        # 1. Obtain SiYuan source (includes built-in official skill files)
        siyuan_sha = baseline["siyuan"].get("commit", "")
        if args.local_siyuan:
            siyuan_src = Path(args.local_siyuan).resolve()
            if not siyuan_src.is_dir():
                print(f"error: --local-siyuan not found: {siyuan_src}", file=sys.stderr)
                return 2
            ok, sha = run_git(["rev-parse", "HEAD"], cwd=siyuan_src, timeout=10)
            if ok and sha:
                siyuan_sha = sha
        else:
            siyuan_src = tmp_root / "siyuan-clone"
            ok, res = sparse_checkout_repo(siyuan_repo, siyuan_ref, snap_cfg["siyuanPaths"], siyuan_src, args.timeout, args.git_mirror)
            if not ok:
                print(f"error: {res}", file=sys.stderr)
                print("existing snapshot was NOT modified.", file=sys.stderr)
                return 2
            if res:
                siyuan_sha = res

        n_files, n_bytes, missing = copy_curated(
            siyuan_src, stage_dir, snap_cfg["siyuanPaths"], snap_cfg.get("excludePatterns", [])
        )

        # Validate required anchors before touching target_dir
        missing_anchors = [a for a in REQUIRED_ANCHORS if not (stage_dir / a).is_file()]
        if missing_anchors:
            print(f"error: staged snapshot missing required anchor files: {missing_anchors}", file=sys.stderr)
            print("existing snapshot was NOT modified.", file=sys.stderr)
            return 2

        # 2. Obtain Petal .d.ts files
        petal_sha = baseline["petal"].get("commit", "")
        petal_files = snap_cfg.get("petalFiles") or []
        petal_copied = 0
        if not args.skip_petal and petal_files:
            c, b, sha = sync_companion_files(
                "petal",
                petal_repo,
                petal_ref,
                petal_files,
                args.local_petal_dir,
                stage_dir / "petal",
                target_dir / "petal",
                tmp_root / "petal-clone",
                args.timeout,
                args.git_mirror,
            )
            petal_copied = c
            n_files += c
            n_bytes += b
            if sha:
                petal_sha = sha

        # 3. Obtain official plugin-sample AGENTS.md & canonical examples
        sample_sha = baseline["pluginSample"].get("commit", "")
        sample_files = snap_cfg.get("pluginSampleFiles") or []
        sample_copied = 0
        if not args.skip_sample and sample_files:
            c, b, sha = sync_companion_files(
                "plugin-sample",
                sample_repo,
                sample_ref,
                sample_files,
                args.local_sample_dir,
                stage_dir / "plugin-sample",
                target_dir / "plugin-sample",
                tmp_root / "sample-clone",
                args.timeout,
                args.git_mirror,
            )
            sample_copied = c
            n_files += c
            n_bytes += b
            if sha:
                sample_sha = sha

        # 4. Atomic-ish swap into target_dir
        backup_dir = tmp_root / "backup"
        if target_dir.exists():
            shutil.move(str(target_dir), str(backup_dir))
        target_dir.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(stage_dir), str(target_dir))

        # 5. Update baseline.json
        baseline["syncedAt"] = date.today().isoformat()
        baseline["siyuan"]["version"] = siyuan_ref
        if siyuan_sha:
            baseline["siyuan"]["commit"] = siyuan_sha
        if not args.skip_petal:
            baseline["petal"]["version"] = petal_ref
            baseline["petal"]["npmVersion"] = petal_ref.lstrip("v")
            if petal_sha:
                baseline["petal"]["commit"] = petal_sha
        if not args.skip_sample and sample_sha:
            baseline["pluginSample"]["commit"] = sample_sha
        BASELINE_PATH.write_text(json.dumps(baseline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        print(
            f"Synced snapshot to {target_dir}: {n_files} files ({n_bytes / (1024 * 1024):.2f} MiB) | "
            f"SiYuan {siyuan_ref} ({siyuan_sha[:7]}) | Petal {petal_ref} ({petal_copied} files) | "
            f"plugin-sample@{sample_ref} ({sample_copied} files)"
        )
        if missing:
            print(f"warn: {len(missing)} configured paths not found in {siyuan_ref}: {missing}", file=sys.stderr)
        return 0
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
