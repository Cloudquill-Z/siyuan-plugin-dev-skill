# Using `@frostime/siyuan-plugin-kits`

Use this file when the project may benefit from `@frostime/siyuan-plugin-kits`, or when the codebase already imports it.

## Position It Correctly

This package is a convenience layer, not the platform definition. Keep the official Plugin API, `plugin.json`, and sample projects as the source of truth.

## Good Reasons To Add It

- share `plugin`, `app`, or `i18n` access across modules
- reduce boilerplate for settings management
- use small dialog helpers instead of hand-building modal DOM
- inject or remove styles safely
- reuse date, debounce, throttle, or DOM fragment helpers

## Do Not Add It By Default

Skip it when:

- the plugin is tiny and the stock API is enough
- adding a new dependency would complicate maintenance more than it helps
- the repository already has stable local abstractions that solve the same problem

## Common Helpers

- `registerPlugin(this)` in the entry file
- `thisPlugin()`, `app`, `i18n` for cross-module access
- `SettingUtils` for settings panels and persistence
- dialog helpers such as `simpleDialog`, `confirmDialog`, `inputDialog`
- style helpers such as `updateStyle` and `removeStyleDom`

## Example Pattern

```ts
import { Plugin } from "siyuan";
import { registerPlugin } from "@frostime/siyuan-plugin-kits";

export default class MyPlugin extends Plugin {
  onload() {
    registerPlugin(this);
  }
}
```

Once registered, other modules can import shared helpers from the kit instead of threading the plugin instance manually.
