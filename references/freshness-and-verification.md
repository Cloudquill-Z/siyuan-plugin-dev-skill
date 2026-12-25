# Freshness Checking, Unattended Auto-Update & Live Verification

SiYuan releases frequently (often every 1–3 weeks). This skill stays accurate in **two complementary ways**:

1. **Unattended scheduled auto-update (`scripts/auto-update.py`)**: keeps `assets/siyuan-source/`, `baseline.json`, deterministic [api-inventory.generated.md](api-inventory.generated.md), [upstream-delta.generated.md](upstream-delta.generated.md), and baseline banners updated automatically with **zero LLM tokens** when nothing changed, and only flags an optional LLM prose-polish pass when real API/rule changes land.
2. **On-demand freshness check (`scripts/check-freshness.py`, optional)**: normal plugin work uses the daily auto-synced local snapshot and references directly with no pre-use network check; run it only when a target project's `minAppVersion` exceeds the local baseline or the user explicitly asks to check the latest release right now.

## Source-Of-Truth Priority

When sources disagree, trust them in this order:

1. **Target runtime & installed SDK**: target `plugin.json.minAppVersion`, authorized `/api/system/version`, and `<project>/node_modules/siyuan` (`siyuan.d.ts`, `kernel.d.ts`). Note: TypeScript declarations alone do not prove runtime support on older `minAppVersion`.
2. **Official upstream repositories at target tag**: `siyuan-note/siyuan`, `siyuan-note/petal`, `siyuan-note/plugin-sample`, `siyuan-note/bazaar`.
3. **Auto-synced local snapshot & inventory**: `assets/siyuan-source/` and [api-inventory.generated.md](api-inventory.generated.md) (pinned to [../baseline.json](../baseline.json)).
4. **Curated prose guides**: `references/*.md`.
5. **Community supplements**: `@frostime/siyuan-plugin-kits`, community blogs.

## Mode A: Unattended Auto-Update Pipeline (`scripts/auto-update.py`)

Designed for cron or Orca Automations. Pure Python 3 stdlib, cwd-independent, exclusive file lock (`.git/siyuan-auto-update.lock`), refuses dirty worktrees, stages & self-validates before swapping, rolls back automatically on failure.

```bash
# Fast read-only preflight (no git lock, no file writes)
python3 scripts/auto-update.py --check-only

# Full unattended update with local git commit (default: does NOT push)
python3 scripts/auto-update.py

# Full unattended update + push to both `origin` (Gitea) and `github` independently
python3 scripts/auto-update.py --push --remotes origin,github

# Machine-readable JSON output
python3 scripts/auto-update.py --json

# After an optional LLM prose-review pass edits SKILL.md / references/*.md:
python3 scripts/auto-update.py --mark-reviewed --push
```

### Exit Code Contract

| Exit code | Status | Automation action |
| --- | --- | --- |
| `0` | `NO_UPDATE` (or `REVIEWED`) | Nothing changed (or review completed); stop immediately with 0 LLM usage. |
| `10` | `UPDATED` / `UPDATE_AVAILABLE` | Deterministic sync + API inventory + self-check + commit (+ push if `--push`) succeeded; no prose review needed. |
| `11` | `UPDATED_NEEDS_LLM_REVIEW` | Deterministic sync + commit (+ push if `--push`) succeeded AND [upstream-delta.generated.md](upstream-delta.generated.md) contains semantic/API/rule changes; optionally wake an LLM to polish prose references and finish with `python3 scripts/auto-update.py --mark-reviewed --push`. |
| `2` | `FAILED` / `DEGRADED` / `LOCKED` / `DIRTY_WORKTREE` / `PUSH_FAILED` | Report error; repo stays intact on update failure, and `--push` reports each remote independently. |

### What Updates Automatically (0 LLM) vs What Uses LLM Review

- **Automatic (deterministic Python)**:
  - `assets/siyuan-source/` (curated SiYuan source + official built-in skill + Petal `.d.ts` + official `plugin-sample` examples)
  - `baseline.json` (all 6 upstream versions/commits/hashes)
  - `references/api-inventory.generated.md` (exact `API.ts` exports, `Plugin` public methods, `TEventBus` events, `plugin.json` fields, kernel sandbox globals, and kernel plugin routes)
  - `references/upstream-delta.generated.md` (changed sources, deterministic added/removed API diff, filtered plugin release notes)
  - `<!-- AUTO-BASELINE:START/END -->` blocks in `SKILL.md`, `README.md`, and `references/source-map.md`
- **Optional LLM prose review (only on exit code `11`)**:
  - Read `references/upstream-delta.generated.md` and update only the affected prose rules/tables in `SKILL.md` / `references/*.md` (e.g. new `minAppVersion` entries, breaking renames, new bazaar policies), then run `python3 scripts/auto-update.py --mark-reviewed --push`.

## Mode B: Optional On-Demand Freshness Check (`scripts/check-freshness.py`)

Skip this for normal plugin tasks (daily auto-update keeps the baseline current). Run it only when the target project's `minAppVersion` is newer than local `baseline.json` or the user asks to verify the latest release immediately:

```bash
python3 scripts/check-freshness.py --project /path/to/plugin-repo
python3 scripts/check-freshness.py --siyuan-url http://127.0.0.1:6806  # only when explicitly authorized
```

- Exit `0` (`FRESH`): proceed with `references/api-inventory.generated.md` and topic references.
- Exit `1` (`STALE`): inspect live changes with `scripts/fetch-upstream.py`:
  ```bash
  python3 scripts/fetch-upstream.py releases --since v3.9.1 --plugin-only
  python3 scripts/fetch-upstream.py compare --repo petal --base v1.3.0 --head v1.3.1
  python3 scripts/fetch-upstream.py file app/src/plugin/API.ts --repo siyuan --ref v3.9.2 --start-line 1 --end-line 120
  ```
  If the skill directory is writable and clean, you may also run `python3 scripts/auto-update.py` (without `--push`) to refresh local snapshot & inventory in place.
- Exit `2` (`DEGRADED` / offline): fall back to `<project>/node_modules/siyuan`, `references/api-inventory.generated.md`, and `scripts/search-siyuan-source.py`, and note that online verification was unavailable.

## Network Resilience (Rate Limits, Slow GitHub, Offline)

- **Zero-API-quota fallbacks**: `auto-update.py` and `check-freshness.py` degrade from `gh api` -> GitHub REST (`GITHUB_TOKEN`/`GH_TOKEN`) -> `/releases/latest` HTTP redirect -> `git ls-remote` + raw `bazaar/README.md` SHA-256.
- **China / restricted networks**: set `SIYUAN_GIT_MIRROR` (`--git-mirror`) for git clones/ls-remote and `SIYUAN_RAW_MIRROR` (`--raw-mirror`) for raw file fetches; tune `--timeout` / `--git-timeout`.
- **Self-validation**: run `python3 scripts/generate-docs.py --check` at any time to verify snapshot anchors, markdown/script links, Python compilation, and search smoke tests.
