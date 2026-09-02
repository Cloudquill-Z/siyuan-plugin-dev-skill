---
name: siyuan-plugin-dev
description: Use when creating, modifying, debugging, packaging, or publishing SiYuan Note plugins, including frontend Plugin API work, kernel.js kernel plugins, JSON-RPC bridges, agent capabilities, custom block renderers, editor breadcrumb buttons, startup appearances, plugin.json compatibility fields, native UI surfaces, @frostime/siyuan-plugin-kits helpers, package.zip releases, and bazaar listing requirements.
---

# Siyuan Plugin Dev

## Overview

Build SiYuan Note plugins against the platform's real constraints instead of inventing a generic web-app workflow. Treat the official frontend `Plugin` API, kernel-side `kernel.js` runtime, official samples, and manifest/package requirements as the baseline; use community guides and `@frostime/siyuan-plugin-kits` only as accelerators.

## Workflow

1. Classify the request before touching code:
   - New plugin scaffold
   - Feature or bugfix in an existing plugin
   - UI addition or settings work
   - Kernel plugin, JSON-RPC, agent capability, storage watcher, or private route work
   - Frontend/kernel bridge work
   - Packaging, release, or bazaar readiness
   - API or lifecycle lookup

2. Read local context first. For existing plugins, open these files before proposing changes:
   - `plugin.json`
   - `package.json`
   - `src/index.ts` or the actual plugin entry file
   - `kernel.js` or kernel-plugin source if `plugin.json` has `kernels`
   - build config (`vite.config.*`, `webpack.config.*`, scripts)
   - i18n files and any existing settings/storage code
   - When matching native SiYuan behavior, read [references/source-map.md](references/source-map.md) and inspect the bundled official source snapshot.

3. Pick the lightest valid foundation:
   - Prefer the official `plugin-sample` when compatibility and API parity matter most.
   - Prefer `plugin-sample-vite-svelte` when the user explicitly wants a faster DX, live rebuilds, symlink-based development, or Svelte UI.
   - Add a kernel plugin only when the feature needs long-running kernel-side work, authenticated local HTTP/WebSocket/SSE handling, agent capability registration, storage watching, or a frontend-to-kernel JSON-RPC bridge.
   - Add `@frostime/siyuan-plugin-kits` only when it clearly removes boilerplate for settings, dialogs, plugin instance access, style injection, or common helpers.

4. Implement against SiYuan-specific rules:
   - Frontend plugin entry classes must extend `Plugin`.
   - Put frontend startup registration in `onload()`.
   - Put cleanup of listeners, timers, observers, injected DOM, and transient state in `onunload()`.
   - Put `addTopBar()`, `addStatusBar()`, and other layout-dependent work in `onLayoutReady()`.
   - Use `this.kernel.rpc.call`, `notify`, `batch`, `bind`, and `unbind` only when a running kernel plugin exists for the same plugin name.
   - Prefer native-feeling UI mount points such as top bar, status bar, settings, dock, and tab instead of ad hoc overlays.
   - Prefer theme-aware styling with `--b3-*` variables and existing utility classes before custom CSS.

5. Validate packaging and release assumptions before claiming success:
   - `plugin.json` fields are coherent with the repository and target environments.
   - `backends`, `frontends`, and `kernels` match the APIs actually used.
   - required package files exist or are intentionally out of scope
   - the build/package emits `index.js`, `index.css`, `kernel.js` when used, and a releasable `package.zip` when release work is requested
   - release steps match GitHub Releases and, for a first publish, bazaar onboarding

## Quick Reference

| Task | Read first | Verify next |
| --- | --- | --- |
| New plugin | [references/startup-lifecycle.md](references/startup-lifecycle.md) | `plugin.json`, entry file, build output |
| Existing plugin change | `plugin.json`, entry file, build config | lifecycle placement, UI mount point, storage |
| UI work | [references/ui-patterns.md](references/ui-patterns.md) | theme variables, native classes, cleanup |
| Native behavior or official feature parity | [references/official-feature-patterns.md](references/official-feature-patterns.md) and [references/source-map.md](references/source-map.md) | search official source before inventing patterns |
| Kernel plugin or RPC work | [references/kernel-plugins.md](references/kernel-plugins.md) | `kernels`, `kernel.js`, RPC names, cleanup |
| Manifest/package work | [references/manifest-packaging.md](references/manifest-packaging.md) | required fields, BCP 47 locales, env targets, package contents |
| Startup appearance | [references/startup-appearances.md](references/startup-appearances.md) | `bootAppearances`, `boot.json` validation, package contents |
| Optional helper adoption | [references/plugin-kits.md](references/plugin-kits.md) | dependency tradeoff, import pattern |
| Publish/bazaar | [references/publish-bazaar.md](references/publish-bazaar.md) | version, release asset, bazaar steps |

