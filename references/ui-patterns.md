# UI Patterns

Use this file when adding visible plugin UI, choosing a mount point, or aligning styling with SiYuan.

## Prefer Native Integration

Use native Plugin API surfaces before custom overlays:

- `addTopBar()` / `removeTopBar(id)`: quick actions and globally visible triggers; pass an explicit `id` when the entry must be removable later
- `addStatusBar()`: passive status or compact controls
- `addBreadcrumbButton()`: editor breadcrumb actions scoped to the current editor
- `openSetting()`: plugin configuration entry
- `addCommand()`: keyboard or command palette integration
- `addDock()`: richer persistent side panels
- `addTab()`: full custom work areas
- `Dialog` and `Menu`: focused interaction flows
- `addAgentCapability()`: agent-callable frontend capabilities when the plugin intentionally exposes automation
- `customBlockRenders`: custom block renderers for `;;;<plugin>/<type>` fenced blocks

## Mount Point Selection

| Need | Prefer |
| --- | --- |
| Small global trigger | top bar |
| Passive state or compact action | status bar |
| Editor-scoped action | breadcrumb button via `addBreadcrumbButton()` |
| User configuration | settings |
| Persistent sidebar-style tool | dock |
| Large custom workspace | tab |
| Custom rendered block in content | `customBlockRenders` |
| Agent-accessible local UI action | `addAgentCapability()` |

If the request can fit a smaller native surface, do not jump straight to a complex dock or full-screen panel.

## Lifecycle Placement

- Add top bar and status bar UI in `onLayoutReady()` so the shell exists.
- Add commands, settings objects, storage reads, and non-layout event handlers in `onload()`.
- Remove global listeners, observers, timers, manually inserted DOM, and `this.kernel.rpc.bind()` handlers in `onunload()`.
- SiYuan automatically removes tracked top bar/status bar/dock elements, breadcrumb buttons, plugin style tags, icon SVG, and registered agent capabilities during unload; still clean up anything registered outside Plugin helpers.

## Styling Rules

- Prefer `--b3-*` CSS variables for colors, typography, and spacing hooks.
- Reuse built-in utility classes such as `fn__*` and `ft__*` when they solve layout or text needs.
- Mimic native settings layouts and class patterns before introducing custom design systems.
- Keep custom CSS theme-aware. Avoid hardcoded colors that break dark/light themes.

## Settings UI

For settings-like screens, mirror the native pattern:

- labeled rows
- concise helper text
- standard input and button classes
- save actions wired to plugin storage

## Data And API Split

- Use Plugin front-end APIs for UI registration, storage helpers, and integration with the editor shell.
- Use kernel API calls for data operations, queries, notebook/file actions, and other back-end behavior.
- Use `this.kernel.rpc.*` only for a same-name kernel plugin in `kernel.js`; use ordinary `fetchPost`/kernel HTTP APIs for normal data operations.
- Use `getSecret()`/`getVariable()` or kernel-side `siyuan.secrets.resolve()`/`siyuan.vars.resolve()` for configured values; never persist or log resolved secrets.
- Do not blur these layers when diagnosing failures.
