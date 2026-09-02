# Kernel Plugins

Use this file when a SiYuan plugin ships `kernel.js`, needs frontend-to-kernel JSON-RPC, registers agent capabilities, watches plugin storage, exposes private HTTP/WebSocket/SSE handlers, or uses kernel-side secrets/variables.

## Source Anchors From Current SiYuan Source

- Kernel plugin manager: `kernel/plugin/manager.go`
- Kernel runtime lifecycle and cleanup: `kernel/plugin/plugin.go`
- Kernel `siyuan.*` runtime APIs: `kernel/plugin/api_*.go`
- Agent capability injection: `kernel/plugin/api_agent.go`
- Kernel JSON-RPC transport: `kernel/plugin/rpc.go`
- Private plugin server request/response shapes: `kernel/plugin/server.go`
- Plugin metadata and `kernel.js` loading: `kernel/model/plugin.go`
- Bazaar compatibility checks: `kernel/bazaar/plugin.go`, `kernel/bazaar/package.go`
- Frontend bridge: `app/src/plugin/kernel.ts`
- Frontend kernel types/events: `app/src/types/index.d.ts`
- Kernel routes: `kernel/api/router.go`

Ignore unrelated build/electron files unless the task is specifically packaging a desktop app. Plugin authors usually need the source anchors above, not SiYuan's app build system.

## When To Add `kernel.js`

Use a kernel plugin when the feature needs at least one of these:

- Long-running local work independent of a mounted editor UI.
- A same-name frontend plugin calling kernel-side logic through JSON-RPC.
- Agent capability registration with `siyuan.agent.registerCapability()`.
- Authenticated private HTTP/WebSocket/SSE handling under `/plugin/private/<name>/...`.
- Kernel-scoped storage with watchers.
- Secret/variable template resolution without exposing a list of configured names.

Do not add `kernel.js` only to call ordinary SiYuan `/api/*` endpoints from frontend code; frontend plugins can use the exported `fetchPost`, `fetchSyncPost`, and `fetchGet` helpers.

## Required Manifest And Files

`kernel.js` is loaded only when all of these are true:

- The plugin is enabled and marketplace plugin loading is not disabled.
- Bazaar trust conditions allow plugins to run.
- `plugin.json.kernels` includes the current backend or `all`.
- `kernel.js` exists at the plugin package root.
- `minAppVersion` is high enough for the kernel-plugin APIs being used.

Minimal manifest addition:

```json
{
  "backends": ["all"],
  "frontends": ["desktop", "browser-desktop"],
  "kernels": ["windows", "darwin", "linux"]
}
```

Missing `backends` or `frontends` behaves like all targets. Missing `kernels` is different: the frontend plugin may still install, but the kernel plugin is considered incompatible and is not started.

## Kernel Lifecycle

In `kernel.js`, assign lifecycle hooks on `siyuan.plugin.lifecycle`:

```js
siyuan.plugin.lifecycle.onload = async () => {
  await siyuan.rpc.bind("ping", () => ({ ok: true }));
};

siyuan.plugin.lifecycle.onrunning = () => {
  siyuan.logger.info("kernel plugin running");
};

siyuan.plugin.lifecycle.onunload = async () => {
  await siyuan.rpc.unbind("ping");
};
```

Lifecycle order from source:

1. SiYuan creates plugin storage under `data/storage/petal/<plugin-name>`.
2. It starts a Goja runtime and evaluates `kernel.js`.
3. It subscribes internal event handlers and starts the storage watcher.
4. It calls `onload`, marks the plugin running, then calls `onrunning`.
5. On stop, it sends a runtime stop event, marks stopping, calls `onunload`, clears registered RPC/agent surfaces, cancels context, closes sockets, unsubscribes events, stops Goja, then marks stopped.

RPC calls into the kernel plugin are rejected with JSON-RPC error `-32002` before the plugin reaches the `running` state; agent capability calls also fail before `running`. Register RPC methods and capabilities in `onload` so they are ready when `onrunning` fires.

Kernel plugin state codes surfaced to frontend:

| Code | Meaning |
| --- | --- |
| `-1` | inactive |
| `0` | ready |
| `1` | loading |
| `2` | running |
| `3` | stopping |
| `4` | stopped |
| `5` | error |

Frontend plugins receive state changes through `plugin.eventBus.on("kernel-plugin-state-change", handler)` and can read `this.kernel.state`.

## Frontend Bridge

The frontend bridge exists on the same frontend `Plugin` instance:

```ts
export default class MyPlugin extends Plugin {
  onload() {
    const onNotify = (message: string) => console.log(message);
    this.kernel.rpc.bind("progress", onNotify);
    this._onNotify = onNotify;
  }

  async onLayoutReady() {
    if (this.kernel.state.code === 2) {
      const result = await this.kernel.rpc.call.ping();
      console.log(result);
    }
  }

  onunload() {
    this.kernel.rpc.unbind("progress", this._onNotify);
  }
}
```

Use these frontend methods:

- `this.kernel.rpc.call.methodName(...args)` for request/response.
- `this.kernel.rpc.notify.methodName(...args)` for notifications without a response.
- `this.kernel.rpc.batch({method, params}, {method, notification: true})` for JSON-RPC batches.
- `this.kernel.rpc.bind(method, handler)` to receive `siyuan.rpc.broadcast()` notifications from `kernel.js`.
- `this.kernel.rpc.unbind(method, handler)` in `onunload()`.

