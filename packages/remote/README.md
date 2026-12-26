# `sprout_remote`

Authenticated, loopback-only headless JSON-RPC 2.0 and MCP protocol layer over `sprout_commands`.

## Security Defaults

- **Disabled by default**: `RemoteConfig.default()` sets `enabled = false` and `bind_host = "127.0.0.1"`.
- **Loopback only**: `RemoteConfig.validate()` allows only `127.0.0.1`, `localhost`, and `::1`.
- **Token authentication on every call**: enabled configs require a bearer token of at least 16 bytes; every request (including MCP `initialize` and `tools/list`) is verified with constant-time comparison via `verify_token`.
- **Bounded input**: requests exceeding `max_request_bytes` (default `262144`) are rejected before parsing; JSON parsing uses `json.Document.parse_with_limits` with duplicate-key rejection.
- **Path containment**: `contain_path` rejects empty paths, null bytes, leading `/` or `\`, Windows drive prefixes (`C:`), alternate-stream colons, and any `..` traversal escaping `project_root`.
- **Zero `unsafe`**: pure safe Carrot.

## Modules

- `security.ct`: `RemoteConfig`, `RemoteError`, `is_loopback_host`, `verify_token`, `contain_path`.
- `session.ct`: `RemoteSession`, `PlayMode` (`Edit` / `Playing` / `Paused`), isolated Play snapshots, bounded frame stepping (`step_frames`), input injection, logs, deterministic profiler snapshots, and offscreen frame receipts (`capture_screenshot`).
- `rpc.ct`: `RemoteServer` handling JSON-RPC 2.0 (`schema.describe`, `scene.dispatch`, `scene.snapshot`, `scene.entity`, `play.start`, `play.pause`, `play.stop`, `play.step`, `input.inject`, `logs.read`, `profiler.snapshot`, `screenshot.capture`, `asset.validate_path`) and MCP (`initialize`, `tools/list`, `tools/call`).

## Example

```carrot
use sprout_remote.{RemoteConfig, RemoteServer}

let cfg = RemoteConfig {
    enabled: true,
    bind_host: "127.0.0.1".to_string(),
    port: 7420,
    token: "replace-with-random-token-16+".to_string(),
    project_root: "/path/to/project".to_string(),
    max_request_bytes: 262144,
}
let mut server = RemoteServer.new(cfg, "0000000000000001").unwrap()
let resp = server.handle_request(
    r#"{"jsonrpc":"2.0","id":1,"method":"scene.snapshot","params":{"auth_token":"replace-with-random-token-16+"}}"#,
)
```
