---
name: siyuan-plugin-dev
description: Use when creating, modifying, debugging, packaging, or publishing SiYuan Note plugins, including frontend Plugin API work, kernel.js kernel plugins, JSON-RPC bridges, Web Crypto and Web APIs in kernel sandbox, agent capabilities, custom block renderers, editor breadcrumb and toolbar buttons, independent settings windows, publish service snapshots, built-in color/date/asset/doc-tree pickers, custom tab navigation history, flashcard v2 extensions, startup appearances, plugin.json compatibility fields, native UI surfaces, @frostime/siyuan-plugin-kits helpers, package.zip releases, and bazaar listing requirements.
---

# Siyuan Plugin Dev

## Overview

Build SiYuan Note plugins against the platform's real constraints instead of inventing a generic web-app workflow. Treat the official frontend `Plugin` API, kernel-side `kernel.js` runtime, official `siyuan` (`petal`) declarations, official samples, and manifest/package requirements as the baseline; use community guides and `@frostime/siyuan-plugin-kits` only as accelerators.

<!-- AUTO-BASELINE:START -->
Baseline metadata lives in [baseline.json](baseline.json) (currently SiYuan **v3.9.1**, `siyuan` SDK **1.3.1**, `plugin-sample` **v0.5.2**/`6b9b46d`, `bazaar` rules `5fcd875`, synced **2026-12-25**).
<!-- AUTO-BASELINE:END -->
Because SiYuan iterates rapidly, never blindly trust static summaries when targeting a newer SiYuan version or touching fast-moving APIs.

## Workflow

0. **Mandatory silent freshness check (do NOT wait for or ask the user)**:
   - Immediately on triggering this skill for coding, debugging, or review, run `python3 scripts/check-freshness.py [--project <dir>] [--siyuan-url <url>]` silently before proposing APIs or writing code.
   - **If `STALE` (exit 1)**: do **not** ask permission to verify. Immediately read `references/upstream-delta.generated.md` (if present), inspect live upstream changes with `scripts/fetch-upstream.py releases --plugin-only` / `file`, and check the project's installed `node_modules/siyuan`. If this skill's directory is writable and clean (and you want the full updated local snapshot/API inventory), you may run `python3 scripts/auto-update.py --no-commit` or `python3 scripts/auto-update.py` (never pass `--push` unless explicitly authorized). Always code against the latest verified upstream APIs, not stale memory.
   - **If `DEGRADED` / offline (exit 2)**: proceed using the project's `node_modules/siyuan`, auto-generated [references/api-inventory.generated.md](references/api-inventory.generated.md), and `scripts/search-siyuan-source.py`, and briefly state that online freshness could not be verified.
   - **If `FRESH` (exit 0)**: proceed directly using [references/api-inventory.generated.md](references/api-inventory.generated.md) and the topic references below.

1. **Classify the request before touching code**:
   - New plugin scaffold (keep the source repo outside all SiYuan workspaces; test in an unsynced disposable workspace)
   - Feature or bugfix in an existing plugin
   - UI addition, settings, or independent desktop settings window (`settingsWindow` / `openInWindow`)
   - Publishing service support (`publish.resources` / `publish.data` / `loadPublishData` / `savePublishData`)
   - Kernel plugin, JSON-RPC, Web Crypto / Web APIs, agent capability, storage watcher, or private route work
   - Packaging, release, or bazaar readiness
   - API, lifecycle, or native behavior lookup

3. **Read local context first**. For existing plugins, open these files before proposing changes:
   - `plugin.json` and `package.json` (note Node >= 24 / pnpm 11 in modern samples)
   - `src/index.ts` or the actual plugin entry file
   - `kernel.js` / `src/kernel.ts` if `plugin.json` has `kernels`
   - build config (`vite.config.*`, `webpack.config.*`, scripts)
   - `src/i18n/*` and existing settings/storage code
   - When matching native SiYuan behavior, read [references/source-map.md](references/source-map.md) and search the bundled snapshot (`scripts/search-siyuan-source.py`).

