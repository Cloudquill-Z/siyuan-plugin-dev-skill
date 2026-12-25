# UI Patterns

Use this file when adding visible plugin UI, choosing a mount point, using native SiYuan pickers/dialogs, or aligning styling with SiYuan themes and compact density.

## Prefer Native Surfaces And Built-In Pickers

Always check whether SiYuan already provides a native surface or picker before hand-rolling custom overlays:

- **Top bar**: `addTopBar({ id?, icon?, element?, contextMenu?, title, position?, callback? })` / `removeTopBar(id)`
  - Pass an explicit `id` so the entry has a stable visibility/order key and can be updated or removed cleanly.
  - `element` (desktop main window only, v3.8.4 `#19330`) lets you mount a custom `HTMLElement` that still participates in top bar ordering, visibility profiles, and removal.
  - `contextMenu(menu)` (desktop / desktop browser, v3.8.4 `#19305`) integrates your plugin actions synchronously into the native top-bar right-click menu before SiYuan's visibility controls. Do not also attach a competing `contextmenu` listener that stops propagation.
- **Status bar**: `addStatusBar({ element, position? })` (desktop only; no-op on mobile and settings windows).
- **Editor breadcrumb & toolbar**:
  - `addBreadcrumbButton({ id, icon, title, callback })` / `removeBreadcrumbButton(id)` for editor-scoped actions.
  - `addToolbarItem(item)` / `removeToolbarItem(name)` (v3.8.3 `#19083`) for dynamic editor toolbar buttons with persistent keymaps.
- **Settings**: `this.setting = new Setting({ width?, height?, confirmCallback?, destroyCallback?, openInWindow? })` and `openSetting()`. Set `openInWindow: true` (v3.8.7+) if the plugin wants its own native desktop settings window (automatically falls back to a dialog on browsers, mobile, or inside a settings window).
- **Commands**: `addCommand({ langKey, hotkey, hotkeys?, when?, enabled?, execute?, ... })` for Command Palette & shortcut integration.
- **Dock & Tab**: `addDock()` for persistent side panels (`toggleLeftDock`/`toggleRightDock`/`toggleBottomDock`, `is*DockVisible` to inspect/control panels); `addTab()` for full work areas (supports `onHistoryRestore` + `pushNavigationHistory`/`replaceNavigationHistory` in v3.9.1+).
- **Custom blocks**: `customBlockRenders[type] = { render }` for `;;;<plugin>/<type>` fenced blocks.
- **Built-in Dialogs & Pickers** (exported from `"siyuan"`):
  - `Dialog` / `openMobileSheetDialog(options)` (v3.9.1 `#21987`): custom dialogs that become touch-friendly bottom sheets on mobile (place `.b3-button` directly inside `.b3-dialog__action`).
  - `confirm(options)` (v3.8.11–v3.9.1 `#21514`, `#21987`): supports `{ title, text, confirm, cancel, isDelete, extraAction, confirmLabel, cancelLabel, mobileSheet }`; always opens even with empty content and awaits async `confirm` callbacks (returning `false` or throwing keeps it open).
  - `openInputDialog(options)` (v3.8.4 `#19373`, v3.9.1 `#21987`): native single-line or `multiline` input dialog with `label`, `placeholder`, `description`, `actions`, `mobileSheet`, and `awaitConfirm`.
  - `openColorPicker({ value, title?, ownerPlugin, ownerElement, onPreview?, onPreviewEnd? })` (v3.8.11 `#21134`): native sRGB HEX/RGB + system color picker returning `{ result, destroy }`; auto-cancels when `ownerPlugin` unloads or `ownerElement` detaches.
  - `openDatePicker({ type, value?, min?, max?, step?, required?, title?, locale?, ownerPlugin, ownerElement })` (v3.8.11 `#21127`): native civil `date` / `datetime-local` / `time` picker with explicit confirm, clear (`""`), and cancel; auto-cancels on unload/detach.
  - `openAssetPicker({ exts?, match? })` (v3.8.6 `#19844`): native asset chooser supporting extension filtering and `prefix` / `suffix` / Go `regex` matching on `name` or `path`; returns `Promise<{ path: string } | null>`.
  - `openDocTreeMenu({ position?, items: [{ notebookId, id? }] })` (v3.8.10 `#21219`): opens the native notebook/document context menu without altering doc tree selection/expansion/scroll.
  - `openEmoji(options)` and `openAttributePanel(options)`.
  - `Menu` and `Menu.toggle({ target, toggle, build, show })` (v3.8.8 `#20418`): toggles shared menus cleanly by trigger element.

