# Kernel Plugins

Use this file when a SiYuan plugin ships `kernel.js`, needs frontend-to-kernel JSON-RPC, registers kernel-side agent capabilities, watches plugin storage, exposes private HTTP/WebSocket/SSE handlers, uses Web Crypto / standard Web APIs in the kernel sandbox, or resolves kernel-side secrets/variables.

## Source Anchors (SiYuan v3.9.1)

- Kernel plugin manager & lifecycle: `kernel/plugin/manager.go`, `kernel/plugin/plugin.go`
- Sandbox setup, `require` loader & data methods: `kernel/plugin/sandbox.go`
- Kernel `siyuan.*` runtime APIs: `kernel/plugin/api_*.go`
- Web Crypto API (`globalThis.crypto`): `kernel/plugin/api_crypto.go`, `kernel/plugin/api_crypto_keys.go`, `kernel/plugin/crypto/`
- Standard Web APIs: `kernel/plugin/encoding/`, `kernel/plugin/abort/`, `kernel/plugin/formdata/`, `kernel/plugin/streams/`
- Kernel JSON-RPC & service contracts: `kernel/plugin/rpc.go`, `kernel/plugin/rpc_admission.go`, `kernel/plugin/rpc_contract.go`, `kernel/plugin/service_contract.go`, `kernel/plugin/server.go`
- Plugin metadata & `kernel.js` loading: `kernel/model/plugin.go`
- Bazaar compatibility checks: `kernel/bazaar/plugin.go`, `kernel/bazaar/package.go`
- Frontend bridge & official kernel typings: `app/src/plugin/kernel.ts`, `petal/kernel.d.ts`
- Kernel plugin routes: `kernel/api/router.go`, `kernel/api/plugin.go`

## When To Add `kernel.js`

Use a kernel plugin when the feature needs at least one of these:

- Long-running local work independent of a mounted editor UI or shared across multiple frontend windows.
- A same-name frontend plugin calling kernel-side logic through JSON-RPC.
- Kernel-side agent capability registration with `siyuan.agent.registerCapability()`.
- Authenticated private HTTP/WebSocket/SSE handling under `/plugin/private/<name>/...`.
- Kernel-scoped storage with watchers.
- Secret/variable template resolution (`{{secrets.NAME}}` / `{{vars.NAME}}`) without exposing configured names.

Do not add `kernel.js` only to call ordinary SiYuan `/api/*` endpoints from frontend code; frontend plugins already have `fetchPost`, `fetchSyncPost`, and `fetchGet`.

## Required Manifest And Files

`kernel.js` is loaded only when all of these are true:

- The plugin is enabled and marketplace plugin loading is not disabled.
- Bazaar trust conditions allow plugins to run (required on desktop and Docker; mobile allows synced plugins without prior trust prompt).
- `plugin.json.kernels` includes the current backend or `all`.
- `kernel.js` exists at the plugin package root.
- `minAppVersion` is satisfied (and high enough for the kernel sandbox APIs used, e.g. `3.8.7`+ for Web Crypto / Web APIs).
- Not in publish mode (published plugin loading excludes kernel code).

Minimal manifest addition:

```json
{
  "backends": ["all"],
  "frontends": ["desktop", "browser-desktop"],
  "kernels": ["windows", "darwin", "linux"]
}
```

Missing `backends` or `frontends` behaves like `all`. Missing or empty `kernels` is different: the frontend plugin may still install, but the kernel plugin is treated as incompatible and will not start.

## Kernel Lifecycle

In `kernel.js`, assign optional lifecycle hooks on `siyuan.plugin.lifecycle`:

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

1. SiYuan prepares plugin storage under `data/storage/petal/<plugin-name>`.
2. It starts a Goja runtime, registers extended/Web modules and frozen `siyuan.*` APIs, and evaluates `kernel.js`.
3. It subscribes internal event handlers and starts the storage watcher.
4. It calls `onload`, marks the plugin `running`, then calls `onrunning`.
5. On stop, it emits a stop event, marks `stopping`, calls `onunload`, clears registered RPC/agent surfaces, cancels context (aborting in-flight `siyuan.client.fetch` requests), closes sockets, unsubscribes events, stops Goja, then marks `stopped`.

RPC calls into the kernel plugin are rejected with JSON-RPC error `-32002` before `running`; agent capability calls also fail before `running`. Bind RPC methods and capabilities in `onload`.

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

Frontend plugins receive changes via `plugin.eventBus.on("kernel-plugin-state-change", handler)` and read `this.kernel.state`.

## Frontend Bridge

The frontend bridge lives on the same-name frontend `Plugin` instance:

