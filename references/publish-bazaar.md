# Publish And Bazaar

Use this file when the task includes release preparation, GitHub publishing, or first-time bazaar submission.

## Release Flow

1. Run the build and generate `package.zip`.
2. Confirm the plugin version in `plugin.json`.
3. Create a GitHub Release whose tag matches that version.
4. Upload `package.zip` as a release asset.

Do not describe a plugin as published if the zip only exists locally.

## First Bazaar Listing

For a first public listing, submit the repository to the community bazaar index by opening a PR against the bazaar repository and adding `username/reponame` to the plugin list.

After the first listing is merged, later updates normally only need new GitHub Releases with the packaged asset.

## Release Checklist

- `plugin.json` version matches the release tag
- package contains required marketplace files
- package contains `kernel.js` when `plugin.json.kernels` is present
- README paths in `plugin.json` resolve correctly and use BCP 47 names (`README.zh-CN.md`)
- files declared by `icon` and `preview` are present and within the format/size limits, or the fields are removed
- package contains `boot-appearances/*` when `plugin.json.bootAppearances` is declared
- supported `frontends`, `backends`, and `kernels` are accurate

## Safe Advice Pattern

When a user asks for publish help, separate these states clearly:

- build-ready
- release-ready
- bazaar-listed

They are not the same milestone.