## Decision Rules

- Prefer official docs and official sample code over community summaries.
- For feature parity with SiYuan's own UI or editor behavior, search the bundled source snapshot before inventing abstractions.
- Treat the leolee guide as a UI and practice supplement, not the canonical source of truth for lifecycle or manifest semantics.
- Do not invent unsupported `plugin.json` fields or undocumented Plugin API methods.
- Do not assume a frontend plugin can access Node/Electron directly; use SiYuan APIs and gate frontend/backend compatibility explicitly.
- Do not add a kernel plugin just to call ordinary `/api/*` endpoints from the frontend.
- Do not assume Svelte, Vite, or `@frostime/siyuan-plugin-kits` is already in the project.
- Do not ship a custom-looking interface when native SiYuan classes and variables would integrate better.
- Do not claim bazaar readiness without checking required files and the release artifact.

## Minimal Entry Pattern

Use this when a request needs a bare plugin entry skeleton and the repo does not already define one:

```ts
import "./index.scss";
import { Plugin } from "siyuan";

export default class MyPlugin extends Plugin {
  async onload() {
    // Register commands, settings, storage, and non-layout listeners here.
  }

  onunload() {
    // Remove listeners, timers, observers, or injected DOM here.
  }

  onLayoutReady() {
    // Add top bar, status bar, dock, tab, or other layout-dependent UI here.
  }
}
```

## Reference Map

- Read [references/startup-lifecycle.md](references/startup-lifecycle.md) for scaffolding, entry points, lifecycle hooks, and template choice.
- Read [references/source-map.md](references/source-map.md) to locate bundled official SiYuan source files and use `scripts/search-siyuan-source.py`.
- Read [references/official-feature-patterns.md](references/official-feature-patterns.md) before implementing settings, menus, dialogs, dock/tab, Protyle, API, or kernel features that should mirror official behavior.
- Read [references/kernel-plugins.md](references/kernel-plugins.md) for `kernel.js`, JSON-RPC, agent capabilities, private routes, kernel storage, and frontend bridges.
- Read [references/manifest-packaging.md](references/manifest-packaging.md) for `plugin.json`, environment targeting, and release artifact contents.
- Read [references/ui-patterns.md](references/ui-patterns.md) for native UI integration and common Plugin API surfaces.
- Read [references/plugin-kits.md](references/plugin-kits.md) before adding `@frostime/siyuan-plugin-kits`.
- Read [references/publish-bazaar.md](references/publish-bazaar.md) when the task includes versioning, GitHub Releases, or first-time bazaar submission.
- Read [references/startup-appearances.md](references/startup-appearances.md) when the task includes a custom startup screen (`bootAppearances` / `boot.json`).

## Common Mistakes

- Treating a SiYuan plugin like a generic SPA and ignoring `Plugin` lifecycle hooks.
- Building a custom UI or editor behavior without checking the official source patterns bundled with this skill.
- Putting `addTopBar()`, `addStatusBar()`, docks, or layout-sensitive DOM work in `onload()` when it should wait for `onLayoutReady()`.
- Relying on teardown hooks to finish long async work; disable/reload/uninstall share a five-second removal budget, after which hooks keep running detached.
- Using the removed kernel `siyuan.mcp.registerTool()` or frontend `addAgentAction()` APIs instead of `siyuan.agent.registerCapability()` / `addAgentCapability()`.
- Using legacy `zh_CN`/`en_US` locale keys or filenames instead of BCP 47 tags (`zh-CN`, `README.zh-CN.md`).
- Forgetting that kernel plugins require `plugin.json.kernels` plus `kernel.js`, and are skipped when incompatible or marketplace trust/plugins are disabled.
- Binding kernel RPC methods without unbinding/clearing lifecycle-sensitive state or documenting frontend method names.
- Editing UI without checking native class names, theme variables, and mobile/desktop frontend targets.
- Updating code without synchronizing `plugin.json` version, `minAppVersion`, or supported `frontends`/`backends`/`kernels`.
- Recommending `@frostime/siyuan-plugin-kits` for tasks that only need the stock Plugin API.