```ts
export default class MyPlugin extends Plugin {
  private onNotify?: (message: string) => void;

  onload() {
    this.onNotify = (message: string) => console.log(message);
    this.kernel.rpc.bind("progress", this.onNotify);
  }

  async onLayoutReady() {
    if (this.kernel.state.code === 2) {
      const result = await this.kernel.rpc.call.ping();
      console.log(result);
    }
  }

  onunload() {
    if (this.onNotify) {
      this.kernel.rpc.unbind("progress", this.onNotify);
    }
  }
}
```

Frontend methods:

- `this.kernel.rpc.call.methodName(...args)` for request/response.
- `this.kernel.rpc.notify.methodName(...args)` for notifications without a response.
- `this.kernel.rpc.batch({method, params}, {method, notification: true})` for JSON-RPC batches.
- `this.kernel.rpc.bind(method, handler)` / `unbind(method, handler)` for `siyuan.rpc.broadcast()` notifications.

The bridge uses `/api/plugin/rpc?name=<plugin>&appId=<appId>` (HTTP) and `/ws/plugin/rpc?name=<plugin>` (WebSocket). Kernel RPC uses per-method write admission without holding leases on idle WebSockets (v3.8.9 `#20855`).

## Kernel `siyuan.*` Runtime APIs

The Goja runtime injects a frozen `globalThis.siyuan` object:

- `siyuan.plugin`: `name`, `version`, `displayName`, `platform`, `i18n` (nullable), `lifecycle`.
- `siyuan.logger`: `trace`, `debug`, `info`, `warn`, `error` — **synchronous** functions returning `undefined` (not Promises), serializing objects via JSON into kernel logs. `console.log`/`warn`/`error` also work synchronously (Node `util.format`); DOM console methods like `table`/`group` are not implemented.
- `siyuan.storage`: `get`, `put`, `remove`, `list`, and `watcher.add`/`watcher.remove` (paths scoped under `data/storage/petal/<plugin-name>`; traversal and read-only writes rejected).
- `siyuan.rpc`: `bind(name, fn, ...descriptions)`, `unbind(name)`, `broadcast(method, params)`.
- `siyuan.agent`: `registerCapability`, `unregisterCapability`.
- `siyuan.client`: authenticated local `fetch`, `socket`, and `event` (SSE) for paths beginning with `/`.
- `siyuan.server.private`: handler slots for `http.handler`, `ws.handler`, and `es.handler`.
- `siyuan.secrets.resolve(template)` and `siyuan.vars.resolve(template)` for `{{secrets.NAME}}` and `{{vars.NAME}}`.
- `siyuan.event`: `emit(topic, event)` and `handler`.

### Data Objects And `siyuan.client.fetch`

- **`siyuan.storage.get()` and `request.body.data`** return an `IDataObject` with 6 Promise methods: `.text()`, `.json()`, `.buffer()`, `.arrayBuffer()`, `.bytes()` (`Uint8Array`), and `.blob()` (`Blob`). Reads are repeatable over shared backing bytes (`.blob()` returns a copy).
- **`siyuan.client.fetch(path, init?)`**:
  - `init.body` accepts `string`, `FormData` (auto-encodes `multipart/form-data` boundary if `Content-Type` is unset), or `ArrayBuffer`.
  - `init.timeout` (ms, default `60000`, `0` = unlimited) bounds **only** waiting for response headers — it does not interrupt reading the response body.
  - `init.signal` (`AbortSignal`) cancels both request sending and response reading.
  - `response.body` (`ReadableStream<Uint8Array>`) and the 6 data methods (`text`/`json`/`buffer`/`arrayBuffer`/`bytes`/`blob`) share a **single-claim** underlying stream: whichever starts reading first claims it.
- **`siyuan.client.socket`**: returns a sealed `IWebSocket` in `CONNECTING` state — attach callbacks first, then call `ws.open()`.
- **`siyuan.client.event`**: starts SSE subscription in the background and fires `onopen` once connected.

## Standard Web APIs And Web Crypto In Sandbox (SiYuan v3.8.7+)

SiYuan v3.8.7 (`#20042`, `#20119`) added native Go-backed standard globals to the `kernel.js` Goja sandbox (require `minAppVersion: "3.8.7"` or higher if used):

- **Web Crypto API (`globalThis.crypto`)**:
  - `crypto.getRandomValues(typedArray)` (up to 65,536 bytes per call)
  - `crypto.randomUUID()`
  - `crypto.subtle`: `digest`, `encrypt`, `decrypt`, `sign`, `verify`, `generateKey`, `importKey`, `exportKey`, `deriveBits`, `deriveKey`, `wrapKey`, `unwrapKey` (AES, AES-KW, HMAC, EC, RSA, OKP, KDF, JWK, X.509). Raw key material remains in the Go kernel behind opaque `CryptoKey` handles; crypto work runs off the JS event loop.