4. **Reuse official examples and pick the lightest valid foundation (do not reinvent the wheel)**:
   - Reuse official, CI-tested examples directly from `assets/siyuan-source/plugin-sample/` (`src/index.ts`, `src/kernel.ts`, `plugin.json`, `AGENTS.md`) or fetch live via `scripts/fetch-upstream.py file <path> --repo plugin-sample` instead of rewriting boilerplate from memory.
   - Prefer `siyuan-note/plugin-sample` (Webpack + TS + `AGENTS.md`) when compatibility and API parity matter most.
   - Prefer `siyuan-note/plugin-sample-vite-svelte` (Vite 8 + Svelte 5 + `AGENTS.md`) or `siyuan-note/plugin-sample-vite-vue` (Vite + Vue 3) when the user wants faster DX, live rebuilds, symlink dev flow, or Svelte/Vue UI.
   - Note: SiYuan v3.8.7+ also ships an official built-in skill (`assets/siyuan-source/kernel/util/builtin_skills/siyuan-plugin-development/`) tailored to SiYuan's *internal* AI agent (plain CommonJS frontend JS only, using SiYuan's internal `question`/`bazaar.*` tools). Reuse its official verification discipline (`references/verification.md`) and official `plugin-sample/AGENTS.md` directly rather than reinventing them; this skill (`siyuan-plugin-dev`) extends them for external coding agents covering TypeScript/Vite, `kernel.js`, `settingsWindow`, `publish`, and `bazaar` releases.
   - Add a kernel plugin (`kernel.js`) only when the feature needs long-running kernel-side work, authenticated local HTTP/WebSocket/SSE handling, kernel-side agent capabilities, storage watching, or a frontend-to-kernel JSON-RPC bridge.
   - Add `@frostime/siyuan-plugin-kits` only when it clearly removes boilerplate beyond what stock SiYuan APIs already cover.

5. **Implement against SiYuan-specific rules**:
   - Frontend entry classes extend `Plugin`. Put startup registration in `onload()`, layout-dependent UI (`addTopBar`, `addStatusBar`, docks, tabs) in `onLayoutReady()`, and cleanup (listeners, timers, observers, injected DOM, `this.kernel.rpc.bind`) in `onunload()`.
   - Remember teardown hooks share one five-second removal budget; make `onunload`/`uninstall` idempotent and persist critical data on action rather than at teardown.
   - Never edit workspace files with Node.js `fs` or Electron; use kernel `/api/*` endpoints and plugin storage helpers.
   - Prefer native UI surfaces and built-in pickers/dialogs (`openColorPicker`, `openDatePicker`, `openAssetPicker`, `openDocTreeMenu`, `openInputDialog`, `openMobileSheetDialog`, `confirm`, `Menu.toggle`, `insertContent`) over hand-rolled overlays.
   - Style with `--b3-*` / `--b3-ui-*` variables and native classes (`b3-button`, `b3-label config-item`, `fn__*`); check both light/dark themes and desktop compact density (`:root[data-ui-density="compact"]`).
   - Do not split document `hpath` on `/` assuming titles have no slashes (SiYuan v3.8.9+ allows `/` in document titles); use block/doc IDs and kernel APIs.

6. **Validate packaging, verification evidence, and release assumptions before claiming success**:
   - `plugin.json` fields (`name`, `version`, `minAppVersion`, `backends`, `frontends`, `kernels`, `settingsWindow`, `publish`, `bootAppearances`) match the APIs actually used.
   - Build emits `index.js`, `index.css`, `kernel.js` only when `kernels` is used (frontend-only archives must NOT ship stale `kernel.js`), and a clean `package.zip`.
   - Follow the official verification record discipline (`assets/siyuan-source/kernel/util/builtin_skills/siyuan-plugin-development/references/verification.md`): report actual status (`passed` / `failed` / `unverified` / `not applicable`) separately for source code, static checks, build, ZIP packaging, simulated tests, installation, activation, frontend loading (Electron vs browser separately), and functional execution. Never treat a successful build or mocked test as runtime verification inside SiYuan.

