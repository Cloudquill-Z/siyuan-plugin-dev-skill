# Using `@frostime/siyuan-plugin-kits`

Use this file when evaluating whether a project benefits from `@frostime/siyuan-plugin-kits` (baseline **v1.8.0**, 2026-12-09), or when the codebase already imports it.

## Position It Correctly

`@frostime/siyuan-plugin-kits` is a community convenience layer, not the platform definition. Keep the official `siyuan` Plugin API, `plugin.json`, and official samples as the source of truth.

## Re-Evaluate Against Modern Stock SiYuan APIs (v3.8.4–v3.9.1)

Since SiYuan v3.8.4–v3.9.1, several capabilities that previously pushed developers toward helper kits are now built into `"siyuan"` directly:
- `openInputDialog`, `confirm(options)` (with async confirm + mobile bottom sheet), `openMobileSheetDialog`
- `openColorPicker`, `openDatePicker`, `openAssetPicker`, `openDocTreeMenu`
- `insertContent` for stable editor insertion

Do **not** install `@frostime/siyuan-plugin-kits` solely for a simple input/confirm dialog if the stock API already satisfies the plugin's `minAppVersion`.

## Good Reasons To Add It

- Share `plugin`, `app`, and `i18n` cleanly across many modules (`registerPlugin(this)`, `thisPlugin()`, `app`, `i18n`).
- Reduce boilerplate for rich settings persistence and schema defaults (`SettingUtils`, `deepMerge`).
- Reuse typed wrappers around SiYuan HTTP APIs (`api.ts`), daily notes (`dailynote.ts`), `SiYuanDate` / timestamp formatting, `PromiseLimitPool`, `debounce`/`throttle`, `html2ele`/`html2frag`, `translateHotkey`, or `<style>` injection (`updateStyle`/`removeStyleDom`).

## Version Compatibility Notes (v1.8.0)

- `createDailynote(boxId, date?)` (alias `createDiary`):
  - On SiYuan kernel **>= 3.8.7**, delegates arbitrary dates directly to the kernel (renders templates and reuses existing daily notes using kernel rules).
  - On kernels **< 3.8.7**, non-today dates use a manual fallback where template `now` uses system time and template doc-level attributes are not written.
  - **Breaking change in v1.8.0**: `content` and `appId` parameters were removed from `createDailynote` — create the daily note first, then append blocks if custom content is needed.

## Do Not Add It By Default

Skip it when:
- The plugin is small and the stock `siyuan` API is sufficient.
- Adding a third-party dependency complicates maintenance or bundle size more than it helps.
- The repository already has clean local helpers for the same tasks.

## Minimal Registration Pattern

```ts
import { Plugin } from "siyuan";
import { registerPlugin } from "@frostime/siyuan-plugin-kits";

export default class MyPlugin extends Plugin {
  onload() {
    registerPlugin(this);
  }
}
```