## Mount Point Selection

| Need | Prefer |
| --- | --- |
| Small global trigger or status badge | `addTopBar()` (icon or desktop custom `element`) |
| Passive state or compact footer control | `addStatusBar()` |
| Editor-scoped action | `addBreadcrumbButton()` or `addToolbarItem()` |
| User configuration | `Setting` (`openSetting()`, optional `openInWindow: true`) |
| Single value / confirm / color / date / asset input | `openInputDialog`, `confirm`, `openColorPicker`, `openDatePicker`, `openAssetPicker` |
| Native document/notebook actions menu | `openDocTreeMenu()` |
| Persistent sidebar tool | `addDock()` |
| Large custom workspace (with optional back/forward) | `addTab()` + `pushNavigationHistory()` |
| Custom rendered block in document | `customBlockRenders` |
| Agent-accessible local UI action | `addAgentCapability()` |

## Lifecycle Placement & Cleanup

- Register `addTopBar()`, `addStatusBar()`, docks, and tabs in `onLayoutReady()` (or guard against settings windows where `document.body.classList.contains("body--settings")` and main-window UI registrations are no-ops).
- Register commands, settings objects, storage reads, and non-layout event handlers in `onload()`.
- Clean up manual DOM, dynamic `<style>` tags, timers, observers, listeners, and `this.kernel.rpc.bind()` handlers in `onunload()`.
- SiYuan automatically cleans up host-tracked top bar/status bar/dock elements, breadcrumb buttons, toolbar items, `openColorPicker`/`openDatePicker` sessions owned by the plugin, plugin `<style>`/`<svg>` tags, commands, and agent capabilities on unload.

## Styling, Themes & Desktop Compact Density

- Prefer `--b3-*` CSS variables (`--b3-theme-background`, `--b3-theme-surface`, `--b3-theme-on-background`, `--b3-theme-on-surface`, `--b3-theme-primary`, `--b3-border-color`, `--b3-border-radius`, etc.) — avoid hardcoded light/dark colors.
- Reuse native classes: `b3-button`, `b3-button--outline`, `b3-button--text`, `b3-button--cancel`, `b3-text-field`, `b3-select`, `b3-switch`, `b3-label config-item`, `b3-menu__item`, `fn__flex`, `fn__flex-1`, `fn__flex-center`, `fn__space`, `fn__hr`, `ft__on-surface`, `ft__smaller`. Note: `config-wrap` was removed in v3.8.3 (`#19072`); use `b3-label config-item` so settings rows adapt cleanly to narrow widths.
- **Desktop compact mode (v3.8.8 `#20503`)**: SiYuan sets `:root[data-ui-density="compact"]` and defines `--b3-ui-*` density variables (`app/src/assets/scss/util/_density.scss`, e.g. `--b3-ui-toolbar-height`, `--b3-ui-panel-height`, `--b3-ui-dialog-content-padding`, `--b3-ui-config-row-padding`). Inside `.protyle-wysiwyg` and `.b3-typography`, `--b3-ui-*` reset to `initial` so document content layout stays stable. Avoid fixed pixel heights that clip text under compact mode.
- Scope custom CSS selectors to your plugin namespace (e.g. `.my-plugin__*`) to avoid polluting SiYuan's global styles. If dynamically injecting a `<style>` element that must also apply during PDF export, prefix its `id` with `snippetCSS`.
- Verify UI changes in **both light and dark themes**, desktop normal/compact density, and mobile/narrow viewports when targeting mobile.

## Data And API Split

- Use frontend `Plugin` APIs for UI registration, dialogs/pickers, and plugin storage.
- Use kernel HTTP APIs (`fetchPost`/`fetchSyncPost`/`fetchGet`) for notebook/block/file operations.
- Use `loadPublishData()`/`savePublishData()` (never private `loadData()`) for published-page visitors.
- Use `this.kernel.rpc.*` only for a same-name `kernel.js` plugin.
- Use `getSecret()`/`getVariable()` or kernel `siyuan.secrets.resolve()`/`siyuan.vars.resolve()` for credentials; never log or persist resolved secrets.
