# Manifest And Packaging

Use this file when editing `plugin.json`, scoping compatibility and `minAppVersion`, configuring `settingsWindow` / `publish` / `bootAppearances`, or preparing `package.zip`.

## Canonical `plugin.json` Shape (SiYuan v3.9.1)

```json
{
  "name": "plugin-name",
  "author": "Author",
  "url": "https://github.com/owner/repo",
  "version": "0.1.0",
  "minAppVersion": "3.8.5",
  "backends": ["all"],
  "frontends": ["all"],
  "kernels": ["all"],
  "settingsWindow": false,
  "disabledInPublish": false,
  "publish": {
    "resources": [],
    "data": []
  },
  "bootAppearances": [],
  "displayName": {
    "default": "Plugin Name",
    "zh-CN": "插件名称"
  },
  "description": {
    "default": "Short description",
    "zh-CN": "简短描述"
  },
  "readme": {
    "default": "README.md",
    "zh-CN": "README.zh-CN.md"
  },
  "icon": "icon.png",
  "preview": "preview.png",
  "funding": {
    "openCollective": "",
    "patreon": "",
    "github": "",
    "custom": [],
    "links": [{ "label": "Sponsor", "url": "https://example.com" }]
  },
  "keywords": []
}
```

Omit optional fields you do not use (`kernels`, `settingsWindow`, `publish`, `bootAppearances`, `icon`, `preview`).

## Field Rules

- `name`: must match the GitHub repository name for bazaar listing and the installed plugin folder name (`IsValidInstalledPackage`). Must be a safe cross-platform directory name (1–255 UTF-8 chars; cannot start/end with `.` or space; no `..` or `<>&'":/\|?*`; no Windows reserved names `CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`).
- `url`: repository URL, usually GitHub.
- `version`: semver, aligned with `package.json` and the GitHub Release tag.
- `minAppVersion`: tie accurately to the newest SiYuan APIs actually required (see table below). Do not guess from the installed `siyuan` npm version alone.
- `backends`: `windows`, `linux`, `darwin`, `docker`, `android`, `ios`, `harmony`, `all`.
- `frontends`: `desktop`, `desktop-window`, `mobile`, `browser-desktop`, `browser-mobile`, `all`.
- `kernels`: same values as `backends`; include **only** when the plugin ships `kernel.js`. Missing or empty `kernels` means the frontend installs normally, while `kernel.js` will not start.
- `settingsWindow` (boolean, SiYuan **3.8.7+**): opt in to run an independent plugin instance inside native desktop built-in and plugin settings windows. Omitted or `false` skips loading in settings windows without affecting normal frontends.
- `disabledInPublish` (boolean, default `false`): when `true`, disables the plugin in the publishing service (hides the publish toggle and data-grant button).
- `publish` (SiYuan **3.8.4+**, directory entries **3.8.6+**):
  - `publish.resources`: extra frontend files available to publishing-service visitors (`index.js`, `index.css`, and direct `i18n/*.json` are implicit). Exact relative file paths (`"images/logo.png"`) or recursive directory paths ending in `/` (`"fonts/"`, requires `minAppVersion >= 3.8.6`). Max 4,096 entries; no wildcards, `..`, `%`-encoding, symlinks, `plugin.json`, or `kernel.js`. Keep private files outside published directories.
  - `publish.data`: public scalar field names (ASCII letters/digits/`_`/`-`, <= 128 chars, max 128 fields) exposed via `savePublishData` / `loadPublishData` after explicit admin grant. Values must be `string | number | boolean | null` (max 1 MiB snapshot). See `docs/PLUGIN-PUBLISH.md`.
