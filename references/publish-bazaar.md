# Publish And Bazaar

Use this file when preparing a GitHub Release, submitting a plugin to the SiYuan community bazaar (`siyuan-note/bazaar`), transferring maintainers, or deprecating a package. Rules verified against `siyuan-note/bazaar` (2026-12-25).

## GitHub Release Flow

1. Run tests (`pnpm test`) and production build (`pnpm run build`) from a clean output directory to generate `package.zip`.
2. Inspect `package.zip` to confirm root-level `plugin.json`, `index.js`, `index.css`, `README*.md`, optional `i18n/*`/`icon`/`preview`/`boot-appearances/*`/`publish.resources`, and `kernel.js` **only** if `plugin.json.kernels` is declared.
3. Confirm `plugin.json.version` (and `package.json.version`) follow semver and match the release tag.
4. Create a regular (non-draft, non-prerelease) GitHub Release whose tag matches that version and upload `package.zip` as a release asset.

Do not describe a plugin as published if `package.zip` only exists locally.

## First Bazaar Listing (`siyuan-note/bazaar`)

- **Authorization requirement**: the submitter must be the package author or have explicit authorization from the author to list the package, display metadata/docs, and cache/distribute `package.zip`. The package's license must permit redistribution.
- **Process**:
  1. Fork `siyuan-note/bazaar` (sync with `main` if already forked).
  2. Edit `plugins.txt` in the repo root (other types use `themes.txt`, `icons.txt`, `templates.txt`, `widgets.txt`). Add one `owner/repo` line:
     - Exactly one `owner/repo` per line, no commas, no blank lines, no duplicates.
     - Entries are sorted by `owner/repo` (keep your packages together; the `Reorder Lists` workflow re-sorts after merge).
  3. **One operation per PR**: a PR may only do ONE of:
     - add exactly 1 new package;
     - change maintainer for 1 package (delete old `owner/repo` + add new `owner/repo`, same type & repo name);
     - delist one or more packages only.
     Never mix additions/changes with unrelated delistings.
  4. Open a PR to `main` following the repository's PR template.
  5. Automated **PR Check** validates release assets, required files, and manifest rules.
- **Automerge for already-listed authors**: if your GitHub account already has packages listed in the bazaar and the PR only adds one of your own packages or delists your own packages, it merges automatically without manual review (retried every ~30 minutes; waits if the index is rebuilding). First-time listings and maintainer changes still require manual maintainer review.

## Subsequent Updates & Troubleshooting

- After initial listing, later updates only need a higher semver `version` in `plugin.json` and a new regular GitHub Release containing `package.zip` — no extra bazaar PR.
- The bazaar index refreshes **hourly** via the `Stage` workflow (`siyuan-note/bazaar/actions/workflows/stage.yml`).
- If an update does not appear after a long delay, check open issues with label `stage-fail` on `siyuan-note/bazaar` or inspect the latest `Stage` workflow logs (common causes: version not bumped, missing `package.zip`, invalid manifest/image size).
- Users on SiYuan v3.8.10+ can filter bazaar listings by compatibility and sort by first-release date; v3.8.11+ supports browsing and restoring plugin snapshots.

## Changing Maintainers

1. Prepare the new GitHub repository with a valid package, same `plugin.json.name` (so users recognize it), updated `url`, a **higher** `version` than the currently listed version, and a new Latest Release with `package.zip`.
2. Open a dedicated PR to `siyuan-note/bazaar` replacing the old `owner/repo` line in `plugins.txt` with the new `owner/repo`.
3. `@` the original maintainer in the PR and obtain their explicit confirmation (PR will not merge without it).
4. Note: download counts and stats are keyed by `owner/repo` and are not inherited automatically.

## Deprecating A Bazaar Package

- Deprecation is managed centrally by bazaar maintainers in `siyuan-note/bazaar/deprecated.json` — **never** declare deprecation fields in `plugin.json` (SiYuan ignores/strips them from local manifests).
- A deprecated package stays in `plugins.txt` and remains installable/updatable, but displays a deprecation notice and optional recommended alternatives (`alternatives` in `deprecated.json`, which may cross package types such as a widget recommending a plugin).
- Proposals must be a dedicated PR modifying only `deprecated.json`.

## Release Checklist

- `plugin.json` version matches `package.json` and the GitHub Release tag
- `package.zip` contains all required root files and no unwanted artifacts (no `.git`, `node_modules`, secrets, or stale `kernel.js` for frontend-only plugins)
- `readme` paths resolve and use BCP 47 filenames (`README.zh-CN.md`); relative README images are included in `package.zip` for offline use
- `icon` (<= 64 KiB) and `preview` (<= 512 KiB) exist and are PNG/JPEG/WebP/AVIF, or their fields and files are omitted completely
- `boot-appearances/*` included when `bootAppearances` is declared; extra assets included when `publish.resources` is declared
- `minAppVersion`, `frontends`, `backends`, `kernels`, `settingsWindow`, and `publish` are accurate

## Safe Advice Pattern

Separate these milestones clearly when advising users:
- **build-ready** (`pnpm run build` produces valid `package.zip`)
- **release-ready** (version bumped, tested in a disposable workspace, ready for GitHub Release)
- **bazaar-listed** (PR merged in `siyuan-note/bazaar` and indexed by `Stage`)
