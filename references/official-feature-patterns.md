# Official Feature Patterns

Use this file when implementing plugin features that should feel native or mirror an official SiYuan behavior.

## Native UI And Lifecycle

- Put commands, settings setup, storage reads, and non-layout listeners in `onload()`.
- Put `addTopBar()`, `addStatusBar()`, docks, tabs, and layout-dependent DOM work in `onLayoutReady()`.
- Put manual listener, observer, timer, and kernel RPC handler cleanup in `onunload()`.
- Prefer SiYuan classes such as `b3-button`, `b3-label`, `b3-menu__item`, `fn__flex`, `fn__space`, and theme variables before custom styling.

Official files:

- `app/src/plugin/index.ts`
- `app/src/plugin/loader.ts`
- `app/src/plugin/lifecycle.ts`
- `app/src/plugin/uninstall.ts`
- `app/src/assets/scss/`

## Settings

Use the plugin `Setting` helper for simple plugin settings. For richer native settings layout, inspect official setting builders and row patterns before inventing markup.

Official files:

- `app/src/plugin/Setting.ts`
- `app/src/config/setting/builder.ts`
- `app/src/config/setting/item.ts`
- `app/src/config/setting/control.ts`
- `app/src/config/setting/mount.ts`

## Menus

Use plugin `Menu` for focused custom menus and `eventBus.on("open-menu-*")` for adding entries to official menus. Inspect official menu files for item labels, separators, accelerators, and submenu structure.

Official files:

- `app/src/plugin/Menu.ts`
- `app/src/plugin/EventBus.ts`
- `app/src/menus/Menu.ts`
- `app/src/menus/block.ts`
- `app/src/menus/protyle.ts`
- `app/src/menus/commonMenuItem.ts`

## Dialogs And Messages

Use `Dialog`, `confirm`, `showMessage`, and `hideMessage` from the `siyuan` export surface. Match official dialog action/footer structure for native look and keyboard behavior.

Official files:

- `app/src/dialog/index.ts`
- `app/src/dialog/confirmDialog.ts`
- `app/src/dialog/message.ts`
- `app/src/plugin/API.ts`

## Dock And Tab

Use `addDock()` for persistent side panels and `addTab()` for larger custom work areas. Keep the `type` stable, because SiYuan prefixes it with the plugin name and stores layout/keymap state against it.

Official files:

- `app/src/plugin/index.ts`
- `app/src/plugin/loader.ts`
- `app/src/layout/dock/Custom.ts`
- `app/src/layout/dock/index.ts`
- `app/src/layout/Tab.ts`
- `app/src/layout/Model.ts`

## Protyle And Editor Behavior

Prefer exported plugin APIs first. When behavior needs to mirror the editor, inspect the relevant Protyle implementation and adapt only the minimum pattern. Do not mutate `.sy` files directly for normal plugin actions; use kernel APIs or editor transactions.

Official files:

- `app/src/plugin/ProtyleMethod.ts`
- `app/src/plugin/API.ts`
- `app/src/protyle/method.ts`
- `app/src/protyle/wysiwyg/transaction.ts`
- `app/src/protyle/util/selection.ts`
- `app/src/protyle/util/insertHTML.ts`
- `app/src/protyle/toolbar/`

## Data, Files, And API Calls

Use frontend `fetchPost`, `fetchSyncPost`, and `fetchGet` for standard kernel APIs. Use plugin `loadData`, `saveData`, and `removeData` for plugin-scoped storage in `/data/storage/petal/<plugin-name>/`.

Official files:

- `app/src/plugin/API.ts`
- `app/src/plugin/index.ts`
- `app/src/util/fetch.ts`
- `docs/API.md`
- `docs/API.zh-CN.md`

## Kernel Plugin Features

Add `kernel.js` only for features that need kernel-side runtime behavior: JSON-RPC bridge, agent capabilities, private local HTTP/WebSocket/SSE handlers, storage watchers, or long-running local logic.

Official files:

- `kernel/plugin/plugin.go`
- `kernel/plugin/api_rpc.go`
- `kernel/plugin/api_agent.go`
- `kernel/plugin/api_storage.go`
- `kernel/plugin/api_server.go`
- `kernel/plugin/rpc.go`
- `kernel/model/plugin.go`

## Breadcrumb Buttons And Custom Block Renderers

Use `addBreadcrumbButton()` for editor-scoped actions and `this.customBlockRenders[type] = {render}` for custom `;;;<plugin>/<type>` block rendering. For fullscreen toggles, prefer the Protyle instance `setFullscreen()` / `isFullscreen()` API.

Official files:

- `app/src/plugin/breadcrumbButton.ts`
- `app/src/plugin/breadcrumbButtonRegistry.ts`
- `app/src/plugin/customBlockRender.ts`
- `app/src/plugin/index.ts`

## Manifest And Bazaar Compatibility

Keep `frontends`, `backends`, and `kernels` no broader than the APIs used. Include `kernels` only when the package ships `kernel.js`.

Official files:

- `kernel/bazaar/package.go`
- `kernel/bazaar/plugin.go`
- `kernel/model/plugin.go`

