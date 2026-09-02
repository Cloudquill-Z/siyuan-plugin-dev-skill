# Startup And Lifecycle

Use this file when the task is starting a plugin, locating the real entry point, or deciding which lifecycle hook should own a change.

## Source Anchors From Current SiYuan Source

- Frontend plugin API: `app/src/plugin/index.ts`
- Frontend loader and lifecycle order: `app/src/plugin/loader.ts`
- Lifecycle sequencing semantics: `app/src/plugin/lifecycle.ts`
- Frontend unload cleanup: `app/src/plugin/uninstall.ts`
- Frontend exported `siyuan` module surface: `app/src/plugin/API.ts`
- Kernel bridge from frontend plugins: `app/src/plugin/kernel.ts`
- Breadcrumb button registry: `app/src/plugin/breadcrumbButton.ts`, `app/src/plugin/breadcrumbButtonRegistry.ts`
- Custom block renderers: `app/src/plugin/customBlockRender.ts`
- Shared plugin/event/kernel types: `app/src/types/index.d.ts`

## Baseline Toolchain

- Use Node.js plus `pnpm`.
- TypeScript is preferred because the `siyuan` package mainly provides type declarations.
- Treat the `siyuan` npm package as a type and API surface reference, not as a full local runtime.

## Template Selection

| Use case | Recommended base |
| --- | --- |
| Maximum parity with official docs and simplest baseline | `siyuan-note/plugin-sample` |
| Faster rebuilds, symlink-based dev flow, or Svelte UI | `siyuan-note/plugin-sample-vite-svelte` |

Default to the official sample unless the user explicitly benefits from the Vite workflow.

## Typical Project Shape

- `src/`: plugin source code
- `plugin.json`: plugin manifest
- `i18n/*`: translation files
- `kernel.js`: optional kernel-side plugin entry, only when `plugin.json.kernels` is present
- `icon.png`: optional marketplace icon (160x160 recommended), declared via the `icon` field
- `preview.png`: optional marketplace preview (1024x768 recommended), declared via the `preview` field
- `boot-appearances/`: optional startup appearance resources declared via `bootAppearances` in `plugin.json`
- `README*.md`: marketplace readme files
- build output: `index.js`, `index.css`, optional `kernel.js`, `dist/`, and often `package.zip`

## Entry Pattern

```ts
import "./index.scss";
import { Plugin } from "siyuan";

export default class PluginSample extends Plugin {
  onload() {
    console.log("Hello World!");
  }
}
```

The exported class is the plugin entry. Build changes around that class first before adding extra abstractions.

## Lifecycle Placement

### `onload()`

Use for startup registration:

- commands
- settings wiring
- persistent storage load
- event listeners that do not depend on the full layout tree
- kernel RPC bindings or state listeners that do not need mounted UI

### `onunload()`

Use for cleanup:

- DOM nodes injected manually
- timers and intervals
- mutation observers
- global or window listeners
- kernel RPC notification handlers registered with `this.kernel.rpc.bind`
- agent actions or external registrations not automatically tracked by SiYuan
- disposable plugin state that should not survive disable/reload

### `onLayoutReady()`

Use when work depends on the app layout already existing:

- targeting mounted tabs, docks, or panes
- DOM queries that fail before layout initialization
- UI flows that must attach after the editor shell is ready
- `addTopBar()` and `addStatusBar()`; current changelog moved these from `onload()` to `onLayoutReady()`

## Frontend Runtime Facts

The frontend loader evaluates bundled plugin JS, checks that the default export extends `Plugin`, constructs it with `{app, displayName, name, i18n}`, awaits `plugin.onload()`, initializes `plugin.kernel`, and later calls `plugin.onLayoutReady()`.

On unload, SiYuan calls `plugin.onunload()`, destroys the kernel RPC WebSocket bridge, unregisters plugin agent actions, removes top bar/status bar/dock UI, removes injected icon SVG and plugin style tags, updates Protyle toolbar state, and unregisters global shortcuts.

## Lifecycle Sequencing Semantics

Each frontend process owns its own plugin instance. SiYuan runs `onload`, `onLayoutReady`, `onDataChanged`, `onunload`, and `uninstall` for the same plugin strictly in sequence and awaits a returned Promise before entering the next phase.

