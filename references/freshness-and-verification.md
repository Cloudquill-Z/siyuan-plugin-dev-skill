# Freshness Checking And Live Upstream Verification

SiYuan releases frequently (often every 1–3 weeks) and changes plugin APIs, manifest fields, kernel sandbox capabilities, and bazaar rules quickly. Use this guide to verify whether the skill's static docs and local snapshot are current for your target SiYuan version, and how to fetch authoritative upstream facts when they are not.

## Source-Of-Truth Priority

When sources disagree, follow this order (highest authority first):

1. **Target runtime & installed SDK**: the user's actual target SiYuan version (e.g. `plugin.json.minAppVersion` or an authorized `/api/system/version` check) and the project's installed `node_modules/siyuan` (`siyuan.d.ts`, `kernel.d.ts`). Note: TypeScript declarations alone do not prove runtime availability on older `minAppVersion`.
2. **Official upstream repositories at the target tag**:
   - Runtime implementation: `siyuan-note/siyuan` (`app/src/plugin/`, `kernel/plugin/`, `kernel/bazaar/`, `docs/`)
   - Type declarations & changelog: `siyuan-note/petal` (`siyuan.d.ts`, `kernel.d.ts`, `CHANGELOG.md`)
   - Official samples & agent guidance: `siyuan-note/plugin-sample` (`src/index.ts`, `plugin.json`, `README.md`, `AGENTS.md`) and `siyuan-note/plugin-sample-vite-svelte`
   - Marketplace rules: `siyuan-note/bazaar` (`README.md`, `deprecated.json`, `.github/workflows/`)
3. **Bundled curated snapshot**: `assets/siyuan-source/` pinned to `baseline.json` (fast, zero-network, offline-safe).
4. **This skill's `references/*.md` summaries**: curated guidance for rapid orientation.
5. **Community guides and helper libraries** (`@frostime/siyuan-plugin-kits`, leolee guide): supplements only.

## Step 1: Check Baseline Freshness

Run `scripts/check-freshness.py` (all paths resolve relative to the skill directory):

```bash
# Quick upstream check against baseline.json
python3 scripts/check-freshness.py

# Include target plugin project inspection (plugin.json minAppVersion + installed siyuan SDK)
python3 scripts/check-freshness.py --project /path/to/plugin-repo --check-ecosystem

# Optional: query a running SiYuan instance ONLY when explicitly provided/authorized
python3 scripts/check-freshness.py --siyuan-url http://127.0.0.1:6806

# Machine-readable JSON output
python3 scripts/check-freshness.py --json
```

Interpreting exit codes and status:

| Exit code | Status | Meaning & action |
| --- | --- | --- |
| `0` | `FRESH` | Upstream SiYuan matches `baseline.json` and covers target `minAppVersion`. Proceed with bundled snapshot & references. |
| `1` | `STALE` | Upstream SiYuan, `plugin.json.minAppVersion`, installed `siyuan` SDK, or running SiYuan is newer than `baseline.json`. Run Step 2 before writing code that relies on potentially changed APIs. |
| `2` | `DEGRADED` | Network/GitHub check was offline, timed out, or blocked. Follow the Offline / Degraded Fallback Playbook below. |

## Step 2: Inspect Live Upstream Changes (When `STALE` Or Touching Fast-Moving Areas)

Never dump whole upstream repos into context. Fetch only the narrow slice you need:

```bash
# 1. Read plugin-relevant release notes since the skill baseline (Upgrade notice, Abolishment, Development, API/plugin bullets)
python3 scripts/fetch-upstream.py releases --since v3.9.1 --plugin-only

# 2. See which plugin/kernel/bazaar/doc files actually changed between baseline and latest
python3 scripts/fetch-upstream.py compare --base v3.9.1 --head latest

# 3. Inspect a specific upstream file or line range at the target release tag
python3 scripts/fetch-upstream.py file app/src/plugin/API.ts --repo siyuan --ref v3.9.2 --start-line 1 --end-line 120
python3 scripts/fetch-upstream.py file siyuan.d.ts --repo petal --ref latest --start-line 1 --end-line 120
python3 scripts/fetch-upstream.py file plugin.json --repo plugin-sample --ref main
python3 scripts/fetch-upstream.py file README.md --repo bazaar --ref main --start-line 1 --end-line 100

# 4. Search upstream code online (requires `gh auth login` or GITHUB_TOKEN)
python3 scripts/fetch-upstream.py search "addTopBar" --repo siyuan --path-filter app/src/plugin
```