The bridge POSTs to `/api/plugin/rpc?name=<plugin>&appId=<appId>` and opens `/ws/plugin/rpc?name=<plugin>` for kernel notifications.

## Kernel JSON-RPC API

In `kernel.js`, use:

- `siyuan.rpc.bind(name, fn, ...descriptions)` to expose a method.
- `siyuan.rpc.unbind(name)` to remove a method.
- `siyuan.rpc.broadcast(method, params)` to notify all frontend RPC WebSocket clients.

Params follow JSON-RPC 2.0: arrays become positional arguments, objects become one named-params argument, and notifications have no response. Method names are developer-defined strings; document them because the frontend bridge is dynamic.

## Kernel Runtime APIs

The kernel Goja runtime injects:

- `siyuan.plugin`: `name`, `version`, `displayName`, `platform`, `i18n`, `lifecycle`.
- `siyuan.logger`: `trace`, `debug`, `info`, `warn`, `error`. Each call returns a Promise and serializes args as JSON; `console.*` also works, is synchronous (Node.js `util.format`), and routes to the kernel log at INFO/WARN/ERROR.
- `siyuan.storage`: `get`, `put`, `remove`, `list`, and `watcher.add/remove`.
- `siyuan.rpc`: `bind`, `unbind`, `broadcast`.
- `siyuan.agent`: `registerCapability`, `unregisterCapability`.
- `siyuan.client`: authenticated local `fetch`, `socket`, and `event` (SSE) helpers for paths beginning with `/`.
- `siyuan.server.private`: handler slots for HTTP, WebSocket, and SSE requests.
- `siyuan.secrets.resolve(template)` and `siyuan.vars.resolve(template)`.
- `siyuan.event.emit(topic, event)` plus `siyuan.event.handler`.

Storage paths are resolved under `data/storage/petal/<plugin-name>` and path traversal is rejected. In read-only mode, storage writes/removes are rejected.

`storage.get` returns a lazy `IDataObject`: each instance is single-use, so call at most one decoder (`.text()`, `.json()`, `.arrayBuffer()`, `.buffer()`) per instance; fetch the object again for another read.

`siyuan.client.fetch` returns an `IFetchResponse` whose body is also a lazy `IDataObject`; the request `body` must be a string or `ArrayBuffer`. `siyuan.client.socket` returns a sealed `IWebSocket` in `CONNECTING` state — assign all callbacks first, then call `ws.open()` explicitly to start the handshake. `siyuan.client.event` starts the SSE subscription in the background and fires `onopen` once connected.

Secrets and variables resolve placeholders like `{{secrets.NAME}}` and `{{vars.NAME}}`. The kernel does not expose the full list through these helpers.

## Agent Capabilities

Register kernel-side capabilities when the plugin should expose an agent-callable operation. The older `siyuan.mcp.registerTool()` kernel API was removed; agent capabilities replaced it (plugin-sample v0.5.0, SiYuan v3.8.x).

```js
await siyuan.agent.registerCapability("summarize-note", {
  title: "Summarize Note",
  description: "Summarize a note by block id.",
  inputSchema: {
    type: "object",
    properties: { id: { type: "string" } },
    required: ["id"]
  },
  outputSchema: {
    type: "object",
    properties: { summary: { type: "string" } },
    required: ["summary"]
  },
  actionEffects: {
    summarize: { localWrite: false }
  }
}, async ({ id }) => {
  return { summary: `summary for ${id}` };
});
```

- The model-facing function name is `plugin__<sanitized-plugin>__<sanitized-capability>` plus a short hash suffix, truncated to 64 characters.
- `effects` / `actionEffects` declare side effects (for example `localWrite`) so the agent UI can gate confirmations.
- SiYuan clears registered capabilities when the kernel plugin stops, but explicitly call `siyuan.agent.unregisterCapability(name)` if your plugin changes registrations at runtime.
- Frontend plugins expose their own capabilities with `this.addAgentCapability({name, description, inputSchema, handler, ...})`; the frontend capability id is `plugin/frontend/<plugin>/<name>`.

## Private Server Handlers

Current source enables private routes only:

- HTTP/RPC endpoint family: `/api/plugin/*`
- JSON-RPC HTTP: `/api/plugin/rpc` and `/api/plugin/rpc/:name`
- JSON-RPC WebSocket: `/ws/plugin/rpc` and `/ws/plugin/rpc/:name`
- Plugin private server: `/plugin/private/:name/*path`
- `/plugin/public/:name/*path` is present in source as a commented route, not an active route.

Use `siyuan.server.private.http.handler`, `.ws.handler`, or `.es.handler` only when the feature needs a private local web surface. Response bodies can be serialized data, files, strings, raw bytes, redirects, or GET/HEAD proxy responses. Do not design public unauthenticated plugin routes against the current source.

## Source-Backed Checks Before Claiming It Works

- `plugin.json` has `kernels` when `kernel.js` is required.
- `package.zip` includes root `kernel.js`.
- The frontend and kernel plugin names match because the bridge routes by plugin name.
- RPC methods are bound in `kernel.js` before frontend code calls them, or frontend code checks `this.kernel.state.code === 2`.
- Frontend notification handlers registered with `this.kernel.rpc.bind()` are unbound in `onunload()`.
- Kernel capabilities are registered with `siyuan.agent.registerCapability()`; do not use the removed `siyuan.mcp.registerTool()` API.
- Secrets are resolved only at the point of use and are not logged or stored.
- Private server handlers are authenticated/private; do not rely on `/plugin/public`.
