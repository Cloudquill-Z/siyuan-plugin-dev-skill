#!/usr/bin/env python3
"""Deterministically generate auto-synced reference docs from assets/siyuan-source + baseline.json,
sync marker-bounded baseline blocks in SKILL.md / README.md / source-map.md, and validate skill integrity.

Pure Python 3 stdlib; resolves all paths relative to the skill directory.
Can be imported by scripts/auto-update.py or invoked standalone.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import py_compile
import re
import subprocess
import sys


SKILL_ROOT = Path(__file__).resolve().parent.parent
BASELINE_PATH = SKILL_ROOT / "baseline.json"

REQUIRED_ANCHORS = (
    "app/src/plugin/index.ts",
    "app/src/plugin/API.ts",
    "kernel/plugin/plugin.go",
    "kernel/bazaar/package.go",
    "petal/siyuan.d.ts",
    "petal/kernel.d.ts",
    "plugin-sample/AGENTS.md",
)


def read_text_safe(path: Path) -> str:
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def extract_api_exports(source_root: Path) -> list[str]:
    text = read_text_safe(source_root / "app/src/plugin/API.ts")
    m = re.search(r"(?:const createAPI = \(\) =>|export const API =)\s*\(?\{([\s\S]*?)\}\)?;", text)
    if not m:
        return []
    exports: list[str] = []
    for raw in m.group(1).splitlines():
        line = raw.strip()
        if not line or line.startswith("//"):
            continue
        key = line.split(":", 1)[0].rstrip(",").strip()
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            exports.append(key)
    return sorted(set(exports))


def extract_plugin_members(source_root: Path) -> list[str]:
    text = read_text_safe(source_root / "app/src/plugin/index.ts")
    m = re.search(r"export class Plugin\s*\{([\s\S]*)", text)
    body = m.group(1) if m else text
    members = re.findall(r"^\s+public\s+(?:async\s+)?(?:readonly\s+)?([A-Za-z_][A-Za-z0-9_]*)", body, re.M)
    return sorted(set(members))


def extract_event_bus(source_root: Path) -> list[str]:
    text = read_text_safe(source_root / "app/src/types/index.d.ts")
    lines = text.splitlines()
    block: list[str] = []
    in_union = False
    for line in lines:
        if line.startswith("type TEventBus"):
            in_union = True
        if in_union:
            if len(block) > 0 and (line.startswith("type ") or line.startswith("interface ") or not line.strip()):
                break
            block.append(line)
    events = re.findall(r'"([a-z0-9-]+)"', "\n".join(block))
    return sorted(set(events))


def extract_manifest_fields(source_root: Path) -> list[str]:
    text = read_text_safe(source_root / "kernel/bazaar/package.go")
    m = re.search(r"type Package struct\s*\{([\s\S]*?)\n\}", text)
    if not m:
        return []
    # Only include author-facing manifest fields before runtime-computed fields (PreferredFunding / Name)
    fields: list[str] = []
    for line in m.group(1).splitlines():
        if "PreferredFunding" in line:
            break
        jm = re.search(r'`json:"([a-zA-Z0-9_-]+)', line)
        if jm:
            name = jm.group(1)
            if name not in ("deprecated", "deprecatedReason", "choices"):
                fields.append(name)
    # Always include "name" and "publish" (validated in publish.go / plugin-sample)
    if "name" not in fields:
        fields.insert(0, "name")
    sample_pj = source_root / "plugin-sample/plugin.json"
    if sample_pj.is_file():
        try:
            pj = json.loads(sample_pj.read_text(encoding="utf-8"))
            for k in pj.keys():
                if k not in fields:
                    fields.append(k)
        except Exception:
            pass
    return fields


def extract_kernel_apis(source_root: Path) -> dict[str, list[str]]:
    kp = source_root / "kernel/plugin"
    namespaces: dict[str, list[str]] = {}
    if kp.is_dir():
        for go_file in sorted(kp.glob("api_*.go")):
            if go_file.name.endswith("_test.go"):
                continue
            txt = read_text_safe(go_file)
            ns_key = go_file.stem.replace("api_", "")
            keys = sorted(set(re.findall(r'\.Set\("([A-Za-z0-9_]+)"', txt)))
            if keys:
                namespaces[ns_key] = keys
    # Also extract Web API globals declared in petal/kernel.d.ts
    kdts = read_text_safe(source_root / "petal/kernel.d.ts")
    globals_found = sorted(set(re.findall(r"^\s+(?:const|var|function)\s+([A-Za-z_][A-Za-z0-9_]*)", kdts, re.M)))
    return {"namespaces": namespaces, "globals": globals_found}


def extract_plugin_routes(source_root: Path) -> list[str]:
    text = read_text_safe(source_root / "kernel/api/router.go")
    routes: list[str] = []
    for line in text.splitlines():
        if any(p in line for p in ("/api/petal/", "/api/plugin", "/ws/plugin", "/plugin/private")):
            m = re.search(r'\.(?:Handle|Any)\("([A-Z]+)",\s*"([^"]+)"|\.(Any)\("([^"]+)"', line)
            if m:
                if m.group(1) and m.group(2):
                    routes.append(f"{m.group(1)} {m.group(2)}")
                elif m.group(3) and m.group(4):
                    routes.append(f"ANY {m.group(4)}")
    return sorted(set(routes))


def extract_sample_meta(source_root: Path) -> dict:
    meta: dict = {}
    pj_path = source_root / "plugin-sample/plugin.json"
    if pj_path.is_file():
        try:
            pj = json.loads(pj_path.read_text(encoding="utf-8"))
            meta["version"] = pj.get("version")
            meta["minAppVersion"] = pj.get("minAppVersion")
            meta["settingsWindow"] = pj.get("settingsWindow")
            meta["hasPublish"] = "publish" in pj
        except Exception:
            pass
    pk_path = source_root / "plugin-sample/package.json"
    if pk_path.is_file():
        try:
            pk = json.loads(pk_path.read_text(encoding="utf-8"))
            meta["nodeEngine"] = (pk.get("engines") or {}).get("node")
            meta["packageManager"] = pk.get("packageManager")
            meta["siyuanSdk"] = (pk.get("devDependencies") or {}).get("siyuan")
        except Exception:
            pass
    return meta


def extract_inventory(source_root: Path) -> dict:
    return {
        "apiExports": extract_api_exports(source_root),
        "pluginMembers": extract_plugin_members(source_root),
        "eventBus": extract_event_bus(source_root),
        "manifestFields": extract_manifest_fields(source_root),
        "kernel": extract_kernel_apis(source_root),
        "pluginRoutes": extract_plugin_routes(source_root),
        "pluginSample": extract_sample_meta(source_root),
    }


def diff_inventories(old_inv: dict, new_inv: dict) -> dict:
    def _set_diff(old_list: list[str], new_list: list[str]) -> dict:
        o, n = set(old_list), set(new_list)
        return {"added": sorted(n - o), "removed": sorted(o - n)}

    diff = {
        "apiExports": _set_diff(old_inv.get("apiExports", []), new_inv.get("apiExports", [])),
        "pluginMembers": _set_diff(old_inv.get("pluginMembers", []), new_inv.get("pluginMembers", [])),
        "eventBus": _set_diff(old_inv.get("eventBus", []), new_inv.get("eventBus", [])),
        "manifestFields": _set_diff(old_inv.get("manifestFields", []), new_inv.get("manifestFields", [])),
        "kernelGlobals": _set_diff(
            (old_inv.get("kernel") or {}).get("globals", []),
            (new_inv.get("kernel") or {}).get("globals", []),
        ),
        "pluginRoutes": _set_diff(old_inv.get("pluginRoutes", []), new_inv.get("pluginRoutes", [])),
    }
    has_changes = any(v["added"] or v["removed"] for v in diff.values())
    diff["hasSurfaceChanges"] = has_changes
    return diff


def render_api_inventory_md(baseline: dict, inv: dict) -> str:
    sy = baseline["siyuan"]
    pt = baseline["petal"]
    ps = baseline["pluginSample"]
    bz = baseline["bazaar"]
    kits = baseline["pluginKits"]
    sample_meta = inv.get("pluginSample") or {}

    lines = [
        "# Auto-Generated SiYuan Plugin API Inventory",
        "",
        "<!-- AUTO-GENERATED by scripts/generate-docs.py — do not hand-edit; refreshed automatically by scripts/auto-update.py -->",
        "",
        "This file is deterministically extracted from the synced official SiYuan source snapshot, Petal `.d.ts`, and `plugin-sample` on every automated update (zero LLM required). Consult it first when verifying whether an export, `Plugin` method, `EventBus` event, `plugin.json` field, kernel sandbox global, or kernel plugin route exists at the current baseline.",
        "",
        "## Synced Baseline",
        "",
        f"- **Synced at**: `{baseline.get('syncedAt')}`",
        f"- **SiYuan**: `{sy['version']}` (`{sy['commit'][:7]}`, published `{(sy.get('publishedAt') or '')[:10]}`)",
        f"- **Petal (`siyuan` npm SDK)**: `{pt['version']}` / npm `{pt['npmVersion']}` (`{pt['commit'][:7]}`)",
        f"- **Official `plugin-sample`**: release `{ps['release']}` / `main` `{ps['commit'][:7]}` (sample `minAppVersion`: `{sample_meta.get('minAppVersion', '?')}`, Node `{sample_meta.get('nodeEngine', '?')}`, `{sample_meta.get('packageManager', '?')}`)",
        f"- **Bazaar rules (`README.md`)**: `{bz['commit'][:7]}` (`{(bz.get('commitDate') or '')[:10]}`)",
        f"- **`@frostime/siyuan-plugin-kits`**: npm `{kits['npmVersion']}`",
        "",
        f"## Frontend `siyuan` Module Exports (`app/src/plugin/API.ts`, {len(inv['apiExports'])} items)",
        "",
        ", ".join(f"`{x}`" for x in inv["apiExports"]),
        "",
        f"## `Plugin` Class Public Surface (`app/src/plugin/index.ts`, {len(inv['pluginMembers'])} items)",
        "",
        ", ".join(f"`{x}`" for x in inv["pluginMembers"]),
        "",
        f"## `TEventBus` Event Names (`app/src/types/index.d.ts`, {len(inv['eventBus'])} events)",
        "",
        ", ".join(f"`{x}`" for x in inv["eventBus"]),
        "",
        f"## `plugin.json` Author Manifest Fields (`kernel/bazaar/package.go` + `plugin-sample`, {len(inv['manifestFields'])} fields)",
        "",
        ", ".join(f"`{x}`" for x in inv["manifestFields"]),
        "",
        f"## Kernel Sandbox Globals (`petal/kernel.d.ts`, {len(inv['kernel']['globals'])} globals)",
        "",
        ", ".join(f"`{x}`" for x in inv["kernel"]["globals"]),
        "",
        f"## Kernel Plugin & Petal HTTP/WS Routes (`kernel/api/router.go`, {len(inv['pluginRoutes'])} routes)",
        "",
    ]
    for route in inv["pluginRoutes"]:
        lines.append(f"- `{route}`")
    lines.append("")
    return "\n".join(lines)


def render_upstream_delta_md(
    baseline: dict,
    changes: list[dict],
    inv_diff: dict | None,
    release_highlights: str,
    needs_prose_review: bool,
) -> str:
    review = baseline.get("review") or {}
    status = "PENDING_PROSE_REVIEW" if needs_prose_review else "UP_TO_DATE"
    lines = [
        "# Upstream Delta & Prose Review Handoff",
        "",
        "<!-- AUTO-GENERATED by scripts/auto-update.py -->",
        "",
        f"- **Status**: `{status}`",
        f"- **Last auto-update**: `{review.get('lastAutoUpdateAt', baseline.get('syncedAt'))}`",
        f"- **Last prose review**: `{review.get('lastReviewedAt', baseline.get('syncedAt'))}`",
        f"- **Current baseline**: SiYuan `{baseline['siyuan']['version']}` | Petal `{baseline['petal']['version']}` | plugin-sample `{baseline['pluginSample']['commit'][:7]}` | bazaar rules `{baseline['bazaar']['commit'][:7]}`",
        "",
    ]
    if not changes:
        lines.extend([
            "## Summary",
            "",
            "No unreviewed upstream changes. Local curated snapshot, `references/api-inventory.generated.md`, and prose references are aligned with `baseline.json`.",
            "",
        ])
        return "\n".join(lines)

    lines.extend(["## Changed Upstream Sources", ""])
    for ch in changes:
        lines.append(f"- **{ch['source']}**: `{ch['old']}` -> `{ch['new']}`")
    lines.append("")

    if inv_diff and inv_diff.get("hasSurfaceChanges"):
        lines.extend(["## Deterministic API Surface Diff", ""])
        for section in ("apiExports", "pluginMembers", "eventBus", "manifestFields", "kernelGlobals", "pluginRoutes"):
            sec = inv_diff.get(section) or {}
            added = sec.get("added") or []
            removed = sec.get("removed") or []
            if not added and not removed:
                continue
            lines.append(f"### `{section}`")
            if added:
                lines.append("- Added: " + ", ".join(f"`{x}`" for x in added))
            if removed:
                lines.append("- Removed: " + ", ".join(f"`{x}`" for x in removed))
            lines.append("")
    else:
        lines.extend([
            "## Deterministic API Surface Diff",
            "",
            "No exported frontend API, `Plugin` member, `TEventBus`, manifest field, kernel global, or plugin route additions/removals detected.",
            "",
        ])

    if release_highlights.strip():
        lines.extend([
            "## Filtered Upstream Release Highlights",
            "",
            release_highlights.strip(),
            "",
        ])

    if needs_prose_review:
        lines.extend([
            "## Next Step For Scheduled LLM Prose Review",
            "",
            "1. Review the changed sources, API surface diff, and release highlights above (plus `assets/siyuan-source/petal/` and `assets/siyuan-source/plugin-sample/`).",
            "2. Update only the affected prose sections in `SKILL.md` and `references/*.md` (keep `references/api-inventory.generated.md` untouched; it is script-generated).",
            "3. Run `python3 scripts/auto-update.py --mark-reviewed [--push]` to verify link/script integrity, clear `pendingProseReview`, commit, and optionally push.",
            "",
        ])
    return "\n".join(lines)


def replace_marker_block(text: str, marker: str, replacement: str) -> str:
    start_tag = f"<!-- {marker}:START -->"
    end_tag = f"<!-- {marker}:END -->"
    pattern = re.compile(re.escape(start_tag) + r"[\s\S]*?" + re.escape(end_tag))
    new_block = f"{start_tag}\n{replacement}\n{end_tag}"
    if not pattern.search(text):
        return text
    return pattern.sub(lambda _: new_block, text, count=1)


def sync_baseline_markers(skill_root: Path, baseline: dict) -> list[str]:
    sy = baseline["siyuan"]
    pt = baseline["petal"]
    ps = baseline["pluginSample"]
    vs = baseline["pluginSampleViteSvelte"]
    bz = baseline["bazaar"]
    kits = baseline["pluginKits"]
    synced = baseline.get("syncedAt", "")
    modified: list[str] = []

    skill_line = (
        f"Baseline metadata lives in [baseline.json](baseline.json) "
        f"(currently SiYuan **{sy['version']}**, `siyuan` SDK **{pt['npmVersion']}**, "
        f"`plugin-sample` **{ps['release']}**/`{ps['commit'][:7]}`, "
        f"`bazaar` rules `{bz['commit'][:7]}`, synced **{synced}**)."
    )
    readme_table = "\n".join([
        "| Component | Baseline | Date |",
        "| --- | --- | --- |",
        f"| `siyuan-note/siyuan` | **{sy['version']}** (`{sy['commit'][:7]}`) | {(sy.get('publishedAt') or synced)[:10]} |",
        f"| `siyuan-note/petal` (`siyuan` npm) | **{pt['version']}** (`{pt['npmVersion']}`, `{pt['commit'][:7]}`) | {synced} |",
        f"| `siyuan-note/plugin-sample` | **{ps['release']}** + `main` (`{ps['commit'][:7]}`, incl. `AGENTS.md`) | {(ps.get('commitDate') or synced)[:10]} |",
        f"| `siyuan-note/plugin-sample-vite-svelte` | **{vs['release']}** + `main` (`{vs['commit'][:7]}`, incl. `AGENTS.md`) | {(vs.get('commitDate') or synced)[:10]} |",
        f"| `siyuan-note/bazaar` (`README.md`) | `{bz['commit'][:7]}` | {(bz.get('commitDate') or synced)[:10]} |",
        f"| `@frostime/siyuan-plugin-kits` | **{kits['npmVersion']}** | {synced} |",
    ])
    source_map_block = "\n".join([
        f"- `siyuan-note/siyuan` **{sy['version']}** (`{sy['commit'][:7]}`, {(sy.get('publishedAt') or synced)[:10]}) — including SiYuan's official built-in plugin skill (`kernel/util/builtin_skills/siyuan-plugin-development/`)",
        f"- `siyuan-note/petal` **{pt['version']}** (`{pt['commit'][:7]}`, `siyuan` npm `{pt['npmVersion']}`)",
        f"- `siyuan-note/plugin-sample` `main` (`{ps['commit'][:7]}`, {(ps.get('commitDate') or synced)[:10]}) — official `AGENTS.md`, `plugin.json`, `package.json`, `src/index.ts`, `src/kernel.ts`",
    ])

    targets = [
        (skill_root / "SKILL.md", "AUTO-BASELINE", skill_line),
        (skill_root / "README.md", "AUTO-BASELINE", readme_table),
        (skill_root / "references/source-map.md", "AUTO-BASELINE", source_map_block),
    ]
    for path, marker, block in targets:
        if not path.is_file():
            continue
        old = path.read_text(encoding="utf-8")
        new = replace_marker_block(old, marker, block)
        if new != old:
            path.write_text(new, encoding="utf-8")
            modified.append(str(path.relative_to(skill_root)))
    return modified


def validate_skill_tree(skill_root: Path, source_root: Path, staged_docs: dict[Path, str] | None = None) -> list[str]:
    """Validate anchors, local markdown links, script syntax, and search smoke test. Returns list of errors."""
    errors: list[str] = []

    # 1. Required source snapshot anchors
    for anchor in REQUIRED_ANCHORS:
        if not (source_root / anchor).is_file():
            errors.append(f"missing required snapshot anchor: {anchor}")

    # 2. Local markdown links & scripts/*.py references
    staged_map = {p.resolve(): txt for p, txt in (staged_docs or {}).items()}
    md_files = [skill_root / "SKILL.md", skill_root / "README.md", *sorted((skill_root / "references").glob("*.md"))]
    # Include any newly staged markdown files not yet on disk
    for p in staged_map:
        if p.suffix == ".md" and p not in [m.resolve() for m in md_files]:
            md_files.append(p)

    for md in md_files:
        rmd = md.resolve()
        if rmd in staged_map:
            text = staged_map[rmd]
        elif md.is_file():
            text = md.read_text(encoding="utf-8")
        else:
            continue
        for m in re.finditer(r"\[[^\]]+\]\(([^)]+)\)", text):
            target = m.group(1).split("#")[0].strip()
            if not target or target.startswith(("http://", "https://", "mailto:")):
                continue
            resolved = (md.parent / target).resolve()
            if not resolved.exists() and resolved not in staged_map:
                errors.append(f"broken link in {md.name}: {target}")
        for m in re.finditer(r"scripts/[a-zA-Z0-9_.-]+\.py", text):
            sp = (skill_root / m.group(0)).resolve()
            if not sp.is_file() and sp not in staged_map:
                errors.append(f"broken script ref in {md.name}: {m.group(0)}")

    # 3. Compile-check all Python scripts without writing __pycache__ inside repo
    scripts_dir = skill_root / "scripts"
    if scripts_dir.is_dir():
        for py in sorted(scripts_dir.glob("*.py")):
            try:
                py_compile.compile(str(py), cfile="/tmp/.siyuan-skill-pycheck.pyc", doraise=True)
            except py_compile.PyCompileError as exc:
                errors.append(f"python syntax error in {py.name}: {exc}")
        Path("/tmp/.siyuan-skill-pycheck.pyc").unlink(missing_ok=True)

    # 4. Smoke test search-siyuan-source.py against source_root
    search_script = skill_root / "scripts/search-siyuan-source.py"
    if search_script.is_file() and source_root.is_dir():
        proc = subprocess.run(
            [sys.executable, "-B", str(search_script), "addTopBar", "--root", str(source_root), "--limit", "1"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if proc.returncode != 0:
            errors.append(f"search-siyuan-source.py smoke test failed: {(proc.stderr or proc.stdout).strip()[:160]}")

    return errors


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Run integrity validation only (do not write files).")
    parser.add_argument("--source-root", default=None, help="Override source root (defaults to assets/siyuan-source).")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    source_root = Path(args.source_root).resolve() if args.source_root else (SKILL_ROOT / baseline["snapshot"]["path"]).resolve()

    if args.check:
        errs = validate_skill_tree(SKILL_ROOT, source_root)
        if errs:
            for e in errs:
                print(f"error: {e}", file=sys.stderr)
            return 1
        print("OK: all anchors, links, scripts, and smoke tests passed.")
        return 0

    inv = extract_inventory(source_root)
    inv_md = render_api_inventory_md(baseline, inv)
    inv_path = SKILL_ROOT / "references/api-inventory.generated.md"
    inv_path.write_text(inv_md, encoding="utf-8")

    delta_path = SKILL_ROOT / "references/upstream-delta.generated.md"
    if not delta_path.exists():
        delta_path.write_text(
            render_upstream_delta_md(baseline, [], None, "", bool((baseline.get("review") or {}).get("pendingProseReview"))),
            encoding="utf-8",
        )

    modified = sync_baseline_markers(SKILL_ROOT, baseline)
    errs = validate_skill_tree(SKILL_ROOT, source_root)
    if errs:
        for e in errs:
            print(f"error: {e}", file=sys.stderr)
        return 1
    print(
        f"Generated {inv_path.relative_to(SKILL_ROOT)} "
        f"({len(inv['apiExports'])} API exports, {len(inv['pluginMembers'])} Plugin members, "
        f"{len(inv['eventBus'])} events, {len(inv['pluginRoutes'])} routes); "
        f"synced markers in {modified or 'none (already current)'}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
