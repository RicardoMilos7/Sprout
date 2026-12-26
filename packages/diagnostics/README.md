# `sprout_diagnostics`

Local-first symbolized crash reporting, deterministic privacy redaction, and opt-in inspectable telemetry for Sprout (ENGINE.md §13.8, issues #70 and #71).

## Privacy & Security Guarantees

- **Local-first crash reporting**: `CrashStore` contains zero networking code and never uploads reports silently.
- **Verified redaction**: `export_redacted` scrubs local Windows/Unix paths, UNC paths, `file://` URIs, email addresses, and IPv4 addresses across reasons, symbols, module names, metadata, and log entries, then verifies `!contains_sensitive_pattern(payload)` before returning JSON.
- **Opt-in telemetry only**: `TelemetryClient` defaults to `ConsentState.Undecided`. Flushing while `Undecided` or `Withdrawn` makes zero transport requests.
- **No hidden endpoints**: `TelemetryConfig.disabled()` has an empty URL; developers must explicitly supply an HTTPS URL (or loopback HTTP for local testing).
- **Inspectable before consent**: `preview_payload()` renders the exact canonical JSON envelope that would be transmitted.
- **Immediate withdrawal**: `withdraw()` clears both queued and preview events immediately and blocks transmission until re-consented.
- **Strict non-PII schema**: `TelemetryField` allows only counts, finite non-negative durations, booleans, and validated ASCII identifier tags—rejecting paths, emails, IPv4 addresses, spaces, and duplicate keys.
- **Zero `unsafe`**: pure safe Carrot using only stdlib and the official `json` package.

## Modules

- `redact.ct`: `DiagnosticError`, `REDACTED_PATH`, `REDACTED_EMAIL`, `REDACTED_IP`, `redact_sensitive_text`, `contains_sensitive_pattern`.
- `crash.ct`: `CRASH_SCHEMA_VERSION`, `LogLevel`, `LogEntry`, `LogRingBuffer`, `RawFrame`, `StackFrame`, `SymbolTable`, `CrashReport`, `CrashStore`.
- `telemetry.ct`: `TELEMETRY_SCHEMA_VERSION`, `ConsentState`, `TelemetryConfig`, `TelemetryField`, `TelemetryEvent`, `TelemetryTransport`, `TelemetryClient`.

## Canonical JSON Formats

### Crash Report (`schema_version: 1`)

```json
{
  "schema_version": 1,
  "report_id": "crash-000001",
  "engine_version": "0.1.0",
  "target_os": "windows",
  "target_arch": "x86_64",
  "timestamp_ms": 1700000000000,
  "redacted": true,
  "reason": "panic in <REDACTED_PATH>",
  "frames": [
    {"symbol": "frame_tick", "module": "sprout_core", "offset": 8320, "resolved": true}
  ],
  "recent_logs": [
    {"timestamp_ms": 1700000000000, "level": "error", "subsystem": "render", "message": "..."}
  ]
}
```

### Telemetry Envelope (`schema_version: 1`)

```json
{
  "schema_version": 1,
  "app_id": "sprout_demo",
  "engine_version": "0.1.0",
  "events": [
    {
      "event_name": "frame_metrics",
      "timestamp_ms": 1700000001000,
      "fields": [
        {"key": "frames", "type": "count", "value": 120},
        {"key": "frame_ms", "type": "duration_ms", "value": 8.25},
        {"key": "vsync", "type": "flag", "value": true},
        {"key": "quality", "type": "enum_tag", "value": "ultra"}
      ]
    }
  ]
}
```
