# Startup And Lifecycle

Use this file when starting a plugin, locating the real entry point, placing code in the right lifecycle hook, or checking frontend `Plugin` API capabilities.

## Source Anchors (SiYuan v3.9.1)

- Frontend plugin API: `app/src/plugin/index.ts`
- Frontend loader and lifecycle order: `app/src/plugin/loader.ts`, `app/src/plugin/lifecycle.ts`
- Frontend unload cleanup: `app/src/plugin/uninstall.ts`
- Frontend exported `siyuan` module surface: `app/src/plugin/API.ts`
- Official TypeScript declarations: `petal/siyuan.d.ts` (`siyuan` npm 1.3.1)
- Kernel bridge from frontend plugins: `app/src/plugin/kernel.ts`
- Commands & keymaps: `app/src/plugin/commandAdapter.ts`, `app/src/plugin/keymap.ts`, `app/src/plugin/globalShortcut.ts`
- Dynamic editor toolbar items: `app/src/plugin/toolbarItem.ts`
- Breadcrumb buttons & custom blocks: `app/src/plugin/breadcrumbButton.ts`, `app/src/plugin/customBlockRender.ts`
- Editor insertion & doc tree menu: `app/src/plugin/insertContent.ts`, `app/src/plugin/openDocTreeMenu.ts`
- Custom tab navigation history: `app/src/plugin/tabHistory.ts`
- Settings window support: `app/src/plugin/Setting.ts`, `app/src/plugin/settingsApp.ts`
- Shared types & EventBus union: `app/src/types/index.d.ts`

## Baseline Toolchain

- Modern official samples target **Node.js >= 24** and **pnpm 11** (`pnpm install --frozen-lockfile`).
- TypeScript is preferred; the `siyuan` npm package (1.3.1 for SiYuan v3.9.1) provides type declarations only, not a local runtime.
- **Type-only exports (`petal/pull/60`)**: `Lute`, `Custom`, `Tab`, `Model`, and `EventBus` are type-only exports in `siyuan` — do not construct or import them as runtime values.
- **Workspace safety (from official `AGENTS.md`)**: keep your plugin source repo **outside all SiYuan workspaces** (installing a ZIP with the same plugin name overwrites the workspace plugin directory). Test in a separate, unsynced workspace with disposable notes; deliver `package.zip` for manual installation by default.

## Template Selection

| Use case | Recommended base |
| --- | --- |
| Maximum parity with official docs, tests (`node --test`), Webpack + TS + `AGENTS.md` | `siyuan-note/plugin-sample` |
| Faster rebuilds, symlink dev flow (`./dev`), LiveReload, Vite 8 + Svelte 5 + TS + `AGENTS.md` | `siyuan-note/plugin-sample-vite-svelte` |
| Vite + Vue 3 community template | `siyuan-note/plugin-sample-vite-vue` |

**Reuse official examples directly**: canonical, CI-tested examples for top bar `contextMenu`/custom elements, `addToolbarItem`, unified command contexts, `customBlockRenders`, `settingsWindow`/`openInWindow`, `loadPublishData`/`savePublishData`, `openColorPicker`, `openDatePicker`, multi-deck flashcard review, and `kernel.js` RPC/agent capabilities are already bundled verbatim under `assets/siyuan-source/plugin-sample/` (`src/index.ts`, `src/kernel.ts`, `AGENTS.md`) — inspect or adapt them directly instead of rewriting boilerplate from scratch.

**Relation to SiYuan's built-in `siyuan-plugin-development` skill**: since SiYuan v3.8.7 (`#20182`), SiYuan ships a built-in skill (`assets/siyuan-source/kernel/util/builtin_skills/siyuan-plugin-development/`) for its own internal AI agent (using SiYuan's internal `question` and `bazaar.*` tools, scoped to plain CommonJS frontend JS only). This skill reuses its official verification checklist (`references/verification.md`) and `plugin-sample/AGENTS.md` while covering external coding agents, TypeScript/Vite toolchains, `kernel.js`, `settingsWindow`, `publish`, and `bazaar` releases.

Note on frontend-only plugins initialized from either template: remove `src/kernel.ts`, kernel build configs/scripts, kernel RPC calls/listeners, and `plugin.json.kernels`, and verify no stale `kernel.js` remains at repo root or in `dist/` / `package.zip`.

## Typical Project Shape

- `src/`: plugin source code (`src/index.ts`, optional `src/kernel.ts`, `src/i18n/*.json`)
- `plugin.json`: plugin manifest
- `i18n/*`: packaged translation files (BCP 47 names like `en.json`, `zh-CN.json`)
- `kernel.js`: optional kernel-side plugin entry, only when `plugin.json.kernels` is present
- `icon.png` / `preview.png`: optional marketplace images declared via `icon` / `preview`
- `boot-appearances/`: optional startup appearance resources declared via `bootAppearances`
- `README*.md`: marketplace readme files (e.g. `README.md`, `README.zh-CN.md`)
- build output: `index.js` (single CommonJS entry — avoid dynamic JS chunk imports unless declared/handled properly), `index.css`, optional `kernel.js`, `dist/`, and `package.zip`

