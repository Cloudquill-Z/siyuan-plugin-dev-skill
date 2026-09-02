# siyuan-plugin-dev

An [Agent Skills](https://agentskills.io)-compatible skill for developing [SiYuan Note](https://github.com/siyuan-note/siyuan) plugins.

## What it covers

- Frontend Plugin API work: lifecycle hooks, top bar / status bar / dock / tab / settings UI, editor breadcrumb buttons, custom block renderers, event bus
- Kernel plugins (`kernel.js`): JSON-RPC bridge, agent capabilities (`siyuan.agent.registerCapability`), private HTTP/WebSocket/SSE handlers, storage watchers, secrets/variables
- `plugin.json` manifest fields, BCP 47 locales, environment targeting (`frontends` / `backends` / `kernels`), startup appearances (`bootAppearances`)
- Packaging (`package.zip`), GitHub Releases, and community bazaar listing
- A curated, searchable snapshot of the official SiYuan source code for implementation-level answers

## Layout

```text
SKILL.md                 # entry point (workflow, decision rules, quick reference)
agents/openai.yaml       # agent interface metadata
references/              # deep-dive docs loaded on demand
scripts/                 # search-siyuan-source.py: grep the bundled source snapshot
assets/siyuan-source/    # curated snapshot of siyuan-note/siyuan (v3.8.2)
```

The source snapshot tracks `siyuan-note/siyuan` at **v3.8.2** (2026-08-30), cross-checked against `siyuan-note/plugin-sample` **v0.5.1** (2026-09-01).

## Usage

Drop this directory into your agent's skills folder (e.g. `~/.claude/skills/`, DSH skills directory, or any Agent Skills compatible host). The skill activates on SiYuan plugin development tasks.

To search the bundled SiYuan source snapshot:

```bash
python3 scripts/search-siyuan-source.py addTopBar
python3 scripts/search-siyuan-source.py "siyuan.agent.registerCapability" --glob "*.go"
```

## License

The skill content is MIT. The bundled snapshot under `assets/siyuan-source/` is excerpted from [siyuan-note/siyuan](https://github.com/siyuan-note/siyuan), which is licensed under AGPL-3.0; those files retain their original license and copyright.
