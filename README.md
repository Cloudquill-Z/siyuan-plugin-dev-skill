# siyuan-plugin-dev

An [Agent Skills](https://agentskills.io)-compatible skill for developing [SiYuan Note](https://github.com/siyuan-note/siyuan) plugins, with built-in upstream freshness checking and live verification tools to stay accurate as SiYuan evolves.

## Verified Baseline

Machine-readable baseline metadata is stored in [`baseline.json`](baseline.json) and synced automatically by `scripts/auto-update.py`:

<!-- AUTO-BASELINE:START -->
| Component | Baseline | Date |
| --- | --- | --- |
| `siyuan-note/siyuan` | **v3.9.1** (`44355b2`) | 2026-12-24 |
| `siyuan-note/petal` (`siyuan` npm) | **v1.3.1** (`1.3.1`, `984b1b3`) | 2026-12-25 |
| `siyuan-note/plugin-sample` | **v0.5.2** + `main` (`6b9b46d`, incl. `AGENTS.md`) | 2026-12-20 |
| `siyuan-note/plugin-sample-vite-svelte` | **v0.5.0** + `main` (`1f5f90a`, incl. `AGENTS.md`) | 2026-12-21 |
| `siyuan-note/bazaar` (`README.md`) | `5fcd875` | 2026-12-23 |
| `@frostime/siyuan-plugin-kits` | **1.8.0** | 2026-12-25 |
<!-- AUTO-BASELINE:END -->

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
  auto-update.py         # unattended auto-update pipeline (preflight, atomic sync, doc gen, self-check, commit, optional --push)
  generate-docs.py       # deterministic API inventory generator + baseline marker sync + link/script validator
  check-freshness.py     # fast check comparing baseline vs GitHub / npm / project / running SiYuan
  fetch-upstream.py      # fetch release notes, compare diffs, or read upstream files live
  search-siyuan-source.py # search the curated local SiYuan & Petal snapshot
  sync-snapshot.py       # lower-level atomic snapshot sync for explicit tag overrides
assets/siyuan-source/    # curated non-test snapshot of SiYuan + built-in skill + Petal .d.ts + official plugin-sample (~3.1 MiB)
```

## Unattended Auto-Update & Usage

All scripts use only the Python 3 standard library and resolve paths relative to the skill directory (any working directory works):

```bash
# 0. Unattended auto-update (ideal for cron / Orca Automation; 0 LLM tokens when up to date)
python3 scripts/auto-update.py --check-only              # fast preflight: 0=NO_UPDATE, 10=UPDATE_AVAILABLE, 2=DEGRADED
python3 scripts/auto-update.py                           # auto-sync snapshot + generated API inventory + self-check + local commit
python3 scripts/auto-update.py --push                    # same + push to both `origin` (Gitea) and `github` independently
python3 scripts/auto-update.py --mark-reviewed --push    # after optional LLM prose review on exit 11

# 1. Optional freshness check (only when minAppVersion exceeds baseline or user asks)
python3 scripts/check-freshness.py --project /path/to/my-plugin
python3 scripts/check-freshness.py --siyuan-url http://127.0.0.1:6806
python3 scripts/check-freshness.py --offline

# 2. On-demand live upstream inspection
python3 scripts/fetch-upstream.py releases --since v3.9.1 --plugin-only
python3 scripts/fetch-upstream.py compare --repo petal --base v1.3.0 --head v1.3.1
python3 scripts/fetch-upstream.py file app/src/plugin/API.ts --repo siyuan --ref v3.9.1 --start-line 1 --end-line 120

# 3. Search the curated local snapshot offline
python3 scripts/search-siyuan-source.py openColorPicker
python3 scripts/search-siyuan-source.py "siyuan.crypto" --glob "*.go"
```

### Exit Codes For `scripts/auto-update.py`

| Exit code | Meaning |
| --- | --- |
| `0` | `NO_UPDATE` — upstream matches `baseline.json`; 0 files touched, 0 commits, no LLM needed |
| `10` | `UPDATED` (or `UPDATE_AVAILABLE` in `--check-only`) — deterministic sync + self-check + commit (and `--push` if set) succeeded; no prose review needed |
| `11` | `UPDATED_NEEDS_LLM_REVIEW` — deterministic sync + self-check + commit (and `--push` if set) succeeded, AND `references/upstream-delta.generated.md` flags semantic/API/rule changes for an optional LLM prose-polish pass |
| `2` | `FAILED` / `DEGRADED` / `LOCKED` / `DIRTY_WORKTREE` / `PUSH_FAILED` — repo untouched on update failure; per-remote push failures reported independently |

### Graceful Degradation (Rate Limits, Offline, Slow GitHub)

- `auto-update.py` and `check-freshness.py` fall back cleanly: `gh api` -> GitHub REST API -> `/releases/latest` redirect (0 API quota) -> `git ls-remote` (0 API quota) and `raw.githubusercontent.com` SHA-256 for `bazaar/README.md`.
- Supports `--git-mirror` / `SIYUAN_GIT_MIRROR` and `--raw-mirror` / `SIYUAN_RAW_MIRROR` for slow/restricted networks.
- Uses an exclusive file lock (`.git/siyuan-auto-update.lock`), refuses to overwrite a dirty git tree, stages & validates before swapping, and rolls back automatically on error.

## License

The skill content and scripts are MIT. The bundled snapshot under `assets/siyuan-source/` is excerpted from [siyuan-note/siyuan](https://github.com/siyuan-note/siyuan) (AGPL-3.0) and [siyuan-note/petal](https://github.com/siyuan-note/petal) (MIT); those files retain their original licenses and copyright.
