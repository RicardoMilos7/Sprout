# `sprout_net`

Production-grade authoritative networking foundation for Sprout (`ENGINE.md` §10, M9).

- **Bounded untrusted packet framing & bit-packing (`packet.ct`)** — 16-byte little-endian header (`PROTOCOL_MAGIC`, `PROTOCOL_VERSION = 1`, `sequence`, `ack`, `ack_bits`, packed `ChannelKind` + `payload_len`), `MAX_PACKET_BYTES = 1200`, plus bounds-checked `BitWriter`/`BitReader` with LEB128 varuint and ZigZag signed encoding.
- **Connection lifecycle, RTT & congestion control (`connection.ct`)** — stateless anti-spoofing 3-way cookie handshake (constant-time cookie verification), keepalive ping/pong, connect/idle timeouts, graceful disconnect, fixed-point RFC 6298 `RttEstimator` with timeout backoff, and `CongestionController` byte pacing.
- **Channels & sequence tracking (`channel.ct`)** — wrap-around-safe 16-bit `seq_greater_than`, 32-bit `ack_bits` window (`SequenceTracker`), `UnreliableChannel` (stale-packet drop + gap counting), and `ReliableChannel` (adaptive RTO exponential backoff, Karn-safe RTT sampling, duplicate-ack recovery, bounded out-of-order buffering).
- **Replication, interpolation, lag compensation & prediction (`replication.ct`)** — deterministic integer/fixed-point `NetEntityState` & `WorldSnapshot`, `filter_by_interest` / `prioritize_by_interest` (exact widened integer distances, including both `i32` extrema), bit-packed ZigZag+varint delta compression (`encode_delta` / `apply_delta`), `SnapshotInterpolator`, anti-cheat-clamped `WorldHistory` + `hit_test_circle`, and `ClientPredictor` with correction telemetry and deterministic reconciliation.
- **Deterministic network simulator (`simulator.ct`)** — seeded SplitMix64 `NetworkSimulator`, `BidirectionalLink`, and presets (`lan`, `typical_wan`, `harsh_mobile`) modeling latency, jitter, packet loss, and out-of-order delivery.

Zero `unsafe` blocks and no runtime dependencies outside the Carrot standard library.

## Verification

```powershell
carrot fmt packages/net
carrot check packages/net
carrot lint packages/net --deny-warnings
carrot test packages/net
python scripts/unsafe_inventory.py
```


## Replication codec costs and boundaries

The delta encoder merges unique sorted entity IDs in ordered passes; the decoder
compacts removals, merges spawns, and walks updates without a full scan for each
ID. Already ordered snapshots avoid sorting again. Unsigned count and monotonic
ID validation, reserved bits, EOF padding and authentication are unchanged; an
oversized or duplicate-ID local baseline is rejected before use. Remove then
respawn and update the same ID remains valid and deterministic. Distance and
interpolation use widened integer intermediates, including opposite i32 world
extrema and the full u64 timestamp range. No wire protocol change.
See the [matched offline codec benchmark and exact wire receipts](bench/README.md).