- **Encoding**: `TextEncoder` (UTF-8), `TextDecoder` (UTF-8, UTF-16LE, UTF-16BE).
- **Cancellation**: `AbortController`, `AbortSignal`.
- **Binary & Multipart**: `Blob`, `File`, `FormData` (usable directly in `siyuan.client.fetch`).
- **WHATWG Streams**: `ReadableStream`, `WritableStream`, `TransformStream`, `CountQueuingStrategy`, `ByteLengthQueuingStrategy` (default streams only — BYOB byte streams such as `getReader({ mode: "byob" })` throw).
- **Node/General helpers**: `URL`, `URLSearchParams`, `Buffer`, `setTimeout`/`clearTimeout`, `setInterval`/`clearInterval`, `setImmediate`/`clearImmediate`, `GoError`, and sandboxed CommonJS `require()`.

### Sandbox Security & Goja ECMAScript Limits (Verified From `petal/kernel.d.ts`)

- **`require()` sandboxing**: loads only regular files inside the plugin directory via `os.OpenRoot`; absolute paths, `..`, symlinks escaping the plugin dir, and upward `node_modules` are rejected. Bundle dependencies into `kernel.js`.
- **Missing JS globals (compile in TS, throw `ReferenceError` at runtime)**: `Intl`, `Atomics`, `SharedArrayBuffer`, `WeakRef`, `FinalizationRegistry`, ES2025 `Iterator` helpers, `Float16Array`, `Temporal`, `DisposableStack`, `AsyncDisposableStack`, `SuppressedError`.
- **Missing modern methods**: `Promise.withResolvers`, `Promise.try`, `Object.groupBy`, `Map.groupBy`, ES2025 `Set.prototype.{union,intersection,difference,...}`, `Array.fromAsync`, `Error.isError`, `String.prototype.{isWellFormed,toWellFormed}`, resizable `ArrayBuffer` methods, `Uint8Array.fromBase64`/`toBase64`/`fromHex`/`toHex`.
- **Unsupported syntax (`SyntaxError`)**: async generators and `for await...of`, `using`/`await using`, dynamic `import()`, RegExp `/d` and `/v` flags.
- **Unicode regex trap**: Unicode property escapes like `\p{L}` do NOT error — they match literal text `"p{L}"` even with `/u`! Avoid `\p{...}` in `kernel.js`.

## Agent Capabilities

Register kernel-side capabilities with `siyuan.agent.registerCapability()` (replaces removed `siyuan.mcp.registerTool()`):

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

- Model-facing function name: `plugin__<sanitized-plugin>__<sanitized-capability>` + short hash suffix (truncated to 64 chars).
- `effects` / `actionEffects` declare side effects (e.g. `localWrite`) for confirmation gating.
- Capabilities clear on stop; call `siyuan.agent.unregisterCapability(name)` for dynamic runtime changes.
- Frontend equivalent: `this.addAgentCapability({ ... })` (`plugin/frontend/<plugin>/<name>`).

## Private Server Handlers & Plugin Routes

Active kernel routes (`kernel/api/router.go`):

- Plugin inspection: `GET /api/plugin`, `POST /api/plugin/listLoadedPlugins`, `POST /api/plugin/getLoadedPlugin`, `GET /api/plugin/rpc`, `GET /api/plugin/rpc/:name`
- JSON-RPC HTTP: `POST /api/plugin/rpc` and `POST /api/plugin/rpc/:name`
- JSON-RPC WebSocket: `GET /ws/plugin/rpc` and `GET /ws/plugin/rpc/:name`
- Private plugin server: `ANY /plugin/private/:name/*path` (authenticated; `/plugin/public` is NOT active)

Security & response notes for `siyuan.server.private`:

- **Session cookie excluded (`#21107`)**: SiYuan strips its own `siyuan` session cookie from `request.cookies` before passing requests to `kernel.js`.
- Responses support serialized data, files, strings, raw bytes, redirects, GET/HEAD proxy responses, and streaming responses (`WritableStream`).

## Source-Backed Checks Before Claiming It Works

- `plugin.json` includes `kernels` (and `minAppVersion >= 3.8.7` if using Web Crypto / `FormData` / `TextEncoder` / `AbortController` / Streams).
- `package.zip` includes root `kernel.js`, and frontend-only plugins do NOT ship `kernel.js`.
- Frontend and kernel plugin names match.
- RPC methods are bound in `onload`, frontend checks `this.kernel.state.code === 2`, and `this.kernel.rpc.bind` handlers are unbound in `onunload()`.
- No unsupported Goja syntax/globals (`Intl`, `for await...of`, `\p{L}`, etc.) or removed `siyuan.mcp.registerTool()`.
- Secrets are resolved only at point of use and never logged or persisted.