- `bootAppearances` (string[], SiYuan **3.8.2+**): startup appearance IDs under `boot-appearances/<id>/` — see [startup-appearances.md](startup-appearances.md).
- `displayName`, `description`, `readme`: plain-text/filename maps keyed by [BCP 47](https://tools.ietf.org/html/bcp47) tags (`default` required; e.g. `zh-CN`, `zh-TW`, `en`, `ja`, `pt-BR`). Requires SiYuan `3.7.0`+ for BCP 47 lookup (older versions fall back to `default`). Avoid legacy `zh_CN` / `en_US`.
- `icon` / `preview`: optional package-root filenames. PNG, JPEG, WebP, or AVIF (SVG unsupported). Max 64 KiB for `icon` (recommended 160x160), max 512 KiB for `preview` (recommended 1024x768). To omit, remove both the field and legacy `icon.png`/`preview.png`; an empty string is invalid.
- `funding`: `openCollective`, `patreon`, `github`, `custom` (URL list), and `links` (`{"label", "url"}`). Dangerous schemes (`javascript:`, `data:`, `file:`, `vbscript:`, `blob:`) are rejected. Note: SiYuan v3.9.1 (`#22235`) hides donation/sponsorship UI on iOS/iPadOS.
- `keywords`: supplements marketplace search beyond `name`, `author`, `displayName`, and `description`.
- **Forbidden manifest fields**: do NOT add `deprecated`, `deprecatedReason`, `choices`, `created`, or `bazaarVersionUnsupported` in `plugin.json` — SiYuan strips them on parse (`parsePackageJSONData`). Deprecation is controlled exclusively by `siyuan-note/bazaar/deprecated.json`.

## Feature-To-`minAppVersion` Quick Guide

| Feature used | Minimum `minAppVersion` |
| --- | --- |
| BCP 47 locale keys (`zh-CN`, `README.zh-CN.md`) | `3.7.0` |
| `addBreadcrumbButton`, `addTopBar({ id })`/`removeTopBar`, `Protyle.setFullscreen`, `bootAppearances` | `3.8.2` |
| `customBlockRenders`, `addToolbarItem`/`removeToolbarItem`, unified `ICommand` context (`when`/`enabled`/`execute`), `protyle.trackRange`, `onDataChanged` cross-frontend | `3.8.3` |
| `publish.resources` (files) & `publish.data` (`loadPublishData`/`savePublishData`), `addTopBar({ element, contextMenu })`, `openInputDialog`, multi-shortcut commands | `3.8.4` |
| `publish.resources` directory entries ending in `/`, `openAssetPicker` | `3.8.6` |
| `settingsWindow: true`, `new Setting({ openInWindow: true })`, Web Crypto & Web APIs (`TextEncoder`/`AbortController`/`FormData`/Streams) in `kernel.js` | `3.8.7` |
| `insertContent`, `Menu.toggle`, compact mode `--b3-ui-*`, (`Protyle.updateTransaction` removed) | `3.8.8` |
| `/` allowed in document titles (avoid splitting `hpath` on `/`) | `3.8.9` |
| `openDocTreeMenu`, rich document titles | `3.8.10` |
| `openColorPicker`, `openDatePicker`, 32 MiB kernel JSON contract limit | `3.8.11` |
| Desktop main menu renamed `barWorkspace` → `barMainMenu` | `3.8.12` |
| Flashcard v2 (`openTab({ card: { reviewSetIDs, cardIDs, query, reviewMode } })`, `registerFlashcardType`, `flashcard-review-*` events) | `3.9.0` |
| Custom tab navigation history (`pushNavigationHistory`, `replaceNavigationHistory`, `onHistoryRestore`), opt-in `mobileSheet` for `confirm`/`openInputDialog`/`openMobileSheetDialog` | `3.9.1` |

When a feature is optional and guarded at runtime (e.g. `settingsWindow: true` or feature-detecting `openColorPicker`), you can keep a lower `minAppVersion` with a fallback path.

## Environment Targeting

- Missing `backends` or `frontends` is treated as `all`.
- Missing `kernels` is treated as "no compatible kernel plugin" (`kernel.js` is not started).
- Keep `frontends`, `backends`, and `kernels` no broader than what the plugin actually supports and tests.
- Symlinks / Windows junctions inside `data/plugins/<name>` are rejected in publishing service mode.

## Required `package.zip` Contents

A release-ready `package.zip` must contain at the archive root:

- `plugin.json`
- `index.js`
- `index.css`
- `README*.md` matching every entry in `plugin.json.readme` (include relative README images in `package.zip` for offline display)
- `i18n/*.json` (only if the plugin ships translations)
- `kernel.js` **only** when `plugin.json.kernels` is declared (frontend-only archives MUST NOT contain a stale `kernel.js`)
- `icon` and `preview` files if declared
- `boot-appearances/*` if `bootAppearances` is declared
- any extra frontend assets declared in `publish.resources`

Exclude `.git/`, `node_modules/`, credentials, private keys, test data, and build caches.

## Packaging Checks

- Stop `pnpm run dev` before building `package.zip` so watch builds do not collide with production output.
- Build from a clean output directory and verify root-level files inside `package.zip`.
- Verify `plugin.json.version`, `package.json.version`, and the planned GitHub Release tag match.
- Verify `backends`, `frontends`, `kernels`, `minAppVersion`, and `publish` declarations match the code actually shipped.
