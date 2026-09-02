# Manifest And Packaging

Use this file when editing `plugin.json`, scoping compatibility, or preparing release artifacts.

## Canonical `plugin.json` Shape

```json
{
  "name": "plugin-name",
  "author": "Author",
  "url": "https://github.com/owner/repo",
  "version": "0.1.0",
  "minAppVersion": "3.8.3",
  "backends": ["all"],
  "frontends": ["all"],
  "kernels": ["all"],
  "disabledInPublish": false,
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

## Field Rules

- `name`: must match the repository name when publishing publicly; avoid collisions with existing bazaar plugins.
- `url`: repository URL, usually GitHub.
- `version`: follow semver and keep it aligned with the release tag.
- `minAppVersion`: do not lower or raise casually; tie it to APIs actually used. The official sample is at `3.8.3` (plugin-sample 0.5.1). Note that BCP 47 locale keys require SiYuan `3.7.0`+; older versions fall back to the `default` locale.
- `backends`: choose from `windows`, `linux`, `darwin`, `docker`, `android`, `ios`, `harmony`, `all`.
- `frontends`: choose from `desktop`, `desktop-window`, `mobile`, `browser-desktop`, `browser-mobile`, `all`.
- `kernels`: choose from the same backend values; include only when the plugin ships `kernel.js`. Missing or empty `kernels` means the frontend plugin may install, but the kernel plugin is considered incompatible and will not start.
- `displayName`, `description`, `readme`: multilingual objects keyed by [BCP 47](https://tools.ietf.org/html/bcp47) tags (`zh-CN`, `zh-TW`, `en`, `ja`, `pt-BR`, ...). The legacy underscore form (`zh_CN`) was migrated in plugin-sample v0.4.8; use hyphenated tags. At minimum provide `default`; Chinese and English are strongly recommended for bazaar-facing plugins. Readme files follow the same tag convention, e.g. `README.zh-CN.md`.
- `icon`: optional marketplace icon filename at the package root. PNG, JPEG, WebP, or AVIF, at most 64 KiB, recommended 160x160.
- `preview`: optional marketplace preview filename at the package root. PNG, JPEG, WebP, or AVIF, at most 512 KiB, recommended 1024x768. SVG is unsupported for both images. To omit an image, remove the field and the legacy `icon.png`/`preview.png` file; an empty field value is invalid.
- `readme`: relative images in marketplace readmes load from `package.zip` when present; otherwise the online marketplace falls back to the matching GitHub Release. Include them in `package.zip` for offline use.
- `funding`: `openCollective`, `patreon`, `github`, `custom` (plain URL list), and `links` (labeled custom links, `{"label": "...", "url": "..."}`).
- `keywords`: search keyword list used by marketplace search, supplementing `name`, `author`, `displayName`, and `description`.
- `disabledInPublish`: disables the plugin when the publish service is used; defaults to false.

## Environment Targeting

Be explicit. Do not leave `all` in place if the plugin truly depends on desktop-only UI, browser-only behavior, or unsupported mobile interactions.

Current source behavior:

- Missing `backends` or `frontends` is treated like compatible with all targets.
- Missing `kernels` is different: it is treated as "no compatible kernel plugin" so `kernel.js` is not started.
- Kernel plugins are also skipped when marketplace plugins are disabled, bazaar trust has not been granted, the plugin is disabled, `kernel.js` is absent, or the current backend is not listed in `kernels`.

## Required Release Artifact Contents

A release-ready `package.zip` should include at least:

- `i18n/*` (only when the plugin ships language files)
- the image files declared by `icon` and `preview` (optional)
- `index.css`
- `index.js`
- `kernel.js` when `plugin.json.kernels` is present and kernel runtime is part of the feature
- `plugin.json`
- `README*.md` matching the `readme` entries
- `boot-appearances/*` when `plugin.json.bootAppearances` is declared (optional)

If any file is missing, explain why the plugin is intentionally not bazaar-ready yet.

## Startup Appearances

A plugin can provide startup appearances (SiYuan v3.8.2+, issue 18972) without running plugin code at startup. Declare appearance IDs in `plugin.json` and ship one directory per appearance:

```json
{ "bootAppearances": ["sunrise"] }
```

```text
boot-appearances/
└── sunrise/
    ├── boot.json
    ├── style.css
    └── assets/...
```

See [startup-appearances.md](startup-appearances.md) for the `boot.json` schema and the validation rules.

## Packaging Checks

- Build emits `index.js` and `index.css`.
- Kernel-plugin builds or package scripts copy `kernel.js` to the package root when used.
- The package process includes static files instead of only compiled code.
- Readme filenames match the `readme` entries in `plugin.json`.
- `icon`/`preview` fields point to existing files within the format and size limits, or the fields are removed entirely.
- Version in `plugin.json` matches the release tag and uploaded package.
- `backends`, `frontends`, and `kernels` are no broader than the APIs actually used.