## Entry Pattern

```ts
import "./index.scss";
import { Plugin } from "siyuan";

export default class PluginSample extends Plugin {
  onload() {
    // Register commands, settings, storage, and non-layout listeners here.
  }

  onLayoutReady() {
    // Add top bar, status bar, dock, tab, or other layout-dependent UI here.
  }

  onunload() {
    // Clean up listeners, timers, observers, injected DOM, and kernel RPC bindings here.
  }
}
```

## Lifecycle Placement

### `onload()`
- Commands (`addCommand`), settings setup (`this.setting = new Setting(...)`), persistent storage reads (`loadData`), non-layout `eventBus` listeners, and kernel RPC bindings/state listeners.

### `onLayoutReady()`
- Layout-dependent UI: `addTopBar()`, `addStatusBar()`, docks, tabs, and DOM queries requiring the editor shell.

### `onDataChanged(reason?: "sync" | "overwrite")` (v3.8.3+ / v3.8.4+)
- Runs only after the plugin reaches Ready and mounting completes; pending notifications coalesce.
- `reason` is `"sync"` (cross-device sync merge) or `"overwrite"` (another frontend instance connected to the same kernel wrote plugin storage). The originating frontend is excluded from overwrite notifications (v3.8.4 `#19187`) to prevent loops, so saving code must update its own UI directly.
- If left unoverridden, SiYuan reloads the entire plugin on external storage changes.
- **Cache trap**: `loadData(name)` falls back to `this.data[name]` when a file is missing (HTTP 202) or a read fails. Inside `onDataChanged`, call `delete this.data[storageName]` before re-reading so a file deleted in another window cannot resurrect stale cached values. Do not unconditionally write defaults back on read failure.

### `onunload()` And `uninstall()`
- Clean up manual DOM nodes, timers, observers, window/document listeners, `this.kernel.rpc.bind()` handlers, and cancel in-flight async work (`AbortController`, ignore late responses after unload).
- Do NOT unconditionally save in-memory state in `onunload()` (can overwrite freshly synced data). Persist critical data when operations happen.
- `uninstall()` runs only when the user removes the plugin from the workspace — delete plugin storage explicitly there if appropriate, while preserving user data across normal disable/reload.

## Lifecycle Sequencing & Five-Second Teardown Budget

Each frontend process owns its own plugin instance. SiYuan runs `onload`, `onLayoutReady`, `onDataChanged`, `onunload`, and `uninstall` strictly in sequence and awaits returned Promises.

- Disabling, reloading, or uninstalling starts **one shared five-second removal budget**. Waiting for a pending `onload`, kernel init, `onLayoutReady`, or active `onDataChanged` consumes the same budget; the remainder is shared by `onunload` and (on uninstall) `uninstall`.
- After the deadline SiYuan stops waiting (timed-out Promises keep running detached, synchronous JS cannot be interrupted), invokes remaining teardown hooks once best-effort, then removes host-managed resources (top bar, status bar, docks, breadcrumb buttons, toolbar items, color/date pickers, commands, agent capabilities, style/SVG tags, kernel RPC socket).
- Closing a detached window or exiting SiYuan does not trigger frontend lifecycle hooks.

## Independent Desktop Settings Windows (v3.8.7+, `#20002`, `#21059`)

- Opt in via `"settingsWindow": true` in `plugin.json` to run an independent plugin instance inside native desktop built-in and plugin settings windows (desktop client only; browsers/mobile unaffected).
- Independently, `new Setting({ openInWindow: true })` opens a plugin's own `Setting` UI in a separate native desktop window (controls are adopted into that window, so keep direct element references rather than querying the main `document`).
- Detect settings-window execution with `document.body.classList.contains("body--settings")`. Note: `getFrontend()` returns `"desktop"` (NOT `"desktop-window"`, which is a detached document window).
- In a settings window instance, `addTopBar`, `addStatusBar`, `addDock`, `addCommand`, `addToolbarItem`, `addBreadcrumbButton`, `addTab`, `addFloatLayer`, and `addAgentCapability` do **not** register entries (most return `undefined`).
- If you override `openSetting()`, call `super.openSetting()` when `this.setting` exists so settings-window routing keeps working.

## Key Frontend Plugin API Additions (Up To SiYuan v3.9.1)

- **Storage & Public Snapshots**:
  - `loadData`, `saveData`, `removeData`: private storage under `/data/storage/petal/<plugin>/`. `saveData`/`removeData` reject with `{code: 410}` if disposed, `{code: 403}` in readonly/publish mode, `{code: 400}` on invalid name, or kernel error response (`#21891`).
  - `loadPublishData()` / `savePublishData(record)` (v3.8.4 `#18354`): separate public scalar snapshots (`string | number | boolean | null`, max 1 MiB) for publishing-service visitors; requires `plugin.json.publish.data` and separate admin grant. Rejects on 403/404 — never fall back to private storage.
