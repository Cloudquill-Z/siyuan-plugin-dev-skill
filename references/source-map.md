# Source Map

Use this file when a plugin task would benefit from checking SiYuan's official implementation instead of relying on memory or generic web patterns.

## How To Search

Prefer the bundled search script before opening broad source directories:

```bash
python3 scripts/search-siyuan-source.py addTopBar
python3 scripts/search-siyuan-source.py "siyuan.rpc.bind" --glob "*.go"
python3 scripts/search-siyuan-source.py "openSetting" --glob "*.ts" --context 3
```

Run commands from the skill root. If the skill is installed, the script root is the installed skill folder. If using this repository copy, run from `siyuan-plugin-dev/`.

The script includes aliases for common public API names whose exact implementation strings differ in Go source, such as `siyuan.rpc.bind`, `siyuan.agent.registerCapability`, `siyuan.storage.get`, and `siyuan.server.private`.

## Snapshot Version

The bundled snapshot tracks `siyuan-note/siyuan` at release **v3.8.2** (2026-08-30), cross-checked against `siyuan-note/plugin-sample` **v0.5.1** (2026-09-01). The sample targets `minAppVersion` 3.8.3, so features documented only by the sample (for example custom block renderers) may not yet appear in the bundled v3.8.2 snapshot; trust the sample README and the `siyuan` npm typings for those, and refresh the snapshot when a newer release lands.

## Included Source Areas

| Need | Official source to inspect |
| --- | --- |
| Frontend Plugin class, lifecycle, storage, top bar/status bar/dock/tab helpers | `assets/siyuan-source/app/src/plugin/` |
| Dialogs and messages | `assets/siyuan-source/app/src/dialog/` |
| Menu patterns and plugin menu event insertion | `assets/siyuan-source/app/src/menus/` |
| Native settings rows and controls | `assets/siyuan-source/app/src/config/setting/` |
| Dock models and panel behavior | `assets/siyuan-source/app/src/layout/dock/` |
| Editor open/link helpers | `assets/siyuan-source/app/src/editor/` |
| Protyle toolbar, render, WYSIWYG, selection, paste, upload, and utility behavior | `assets/siyuan-source/app/src/protyle/` |
| Shared frontend types, event bus names, command and dock tab types | `assets/siyuan-source/app/src/types/` |
| Frontend utilities commonly exported to plugins | `assets/siyuan-source/app/src/util/` |
| Kernel plugin runtime, storage, RPC, MCP, private server, and lifecycle | `assets/siyuan-source/kernel/plugin/` |
| Plugin metadata loading and `kernel.js` discovery | `assets/siyuan-source/kernel/model/plugin.go` |
| Plugin compatibility and `plugin.json` package fields | `assets/siyuan-source/kernel/bazaar/plugin.go`, `assets/siyuan-source/kernel/bazaar/package.go` |
| Kernel plugin HTTP/WebSocket route registration | `assets/siyuan-source/kernel/api/router.go` |
| Static serving of `/plugins/`, `/widgets/`, `/public/` | `assets/siyuan-source/kernel/server/serve.go` |
| Official docs for API and workspace format | `assets/siyuan-source/docs/` |

## Ignored Source Areas

Do not inspect these unless the user specifically asks about SiYuan app internals rather than plugin development:

- Electron builder configs and desktop packaging.
- Webpack app build files.
- Screenshots and marketing assets.
- PDF viewer bundled implementation under `app/src/asset/pdf`.
- Old changelog history.
- Broad kernel business logic unrelated to plugin loading, package metadata, or plugin runtime.

## Search Terms By Task

| Task | Search terms |
| --- | --- |
| Add top bar/status bar | `addTopBar`, `addStatusBar`, `removeTopBar`, `resizeTopBar`, `onLayoutReady` |
| Add editor breadcrumb buttons | `addBreadcrumbButton`, `breadcrumbButtonRegistry`, `removeBreadcrumbButton` |
| Render custom blocks | `customBlockRenders`, `customBlockRender` |
| Add commands/hotkeys | `addCommand`, `ICommand`, `globalCallback`, `customHotkey` |
| Add settings UI | `new Setting`, `addItem`, `b3-label`, `config-item`, `openSetting` |
| Add menu items | `new Menu`, `addItem`, `open-menu-`, `emitOpenMenu` |
| Add dock or tab | `addDock`, `addTab`, `IPluginDockTab`, `Custom`, `MobileCustom` |
| Work with Protyle | `getActiveEditor`, `ProtyleMethod`, `insertHTML`, `transaction`, `selection`, `setFullscreen` |
| Store plugin data | `loadData`, `saveData`, `removeData`, `storage/petal` |
| Use kernel plugin RPC | `this.kernel.rpc`, `siyuan.rpc.bind`, `BroadcastNotification`, `/api/plugin/rpc` |
| Register agent capabilities | `siyuan.agent.registerCapability`, `addAgentCapability`, `pluginCapabilityModelName` |
| Private plugin routes | `siyuan.server.private`, `/plugin/private`, `pluginPrivateWebServer` |
| Manifest compatibility | `kernels`, `IsIncompatiblePlugin`, `IsIncompatibleKernelPlugin`, `Package struct` |
| Startup appearances | `bootAppearances`, `boot.json`, `boot-appearances` |

## Usage Rule

When source and docs disagree, trust the bundled source snapshot for implementation behavior, then note that it is a snapshot from the downloaded SiYuan source and may need refreshing for later SiYuan releases.
