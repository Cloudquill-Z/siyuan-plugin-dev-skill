# Official Feature Patterns

Use this file when implementing plugin features that should feel native or mirror an official SiYuan behavior. Always check the listed files in `assets/siyuan-source/` (or live upstream via `scripts/fetch-upstream.py`) before inventing custom markup or abstractions.

## Native UI, Lifecycle & Settings Windows

- Put commands, settings setup, storage reads, and non-layout listeners in `onload()`.
- Put `addTopBar()`, `addStatusBar()`, docks, tabs, and layout-dependent DOM work in `onLayoutReady()`.
- Put manual listener, observer, timer, and kernel RPC handler cleanup in `onunload()`.
- For `"settingsWindow": true`, check `document.body.classList.contains("body--settings")` to skip main-window registrations, keep `super.openSetting()` if overriding `openSetting()`, and avoid relying on main-window DOM/styles.
- Respect light/dark themes and desktop compact density (`:root[data-ui-density="compact"]`, `--b3-ui-*`).

Official files:
- `app/src/plugin/index.ts`, `loader.ts`, `lifecycle.ts`, `uninstall.ts`, `settingsApp.ts`
- `app/src/assets/scss/base.scss`, `app/src/assets/scss/util/_density.scss`, `app/src/assets/scss/util/_function.scss`

## Settings

Use `Setting` (`new Setting({ openInWindow?: boolean, ... })`) for plugin settings. For native row markup, use `b3-label config-item` (note `config-wrap` was removed in v3.8.3).

Official files:
- `app/src/plugin/Setting.ts`
- `app/src/config/setting/builder.ts`, `item.ts`, `control.ts`, `mount.ts`, `nativeWindow.ts`, `windowContext.ts`

## Menus

- Use `Menu` / `Menu.toggle()` for custom menus.
- Use `addTopBar({ contextMenu })` for desktop top-bar right-click actions.
- Use `openDocTreeMenu()` (v3.8.10+) to open native document/notebook context menus without mutating doc tree selection.
- Use `eventBus.on("open-menu-*")` to inject entries into official menus.
- Note breaking rename (v3.8.12 `#21544`): desktop main menu button ID and `common-menu-*` name changed from `barWorkspace` → **`barMainMenu`** (`Constants.MENU_BAR_MAIN_MENU`).

Official files:
- `app/src/plugin/Menu.ts`, `EventBus.ts`, `openDocTreeMenu.ts`, `topBarContextMenu.ts`
- `app/src/menus/Menu.ts`, `mainMenu.ts`, `block.ts`, `protyle.ts`, `commonMenuItem.ts`, `topBar.ts`, `navigation.ts`

## Dialogs, Bottom Sheets, Pickers & Messages

Use exported native helpers from `"siyuan"` instead of custom modals:
- `Dialog`, `openMobileSheetDialog`, `confirm(options)`, `openInputDialog`, `showMessage`, `hideMessage`
- `openColorPicker`, `openDatePicker`, `openAssetPicker`, `openEmoji`, `openAttributePanel`

Official files:
- `app/src/dialog/index.ts`, `adaptiveDialog.ts`, `confirmDialog.ts`, `inputDialog.ts`, `message.ts`
- `app/src/plugin/API.ts`, `petal/siyuan.d.ts`

## Dock, Tab & Navigation History

- `addDock()` for persistent side panels; `toggleLeftDock`/`toggleRightDock`/`toggleBottomDock` and `is*DockVisible` to control/query panel state.
- `addTab()` for custom work areas; keep `type` stable (SiYuan prefixes it with `plugin.name`).
- For custom tabs with internal views/routes on desktop (v3.9.1+), integrate with SiYuan's back/forward navigation using `addTab({ onHistoryRestore })`, `pushNavigationHistory()`, and `replaceNavigationHistory()`.

Official files:
- `app/src/plugin/index.ts`, `loader.ts`, `tabHistory.ts`, `customTabOwner.ts`
- `app/src/layout/dock/Custom.ts`, `index.ts`, `panel.ts`, `pluginDockState.ts`
- `app/src/layout/Tab.ts`, `Model.ts`

## Protyle, Editor Insertion & Commands

- For inserting Markdown/HTML at the user's current or remembered cursor safely, use `insertContent({ data, dataType?, editor?, range? })` (v3.8.8+) rather than poking Protyle DOM directly.
- For async operations that must insert back into an earlier caret position, use `protyle.trackRange()` / `resolveTrackedRange()` / `releaseTrackedRange()` (v3.8.3+).
- Do NOT call removed `Protyle.updateTransaction` (removed v3.8.8); use `protyle.updateTransactionElement(element, oldHTML)`.
- For commands, prefer unified `ICommand` context (`when`, `enabled`, `execute` with `ICommandContext`) so commands work consistently in the Command Palette and shortcuts.
- For dynamic editor toolbar items, use `addToolbarItem()` / `removeToolbarItem()`.
- For editor breadcrumb buttons and custom `;;;<plugin>/<type>` blocks, use `addBreadcrumbButton()` and `this.customBlockRenders[type] = { render }`.
- Never mutate `.sy` files directly or split document `hpath` on `/` (v3.8.9+ allows `/` in document titles).

Official files:
- `app/src/plugin/insertContent.ts`, `commandAdapter.ts`, `toolbarItem.ts`, `breadcrumbButton.ts`, `customBlockRender.ts`, `ProtyleMethod.ts`
- `app/src/protyle/index.ts`, `method.ts`, `wysiwyg/transaction.ts`, `util/selection.ts`, `util/insertHTML.ts`, `toolbar/index.ts`, `toolbar/defaults.ts`

## Data, Publishing Service & API Contracts

- Standard kernel APIs: `fetchPost`, `fetchSyncPost`, `fetchGet`. Always check both HTTP status and `code === 0`. Do not blindly retry side-effecting writes after timeout without verifying outcome.
- Kernel API contracts (v3.8.11+): JSON requests are capped at **32 MiB** (64 KiB for `loginAuth`), max 32 nesting levels; exceeding returns `code: -1`. See `docs/API-CONTRACTS.md`.
- Private plugin storage: `loadData`, `saveData`, `removeData` under `/data/storage/petal/<plugin-name>/` (synced across devices; split large files and clear `this.data[key]` before re-reading in `onDataChanged`).
- Public publishing-service snapshots (v3.8.4+): declare `publish.resources` and `publish.data` in `plugin.json`; use `savePublishData` (admin) and `loadPublishData` (visitors). Never fall back to private storage on 403/404.

Official files:
- `app/src/plugin/index.ts`, `app/src/util/fetch.ts`
- `docs/API.md`, `docs/API.zh-CN.md`, `docs/PLUGIN-PUBLISH.md`, `docs/API-CONTRACTS.md`

## Kernel Plugin Features

Add `kernel.js` only when kernel-side runtime behavior is genuinely needed (JSON-RPC, kernel agent capabilities, private HTTP/WS/SSE routes, storage watchers, Web Crypto / background logic).

Official files:
- `kernel/plugin/plugin.go`, `sandbox.go`, `api_rpc.go`, `api_agent.go`, `api_storage.go`, `api_client.go`, `api_crypto.go`, `api_server.go`, `server.go`
- `petal/kernel.d.ts`, `kernel/model/plugin.go`, `kernel/api/plugin.go`

## Manifest & Bazaar Compatibility

Keep `frontends`, `backends`, `kernels`, `minAppVersion`, `settingsWindow`, and `publish` accurate and minimal.

Official files:
- `kernel/bazaar/package.go`, `kernel/bazaar/plugin.go`, `kernel/model/plugin.go`