- **Commands & Toolbars**:
  - `addCommand(cmd)`: supports unified execution context (`when?(ctx)`, `enabled?(ctx)`, `execute?(ctx)`) with `ICommandContext { source, focus, protyle, range, fileTree, dock }` (v3.8.3 `#19076`), plus `hotkeys?: string[]` (v3.8.4 `#19136`). Legacy `callback`/`editorCallback`/`fileTreeCallback`/`dockCallback`/`globalCallback` also receive `context` as last arg.
  - `addToolbarItem(item)` / `removeToolbarItem(name)` (v3.8.3 `#19083`): dynamically register/update/remove custom editor toolbar buttons with persistent user keymaps.
  - `addTopBar({ id?, icon?, element?, contextMenu?, title, position?, callback? })` / `removeTopBar(id)`: supports custom `HTMLElement` on desktop main window (v3.8.4 `#19330`) and synchronous `contextMenu(menu)` integrated with native visibility/reordering (v3.8.4 `#19305`).
  - `addBreadcrumbButton({ id, icon, title, callback })` / `removeBreadcrumbButton(id)` (v3.8.2+).
- **Editor & Protyle**:
  - `insertContent({ data, dataType?: "markdown" | "html", editor?, range? })` (v3.8.8 `#20566`): stable insertion at current or remembered selection with explicit status (`"inserted" | "no-editor" | "readonly" | "invalid-range" | "unsupported-range" | "unsupported-content" | "empty-content"`).
  - `protyle.trackRange(range, options)` / `resolveTrackedRange(handle)` / `releaseTrackedRange(handle)` (v3.8.3 `#19054`): track DOM ranges safely across async operations.
  - `protyle.setFullscreen(flag)` / `isFullscreen()` (v3.8.2+); `protyle.flushPendingTransactions()`.
  - **Removed in v3.8.8 (`#20614`)**: `Protyle.updateTransaction` was removed — use `protyle.updateTransactionElement(element, oldHTML)`.
  - `ProtyleMethod.tabsRender` added alongside existing renderers (v3.8.3+).
  - `customBlockRenders[type] = { render }` (v3.8.3 `#8418`): renders `;;;<plugin>/<type>` fenced blocks (`setContent` returns `false` in read-only mode or if content has standalone `;;;`; nested Protyle editors unsupported).
- **Custom Tab Navigation History (v3.9.1 `#22202`)**:
  - `pushNavigationHistory({ tabId, state })` / `replaceNavigationHistory({ tabId, state })` + `addTab({ onHistoryRestore(state, direction) })`: JSON-serializable in-memory back/forward history for open desktop custom plugin tabs.
- **Flashcard v2 Extensions (v3.9.0 `#10471`, `#19249`, `#19365`)**:
  - `openTab({ card: { type, id?, title?, reviewSetIDs?, cardIDs?, query?, reviewMode?: "normal" | "reinforcement" } })`.
  - `registerFlashcardType(options)` and `updateCards(options)` for custom review ordering.
  - New `eventBus` events: `flashcard-review-session-started`, `flashcard-review-card-shown`, `flashcard-review-answer-revealed`, `flashcard-review-rating-submitted`, `flashcard-review-rating-completed`, `flashcard-review-undone`, `flashcard-review-session-ended`.
- **Desktop Main Menu Rename (v3.8.12 `#21544`)**:
  - Button ID, `common-menu-open`/`common-menu-closed` event name, and constant renamed from `barWorkspace` → **`barMainMenu`** (`Constants.MENU_BAR_MAIN_MENU`).
- **Secrets, Variables, Agent Capabilities & Kernel Bridge**:
  - `getSecret(name)` / `getVariable(name)` (local admin only; never log or persist resolved secrets).
  - `addAgentCapability({ name, title?, description, inputSchema, outputSchema?, effects?, actionEffects?, handler })` (replaces removed `addAgentAction`; id is `plugin/frontend/<plugin>/<name>`).
  - `this.kernel.state` & `this.kernel.rpc.{call, notify, batch, bind, unbind}` — see [kernel-plugins.md](kernel-plugins.md).
- **Native Pickers, Dialogs & Dock Controls**:
  - `openColorPicker`, `openDatePicker`, `openAssetPicker`, `openDocTreeMenu`, `openInputDialog`, `openMobileSheetDialog`, `confirm(options)`, `Menu.toggle`, `toggleLeftDock`/`toggleRightDock`/`toggleBottomDock`, `isLeftDockVisible`/`isRightDockVisible`/`isBottomDockVisible`, `adjustEditorFontSize`/`setEditorFontSize` — see [ui-patterns.md](ui-patterns.md).