Also inspect these high-churn areas live whenever a task touches them and the baseline is behind:
- `plugin.json` / publish / settings window / bazaar rules -> `siyuan-note/plugin-sample/README.md`, `siyuan-note/bazaar/README.md`, `siyuan-note/siyuan/kernel/bazaar/package.go`
- Frontend API additions / renames / removals -> `siyuan-note/petal/CHANGELOG.md` and `siyuan-note/siyuan/app/src/plugin/API.ts` + `index.ts`
- Kernel sandbox APIs -> `siyuan-note/petal/kernel.d.ts` and `siyuan-note/siyuan/kernel/plugin/sandbox.go`

## Offline, Rate-Limit, And Slow-Network Fallbacks

The scripts are designed never to hang or crash:

- **GitHub API rate limit (60 req/hr anonymous)**: `check-freshness.py` automatically falls back from `gh api` -> `api.github.com` (with `GITHUB_TOKEN`/`GH_TOKEN` if set) -> `https://github.com/<repo>/releases/latest` HTTP redirect (zero API quota) -> `git ls-remote --tags` (zero API quota).
- **Slow GitHub / mainland China networks**: pass `--raw-mirror <prefix>` or set `SIYUAN_RAW_MIRROR` for `fetch-upstream.py file`, or lower/raise `--timeout`.
- **Completely offline or air-gapped**:
  1. Run `python3 scripts/check-freshness.py --offline --project <dir>` to compare local `minAppVersion` and installed `node_modules/siyuan` against `baseline.json`.
  2. Read `<project>/node_modules/siyuan/siyuan.d.ts` and `kernel.d.ts` directly for exact installed signatures.
  3. Search the bundled local snapshot with `python3 scripts/search-siyuan-source.py <symbol>`.
  4. If the user explicitly provides a local SiYuan installation or running kernel, check its `/api/system/version` (never touch a user's daily workspace without authorization).
  5. State explicitly in your report which baseline version was used and that upstream could not be verified online.

## Hybrid Snapshot Strategy (Why Both Local Snapshot And Live Tools Exist)

- **Curated local snapshot (`assets/siyuan-source/`, ~3 MiB)**: keeps only high-signal, non-test plugin/kernel/bazaar/UI-token/Petal `.d.ts` files. This guarantees fast offline search, zero token waste on test suites or unrelated editor internals, and small repository size.
- **Live upstream tools (`scripts/fetch-upstream.py`)**: cover everything outside the curated slice (such as deep Protyle internals) and any releases newer than `baseline.json`.
- **Atomic refresh (`scripts/sync-snapshot.py`)**: when a maintainer (or an authorized agent updating this skill) wants to bump the skill to a newer SiYuan release:

```bash
# Preview the sync plan without touching files
python3 scripts/sync-snapshot.py --ref v3.9.2 --petal-ref v1.3.2 --dry-run

# Atomically fetch via shallow sparse git (0 GitHub API quota), validate anchor files, swap assets/, update baseline.json
python3 scripts/sync-snapshot.py --ref v3.9.2 --petal-ref v1.3.2

# Or refresh from an already-cloned local SiYuan directory
python3 scripts/sync-snapshot.py --local-siyuan /path/to/siyuan --ref v3.9.2 --petal-ref v1.3.2
```

After syncing the snapshot, review `fetch-upstream.py releases --since <old> --plugin-only` and update the affected `references/*.md` files and `SKILL.md` so documentation and snapshot stay aligned.