## Quick Reference

| Task | Read first | Verify next |
| --- | --- | --- |
| Exact exported APIs / events / routes | [references/api-inventory.generated.md](references/api-inventory.generated.md) | auto-synced from SiYuan & Petal source |
| Version drift / auto-update / newer SiYuan | [references/freshness-and-verification.md](references/freshness-and-verification.md) | `scripts/check-freshness.py`, `scripts/auto-update.py`, `scripts/fetch-upstream.py` |
| New plugin or lifecycle | [references/startup-lifecycle.md](references/startup-lifecycle.md) | `plugin.json`, entry file, `minAppVersion`, teardown budget |
| UI, pickers, dialogs, compact mode | [references/ui-patterns.md](references/ui-patterns.md) | native pickers/dialogs, `--b3-*` / `--b3-ui-*`, mobile sheets |
| Native behavior or official parity | [references/official-feature-patterns.md](references/official-feature-patterns.md) and [references/source-map.md](references/source-map.md) | `scripts/search-siyuan-source.py` before inventing patterns |
| Kernel plugin, RPC, Web APIs, Crypto | [references/kernel-plugins.md](references/kernel-plugins.md) | `kernels`, `kernel.js`, Goja limits, RPC/cookie/sandbox rules |
| Manifest, publish service, packaging | [references/manifest-packaging.md](references/manifest-packaging.md) | BCP 47 locales, `settingsWindow`, `publish`, `package.zip` |
| Startup appearance | [references/startup-appearances.md](references/startup-appearances.md) | `bootAppearances`, `boot.json` limits, package contents |
| Optional helper adoption | [references/plugin-kits.md](references/plugin-kits.md) | stock API overlap vs `siyuan-plugin-kits` v1.8.0+ |
| Publish / GitHub Release / Bazaar | [references/publish-bazaar.md](references/publish-bazaar.md) | `plugins.txt`, authorization, automerge, `deprecated.json` |

## Decision Rules

- Prefer official runtime source (`siyuan-note/siyuan`), official types (`siyuan-note/petal`), and official sample code (`plugin-sample`) over community summaries or memory.
- Do not infer runtime support from TypeScript declarations alone — always cross-check `minAppVersion` and target frontends.
- Treat `Lute`, `Custom`, `Tab`, `Model`, and `EventBus` as type-only exports from `siyuan` (not runtime constructors).
- Do not add a kernel plugin just to call ordinary `/api/*` endpoints from the frontend.
- Do not fall back to private `loadData()` when `loadPublishData()` fails (403/404) in publish mode.
- Do not declare deprecation fields in `plugin.json` (bazaar manages deprecation centrally in `deprecated.json`).
- Do not touch a user's daily SiYuan workspace or link a plugin repo into it without explicit authorization; deliver `package.zip` for manual testing in a separate unsynced workspace.
- Do not assume Svelte, Vite, or `@frostime/siyuan-plugin-kits` is already installed.

## Minimal Entry Pattern

Use this when a request needs a bare frontend plugin entry skeleton:

```ts
import "./index.scss";
import { Plugin } from "siyuan";

export default class MyPlugin extends Plugin {
  async onload() {
    // Register commands, settings, storage, and non-layout listeners here.
  }

  onunload() {
    // Remove listeners, timers, observers, injected DOM, and kernel RPC bindings here.
  }

  onLayoutReady() {
    // Add top bar, status bar, dock, tab, or other layout-dependent UI here.
  }
}
```

## Reference Map

