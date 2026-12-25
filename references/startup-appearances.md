# Startup Appearances

Use this file when a plugin provides a custom startup screen (boot appearance). Available since SiYuan **v3.8.2** (verified unchanged in v3.9.1). The user selects the appearance in <kbd>Settings</kbd> - <kbd>Appearance</kbd> - <kbd>Startup appearance</kbd>; the selection is device-local after restart, and a plugin must not modify it proactively. No plugin code runs during startup — SiYuan only scans the declared resources.

## Declaration

Declare appearance IDs in `plugin.json` and ship one directory per ID:

```json
{ "bootAppearances": ["sunrise", "night-sky"] }
```

```text
boot-appearances/
└── sunrise/
    ├── boot.json
    ├── style.css
    └── assets/
        ├── background.mp4
        ├── poster.webp
        └── logo.webp
```

## `boot.json` Schema

```json
{
  "schemaVersion": 1,
  "id": "sunrise",
  "displayName": { "default": "Sunrise", "zh-CN": "日出" },
  "frontends": ["desktop", "mobile"],
  "backgroundColor": "#1e1e1e",
  "style": "style.css",
  "layers": [
    {
      "id": "background",
      "type": "video",
      "src": "assets/background.mp4",
      "poster": "assets/poster.webp",
      "fit": "cover",
      "position": "center"
    },
    {
      "id": "logo",
      "type": "image",
      "src": "assets/logo.webp",
      "fit": "contain",
      "position": "center"
    }
  ],
  "officialUI": {
    "showLogo": false,
    "showDetails": true,
    "textColor": "#ffffff",
    "progressColor": "#d23f31",
    "trackColor": "#ffffff33"
  }
}
```

- `displayName` prefers BCP 47 tags (`zh-CN`, `en`, etc., with `default` required); SiYuan also falls back to legacy underscore keys (`zh_CN`) for compatibility.
- The `layers` array order is the visual stacking order.
- `fit`: `cover` (default), `contain`, `fill`, `none`, `scale-down`. `position`: `center` (default), `top`, `right`, `bottom`, `left`, `top-left`, `top-right`, `bottom-right`, `bottom-left`.
- `style.css` runs inside a non-interactive sandboxed frame and can target generated elements with `[data-layer="<id>"]`; relative `url()` values resolve from the stylesheet directory. JavaScript, arbitrary HTML, audio, custom fonts, and external URLs are not supported; CSS subresources are restricted by CSP and the resource route.
- `officialUI.showLogo` and `showDetails` default to `true`; omitted colors fall back to the built-in startup page colors.

## Validation Rules

- Appearance and layer IDs: lowercase letters, digits, and hyphens only; at most 64 characters; hyphens cannot be consecutive or appear at either end; layer IDs must be unique.
- `displayName.default` is required. `frontends` accepts only `desktop` and `mobile`; when omitted it inherits the compatible native frontends from `plugin.json`.
- Colors use 3, 4, 6, or 8 digit hexadecimal notation.
- Images: PNG, JPEG, or WebP, at most 5 MB each. Videos: MP4, at most 20 MB each, require an image poster, and are forced to muted, autoplay, loop, and inline playback.
- `boot.json` and `style.css` are each at most 200 KB. An appearance has at most 8 layers; its directory is at most 50 MB with at most 256 files and directories; relative paths are at most 512 UTF-8 bytes and 16 levels deep.
- Paths declared by `boot.json` are relative to the appearance directory; absolute paths, `..`, backslashes, and symbolic links are rejected. Unsupported declared resource types or MIME mismatches make the appearance unavailable; unsupported files are never served.

## Behavior Notes

- Appearance resources live under workspace `data` and can be synchronized; include `boot-appearances/*` in `package.zip`.
- The active selection is device-local and automatically falls back to SiYuan's built-in startup page if the provider is uninstalled or any validation or loading step fails.
- An unavailable indirect resource fails on its own without necessarily disabling the whole appearance.
