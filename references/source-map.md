# Source Map

Use this file when a plugin task needs exact implementation details from SiYuan's official source or Petal TypeScript declarations instead of relying on memory.

## How To Search

Prefer the bundled search script before opening broad directories (paths resolve relative to the skill directory):

```bash
python3 scripts/search-siyuan-source.py addTopBar
python3 scripts/search-siyuan-source.py openColorPicker --glob "*.d.ts"
python3 scripts/search-siyuan-source.py "siyuan.rpc.bind" --glob "*.go"
python3 scripts/search-siyuan-source.py "siyuan.crypto" --glob "*.go"
python3 scripts/search-siyuan-source.py "data-ui-density" --glob "*.scss"
```

The script prints the snapshot version banner from `baseline.json` and maps common public JS names to their Go implementation strings (`siyuan.rpc.bind`, `siyuan.agent.registerCapability`, `siyuan.storage.get`, `siyuan.server.private`, `siyuan.crypto`, `crypto.subtle`).

If your target SiYuan version is newer than `baseline.json` or you need a file outside the curated snapshot, use `scripts/check-freshness.py` and `scripts/fetch-upstream.py` — see [freshness-and-verification.md](freshness-and-verification.md).

## Snapshot Version & Curation Policy

The bundled curated snapshot under `assets/siyuan-source/` (~3.1 MiB, non-test files only) tracks:
<!-- AUTO-BASELINE:START -->
- `siyuan-note/siyuan` **v3.9.1** (`44355b2`, 2026-12-24) — including SiYuan's official built-in plugin skill (`kernel/util/builtin_skills/siyuan-plugin-development/`)
- `siyuan-note/petal` **v1.3.1** (`984b1b3`, `siyuan` npm `1.3.1`)
- `siyuan-note/plugin-sample` `main` (`6b9b46d`, 2026-12-20) — official `AGENTS.md`, `plugin.json`, `package.json`, `src/index.ts`, `src/kernel.ts`
<!-- AUTO-BASELINE:END -->

Exact pinned commits and path lists are stored in [../baseline.json](../baseline.json) and refreshed atomically with `scripts/auto-update.py` (or `scripts/sync-snapshot.py` for explicit tags).

## Included Source Areas

| Need | Bundled path under `assets/siyuan-source/` |
| --- | --- |
| Official canonical plugin examples & AI guide (`plugin-sample`) | `plugin-sample/src/index.ts`, `plugin-sample/src/kernel.ts`, `plugin-sample/AGENTS.md`, `plugin-sample/plugin.json`, `plugin-sample/package.json` |
| Official SiYuan built-in skill & verification checklist | `kernel/util/builtin_skills/siyuan-plugin-development/` (`SKILL.md`, `references/development.md`, `references/verification.md`, `examples/`) |
| Official frontend & kernel `.d.ts` declarations (`siyuan` npm SDK) | `petal/siyuan.d.ts`, `petal/kernel.d.ts` |
| Frontend `Plugin` class, lifecycle, commands, toolbar items, breadcrumb buttons, custom blocks, `insertContent`, `openDocTreeMenu`, `tabHistory`, `settingsApp`, `kernel` bridge | `app/src/plugin/` |
| Native dialogs, bottom sheets, confirm & input dialogs | `app/src/dialog/` |
| Native settings rows, builders, and independent desktop settings windows | `app/src/config/setting/` |
| Menu patterns, `mainMenu.ts` (`barMainMenu`), top bar & status bar menus | `app/src/menus/` |
| Dock/tab models, `Custom.ts`, `panel.ts`, `pluginDockState.ts`, frontend agent capabilities | `app/src/layout/` |
| Editor open/link helpers | `app/src/editor/` |
| Core Protyle entry, `ProtyleMethod`, transactions, selection, `insertHTML`, toolbar defaults | `app/src/protyle/` |
| Shared frontend types (`TEventBus`, `ICommand`, `IPluginDockTab`, etc.) | `app/src/types/` |
| Frontend fetch/platform/path utilities | `app/src/util/` |
| Base CSS tokens, utility classes, and desktop compact mode (`--b3-ui-*`) | `app/src/assets/scss/` |
| Kernel plugin Goja sandbox, Web Crypto, Encoding, Abort, FormData/Blob, Streams, RPC, agent, storage, private server | `kernel/plugin/` |
| Plugin metadata loading (`settingsWindow`, `publish`, `kernel.js`) | `kernel/model/plugin.go` |
| Manifest parsing, validation, and platform compatibility | `kernel/bazaar/package.go`, `kernel/bazaar/plugin.go` |
| Kernel HTTP/WS route registration & plugin info endpoints | `kernel/api/router.go`, `kernel/api/plugin.go` |
| Static serving of `/plugins/`, `/widgets/`, `/public/` | `kernel/server/serve.go` |
| Official API, publish service, API contracts, `.sy` format & workspace docs | `docs/` (`API.md`, `API.zh-CN.md`, `PLUGIN-PUBLISH.md`, `API-CONTRACTS.md`, `SY-FORMAT.md`, `WORKSPACE.md`) |

## Search Terms By Task

| Task | Search terms |
| --- | --- |
| Top bar / status bar / context menu | `addTopBar`, `removeTopBar`, `topBarContextMenu`, `addStatusBar`, `onLayoutReady` |
| Editor breadcrumb & dynamic toolbar | `addBreadcrumbButton`, `addToolbarItem`, `removeToolbarItem`, `toolbarItem` |
| Custom blocks | `customBlockRenders`, `customBlockRender` |
| Commands & unified context | `addCommand`, `ICommandContext`, `commandAdapter`, `globalCallback` |
| Settings & independent settings window | `new Setting`, `openInWindow`, `settingsWindow`, `isSettingsWindow`, `b3-label` |
| Native pickers & dialogs | `openColorPicker`, `openDatePicker`, `openAssetPicker`, `openDocTreeMenu`, `openInputDialog`, `openMobileSheetDialog` |
| Menus & main menu rename | `Menu.toggle`, `emitOpenMenu`, `open-menu-`, `barMainMenu` |
| Dock, tab & tab history | `addDock`, `addTab`, `pushNavigationHistory`, `onHistoryRestore`, `toggleLeftDock` |
| Protyle & safe insertion | `insertContent`, `trackRange`, `updateTransactionElement`, `ProtyleMethod`, `setFullscreen` |
| Private storage & publish snapshots | `loadData`, `saveData`, `onDataChanged`, `loadPublishData`, `savePublishData` |
| Kernel RPC & Web APIs / Crypto | `this.kernel.rpc`, `siyuan.rpc.bind`, `siyuan.crypto`, `EnableExtendModules`, `TextEncoder`, `ReadableStream` |
| Agent capabilities | `siyuan.agent.registerCapability`, `addAgentCapability`, `pluginCapabilityModelName` |
| Private plugin routes & cookies | `siyuan.server.private`, `/plugin/private`, `pluginPrivateWebServer` |
| Manifest compatibility & compact CSS | `IsValidPackageName`, `IsIncompatibleKernelPlugin`, `data-ui-density`, `bootAppearances` |

## Usage Rule

When summaries and source disagree, trust the source snapshot (and for SiYuan versions newer than `baseline.json`, verify live upstream with `scripts/fetch-upstream.py`).