- `onload` and `onunload` describe whether the plugin is running in the current frontend; `uninstall` runs only when the plugin is removed from the workspace; `onLayoutReady` runs at most once after `onload` and kernel initialization complete.
- `onDataChanged` runs only after the plugin reaches the Ready state and mounting completes, and pending notifications are coalesced. If the plugin leaves the base implementation unchanged, SiYuan reloads the whole plugin instead of invoking the empty callback.
- Disabling, reloading, or uninstalling starts one shared five-second removal budget. Waiting for a pending `onload`, kernel initialization, `onLayoutReady`, or active `onDataChanged` consumes the same budget; the remainder is shared by `onunload` and, for an actual uninstall, `uninstall`.
- After the deadline SiYuan stops waiting: a timed-out hook may continue running in the background, but each remaining teardown hook is still invoked exactly once on a best-effort basis before host-managed resources are removed and the kernel connection is destroyed.
- Closing a standalone window or exiting SiYuan does not trigger frontend plugin lifecycle hooks.

Guidelines for hooks:

- Keep hooks short and avoid unbounded waits.
- Make `onunload` and `uninstall` idempotent and safe when only part of the plugin state was initialized.
- Cancel pending work with a plugin-owned mechanism such as `AbortController`, and check cancellation after each asynchronous boundary before touching the DOM or plugin APIs.
- Persist essential data when the operation happens instead of relying on a teardown hook to finish. In `uninstall`, delete plugin data explicitly (the sample removes its `saveData` storage there).

## Frontend API Additions To Check

- `this.kernel.state`: frontend view of a same-name kernel plugin state.
- `this.kernel.rpc.call.methodName(...)`: JSON-RPC request/response call into `kernel.js`.
- `this.kernel.rpc.notify.methodName(...)`: JSON-RPC notification into `kernel.js`.
- `this.kernel.rpc.batch(...)`: batch JSON-RPC calls.
- `this.kernel.rpc.bind(method, handler)` / `unbind(method, handler)`: receive kernel-plugin broadcast notifications.
- `this.getSecret(name)` and `this.getVariable(name)`: read configured secret/variable values on the frontend runtime; avoid logging secrets.
- `this.addAgentCapability({name, description, inputSchema, handler, ...})`: expose a frontend plugin capability to SiYuan's agent system. Replaces the retired `addAgentAction`; capability ids look like `plugin/frontend/<plugin>/<name>`. The kernel-side equivalent is `siyuan.agent.registerCapability()`.
- `this.addBreadcrumbButton({id, icon, title, callback})` / `this.removeBreadcrumbButton(id)`: add custom buttons to the editor breadcrumb bar (SiYuan v3.8.2+). `icon` must be an svg symbol id or an `<svg>` tag.
- `this.customBlockRenders[type] = {render}`: register a custom block renderer. The Markdown form is `;;;<plugin-name>/<type>` fenced by `;;;`, with the plugin name and block type URI-encoded separately. The renderer receives `{element, content, setContent}`, must only modify the provided mount element, persists data through `setContent` (returns `false` in read-only mode), and may return a cleanup function. Requires a recent SiYuan (plugin-sample 0.5.1 sets `minAppVersion` 3.8.3).
- `this.addTopBar({..., id})` and `this.removeTopBar(id)`: top bar entries now support explicit ids and removal (SiYuan v3.8.2+).
- Protyle instance `setFullscreen(flag)` / `isFullscreen()` (SiYuan v3.8.2+).
- Event bus additions: `open-link` (intercept hyperlink opening), `before-upload-assets` (intercept asset uploads), `before-search-results-render` (process search results before rendering), `#commonMenu` entries, plus `open-menu-breadcrumbmore`. Event bus subscriptions are on-demand and cleaned up on unload.

## Practical Development Notes

- Community Vite templates support `pnpm run dev` for watch builds and symlink-based iteration.
- A plain `pnpm run build` should still be the default verification path before release work.
- If type definitions feel stale, updating the `siyuan` dependency may be necessary because the package is frequently used as a declaration source.
- If a task involves kernel runtime behavior, read [kernel-plugins.md](kernel-plugins.md) before editing the frontend bridge.
