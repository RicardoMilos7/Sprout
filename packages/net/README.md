# `sprout_net`

Production-grade authoritative networking foundation for Sprout (`ENGINE.md` §10, M9).

- **Bounded untrusted packet framing & bit-packing (`packet.ct`)** — 16-byte little-endian header (`PROTOCOL_MAGIC`, `PROTOCOL_VERSION = 1`, `sequence`, `ack`, `ack_bits`, packed `ChannelKind` + `payload_len`), `MAX_PACKET_BYTES = 1200`, plus bounds-checked `BitWriter`/`BitReader` with LEB128 varuint and ZigZag signed encoding.
- **Connection lifecycle, RTT & congestion control (`connection.ct`)** — stateless anti-spoofing 3-way cookie handshake (constant-time cookie verification), keepalive ping/pong, connect/idle timeouts, graceful disconnect, fixed-point RFC 6298 `RttEstimator` with timeout backoff, and `CongestionController` byte pacing.
- **Channels & sequence tracking (`channel.ct`)** — wrap-around-safe 16-bit `seq_greater_than`, 32-bit `ack_bits` window (`SequenceTracker`), `UnreliableChannel` (stale-packet drop + gap counting), and `ReliableChannel` (adaptive RTO exponential backoff, Karn-safe RTT sampling, duplicate-ack recovery, bounded out-of-order buffering).
- **Replication, interpolation, lag compensation & prediction (`replication.ct`)** — deterministic integer/fixed-point `NetEntityState` & `WorldSnapshot`, `filter_by_interest` / `prioritize_by_interest` (exact widened integer distances, including both `i32` extrema), bit-packed ZigZag+varint delta compression (`encode_delta` / `apply_delta`), `SnapshotInterpolator`, anti-cheat-clamped `WorldHistory` + `hit_test_circle`, and `ClientPredictor` with correction telemetry and deterministic reconciliation.
- **Deterministic network simulator (`simulator.ct`)** — seeded SplitMix64 `NetworkSimulator`, `BidirectionalLink`, and presets (`lan`, `typical_wan`, `harsh_mobile`) modeling latency, jitter, packet loss, and out-of-order delivery.

- **A whole session (`session.ct`)** — `NetServer` and `NetClient` put all of the above together and do no I/O themselves.
- **Bandwidth inspector (`traffic.ct`)** — `TrafficMeter` counts packets and bytes by kind: total, average, last second, worst second, largest packet and bytes per snapshot. `NetServer.traffic` and `NetClient.traffic` return one for each direction; `table()` prints it.

Zero `unsafe` blocks and no runtime dependencies outside the Carrot standard library.

## A session

The game owns the clock and the transport. Once each step, on the server:

```carrot
for (link, packet) in links.receive().into_iter() {
    server.receive(now_ms, link, packet.as_slice())
}
for event in server.events().into_iter() { /* give a new player an entity: server.control */ }
for (player, input) in server.inputs().into_iter() { /* move that player's entity */ }
for call in server.calls().into_iter() { /* what players asked for; check it */ }
server.publish(now_ms, world)
for (link, packet) in server.outgoing().into_iter() { links.send(link, packet) }
```

and on a player's computer:

```carrot
for packet in link.receive().into_iter() { client.receive(now_ms, packet.as_slice()) }
client.input(now_ms, move_x, move_y)
for packet in client.outgoing().into_iter() { link.send(packet) }
draw(client.own(), client.others(now_ms))
```

- **The server decides.** Clients send inputs, never positions. An input stronger than
  `NetRules.max_move` is cut, and each player gets one input for each step that
  passed, with at most half a second saved up. Sending more does not make anyone faster.
- **Lost inputs** come again in the next packet until the server has used them. A
  player's own steps show at once; `corrections()` tells how often the server disagreed.
- **Others** are shown `interpolation_ms` in the past. Send `seen_ms` with a shot, and
  `NetServer.hits` looks at the world as that player saw it, at most `max_rewind_ms` back.
  A shot that was lost arrives 0.5 to 0.9 s late: with the standard 500 ms it misses.
- **Snapshots** hold what is within `interest_radius`, the nearest first, as many as fit
  one packet, as changes from the last snapshot the player confirmed.
- **A lost player** keeps the place for `keep_place_ms`. `connect` again with the same
  `NetClient` returns to it with a 128-bit token.
- **A hosting player** is a `NetClient` in the server's process: give its packets to
  `server.receive` with connection 0, and it the packets for connection 0.

[`sprout_net_link`](../net_link/README.md) carries the packets over encrypted UDP or
secure WebSockets. [`games/net-demo`](../../games/net-demo/README.md) is a whole game.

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

## Input-only lockstep (core)

For games that run the same deterministic world on each peer, send
LockstepOrder messages instead of replicating entities. Implement
LockstepMessage with a bounded writer and a parser that rejects impossible
or out-of-range values. A host maps an authenticated transport connection
to a seat, then calls LockstepHost.submit; a packet cannot claim a seat.
The host's TurnPoll identifies the missing seats and elapsed wait, stops a
session after the explicit configured deadline, or supplies a listed neutral
input for the missing seats. The authority broadcasts the completed
LockstepTurn in ascending seat order. A client's TurnCursor rejects gaps,
duplicates and mismatched seat counts before a game tick.

There are eight seats, at most 128 encoded bytes per input, and a 32-tick
future-input window. Both orders and completed turns fit in one
ReliableChannel payload. The golden impairment regression sends actual
encoded messages over reliable framing with a seeded one-way 150 ms delay,
5% packet loss and reordering; it does not claim that a real remote device was
tested. TurnTrail keeps up to 4,096 completed turns in an ordered replay
ring. Stream each encoded LockstepTurn to an application file for longer
archival replay; do not make a whole-session in-memory packet list.

A reconnect can download a checked game checkpoint with CheckpointOffer
and CheckpointRead. Collect at most one advertised chunk per reliable
packet, using the game's own size cap (absolute maximum 256 MiB). The
receiver grows only for validated ordered chunks, not from an untrusted
advertised length. Only after the game validates and restores those bytes
should it attach a TurnCursor at the returned first replay tick. The
assembly checksum finds accidental corruption, not peer identity;
authenticate the transport first.

Run with the pinned compiler:
carrot test packages/net --locked --offline lockstep checkpoint