- [references/api-inventory.generated.md](references/api-inventory.generated.md) — auto-generated exact inventory of frontend `siyuan` exports, `Plugin` methods, `TEventBus` events, `plugin.json` fields, kernel sandbox globals, and kernel plugin routes (refreshed automatically by `scripts/auto-update.py`).
- [references/upstream-delta.generated.md](references/upstream-delta.generated.md) — latest upstream version diff and semantic prose-review handoff (populated automatically when `scripts/auto-update.py` detects upstream changes).
- [references/freshness-and-verification.md](references/freshness-and-verification.md) — unattended auto-update pipeline, silent freshness checks, live upstream lookups, offline fallbacks, and cron/automation integration.
- [references/startup-lifecycle.md](references/startup-lifecycle.md) — scaffolding, entry points, lifecycle sequencing, `onDataChanged`, independent settings windows, commands, custom tab history, flashcards, and frontend API surface.
- [references/source-map.md](references/source-map.md) — locating curated SiYuan & Petal source files and using `scripts/search-siyuan-source.py`.
- [references/official-feature-patterns.md](references/official-feature-patterns.md) — mirroring official settings, menus, dialogs, pickers, dock/tab, Protyle, publish service, API contracts, and kernel patterns.
- [references/kernel-plugins.md](references/kernel-plugins.md) — `kernel.js`, Goja sandbox Web APIs & Web Crypto, ECMAScript limits, JSON-RPC, agent capabilities, private routes, storage, and frontend bridges.
- [references/manifest-packaging.md](references/manifest-packaging.md) — `plugin.json` schema, feature-to-`minAppVersion` map, `settingsWindow`, `publish`, environment targeting, and `package.zip` checks.
- [references/ui-patterns.md](references/ui-patterns.md) — native UI surfaces, built-in pickers/dialogs, mobile bottom sheets, `--b3-*` / `--b3-ui-*` compact mode variables, and styling rules.
- [references/plugin-kits.md](references/plugin-kits.md) — when to adopt `@frostime/siyuan-plugin-kits` (v1.8.0+) vs stock SiYuan APIs.
- [references/publish-bazaar.md](references/publish-bazaar.md) — GitHub Releases, `siyuan-note/bazaar` `plugins.txt` rules, author authorization, automerge, maintainer transfer, and `deprecated.json`.
- [references/startup-appearances.md](references/startup-appearances.md) — custom startup screens (`bootAppearances` / `boot.json`).

## Common Mistakes

- Blindly trusting static docs when the target SiYuan version or `minAppVersion` is newer than [baseline.json](baseline.json).
- Using removed or renamed APIs: `Protyle.updateTransaction` (removed in v3.8.8 → use `updateTransactionElement`), desktop main menu ID `barWorkspace` (renamed in v3.8.12 → use `barMainMenu`), `siyuan.mcp.registerTool()` / `addAgentAction()` (removed → use `siyuan.agent.registerCapability()` / `addAgentCapability()`).
- Putting `addTopBar()`, `addStatusBar()`, docks, or layout-sensitive DOM work in `onload()` instead of `onLayoutReady()`, or assuming they return elements inside an independent settings window (`settingsWindow: true`).
- Calling `loadData()` in `onDataChanged()` without clearing `delete this.data[storageName]` first (stale cache fallback on deleted files), or assuming `loadPublishData()` falls back to private storage.
- Using unsupported Goja features in `kernel.js` (`Intl`, `for await...of`, `WeakRef`, `\p{L}` Unicode property escapes, `Promise.withResolvers`, BYOB streams) or assuming `siyuan.logger.*` returns a Promise.
- Using legacy `zh_CN`/`en_US` locale keys or filenames instead of BCP 47 tags (`zh-CN`, `README.zh-CN.md`).
- Leaving a stale `kernel.js` in `dist/` or `package.zip` for a frontend-only plugin, or omitting `plugin.json.kernels` when a kernel plugin is needed.
- Splitting document `hpath` on `/` (breaks on v3.8.9+ titles containing `/`), or sending >32 MiB JSON bodies to kernel APIs (v3.8.11+ contract limit).
- Recommending `@frostime/siyuan-plugin-kits` solely for dialogs/pickers that stock SiYuan (`openInputDialog`, `openColorPicker`, `openDatePicker`, `openAssetPicker`, `openDocTreeMenu`) already provides.
