# siyuan-plugin-dev

An [Agent Skills](https://agentskills.io)-compatible skill for developing [SiYuan Note](https://github.com/siyuan-note/siyuan) plugins, with built-in upstream freshness checking and live verification tools to stay accurate as SiYuan evolves.

## Verified Baseline

Machine-readable baseline metadata is stored in [`baseline.json`](baseline.json):

| Component | Baseline | Date |
| --- | --- | --- |
| `siyuan-note/siyuan` | **v3.9.1** (`44355b2`) | 2026-12-24 |
| `siyuan-note/petal` (`siyuan` npm) | **v1.3.1** (`1.3.1`, `984b1b3`) | 2026-12-25 |
| `siyuan-note/plugin-sample` | **v0.5.2** + `main` (`6b9b46d`, incl. `AGENTS.md`) | 2026-12-20 |
| `siyuan-note/plugin-sample-vite-svelte` | **v0.5.0** + `main` (`1f5f90a`, incl. `AGENTS.md`) | 2026-12-21 |
| `siyuan-note/bazaar` | `main` (`09d3620`) | 2026-12-25 |
| `@frostime/siyuan-plugin-kits` | **1.8.0** | 2026-12-09 |

## What It Covers

- **Reusing official upstream assets (no reinventing the wheel)**: bundles verbatim official examples and agent instructions directly from `siyuan-note/plugin-sample` (`AGENTS.md`, `src/index.ts`, `src/kernel.ts`, `plugin.json`) and SiYuan's built-in plugin skill (`kernel/util/builtin_skills/siyuan-plugin-development/`, incl. `references/verification.md`) alongside `petal` `.d.ts` declarations — synced automatically by `scripts/sync-snapshot.py`
- **Anti-staleness & live verification**: objective baseline metadata (`baseline.json`), upstream/project/running-instance version checks (`scripts/check-freshness.py`), on-demand release-note/diff/file fetching (`scripts/fetch-upstream.py`), and atomic local snapshot syncing (`scripts/sync-snapshot.py`)
- **Frontend Plugin API & lifecycle**: `onload`/`onLayoutReady`/`onDataChanged(reason)`/`onunload`/`uninstall`, dynamic toolbar items, unified command contexts, custom block renderers, editor breadcrumb buttons, custom tab navigation history, flashcard v2 extensions, stable `insertContent` & range tracking
- **Native UI & built-in pickers**: `openColorPicker`, `openDatePicker`, `openAssetPicker`, `openDocTreeMenu`, `openInputDialog`, `openMobileSheetDialog`, `Menu.toggle`, top bar custom elements & `contextMenu`, independent desktop settings windows (`settingsWindow` / `openInWindow`), `--b3-*` & compact density `--b3-ui-*` variables
- **Publishing service & startup appearances**: `publish.resources` (files & recursive directories), `publish.data` scalar snapshots (`loadPublishData` / `savePublishData`), `bootAppearances` / `boot.json`
- **Kernel plugins (`kernel.js`)**: Goja sandbox Web Crypto API & standard Web APIs (`TextEncoder`/`TextDecoder`, `AbortController`, `Blob`/`File`/`FormData`, WHATWG Streams), Goja ECMAScript conformance limits, JSON-RPC, agent capabilities, private HTTP/WS/SSE routes, storage & watchers
- **Packaging & community bazaar**: `plugin.json` validation & `minAppVersion` mapping, `package.zip` checks, GitHub Releases, `siyuan-note/bazaar` `plugins.txt` rules, author authorization, automerge, maintainer transfer, and `deprecated.json`

## Layout

```text
SKILL.md                 # concise entry point (workflow, decision rules, quick reference)
baseline.json            # machine-readable version baseline + curated snapshot manifest
agents/openai.yaml       # agent interface metadata
references/              # topic deep-dives loaded on demand (low context cost)
scripts/                 # pure Python stdlib tools (cwd-independent)
  check-freshness.py     # compare baseline vs GitHub / npm / project / running SiYuan
  fetch-upstream.py      # fetch release notes, compare diffs, or read upstream files live
  search-siyuan-source.py # search the curated local SiYuan & Petal snapshot
  sync-snapshot.py       # atomically refresh assets/siyuan-source/ and baseline.json
assets/siyuan-source/    # curated non-test snapshot of SiYuan + built-in skill + Petal .d.ts + official plugin-sample (~3.1 MiB)
```

## Dynamic Update & Maintenance Usage

All scripts use only the Python 3 standard library and resolve paths relative to the skill directory:

```bash
# 1. Check whether this skill's baseline is fresh (optionally inspect a plugin repo or running SiYuan)
python3 scripts/check-freshness.py
python3 scripts/check-freshness.py --project /path/to/my-plugin --check-ecosystem
python3 scripts/check-freshness.py --siyuan-url http://127.0.0.1:6806
python3 scripts/check-freshness.py --offline   # air-gapped / offline check

# 2. When STALE, inspect plugin-relevant release notes, changed files, or live upstream files
python3 scripts/fetch-upstream.py releases --since v3.9.1 --plugin-only
python3 scripts/fetch-upstream.py compare --base v3.9.1 --head latest
python3 scripts/fetch-upstream.py file app/src/plugin/API.ts --repo siyuan --ref v3.9.1 --start-line 1 --end-line 120
python3 scripts/fetch-upstream.py file siyuan.d.ts --repo petal --ref v1.3.1 --start-line 1 --end-line 80

# 3. Search the curated local snapshot offline
python3 scripts/search-siyuan-source.py openColorPicker
python3 scripts/search-siyuan-source.py "siyuan.crypto" --glob "*.go"

# 4. Maintainer refresh: atomically sync assets/siyuan-source/ and baseline.json to a new tag
python3 scripts/sync-snapshot.py --ref v3.9.2 --petal-ref v1.3.2 --dry-run
python3 scripts/sync-snapshot.py --ref v3.9.2 --petal-ref v1.3.2
```

### Graceful Degradation (Rate Limits, Offline, Slow GitHub)

- `check-freshness.py` tries `gh api` (high quota) -> GitHub REST API (`GITHUB_TOKEN` if set) -> `github.com/<repo>/releases/latest` redirect (zero API quota) -> `git ls-remote --tags` (zero API quota).
- `fetch-upstream.py file` supports `--raw-mirror` or `SIYUAN_RAW_MIRROR` for slow/restricted networks.
- Every network call uses strict timeouts and degrades cleanly without crashing; when offline, agents fall back to `node_modules/siyuan` in the target project plus `scripts/search-siyuan-source.py`.

## License

The skill content and scripts are MIT. The bundled snapshot under `assets/siyuan-source/` is excerpted from [siyuan-note/siyuan](https://github.com/siyuan-note/siyuan) (AGPL-3.0) and [siyuan-note/petal](https://github.com/siyuan-note/petal) (MIT); those files retain their original licenses and copyright.
