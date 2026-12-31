# `sprout_net_link`

Connections for [`sprout_net`](../net/README.md). One port number, two ways in:

| | Native games | Browsers, and networks without UDP |
| --- | --- | --- |
| Joining | TLS, protocol `sprout-game/1` | TLS, then a WebSocket at `wss://` |
| Packets | UDP, each sealed with ChaCha20-Poly1305 | one binary message for each packet |
| A lost packet | is lost; the next ones do not wait | is sent again by TCP; the next ones wait |

TLS is Carrot's `tls` package (OpenSSL, or Schannel on Windows), the cipher its `crypto`
package. When a native player joins, the server makes a random key for each direction
and sends both over TLS. They serve that one connection. A packet that is forged,
changed, cut short or repeated is counted in `refused()` and dropped. A player whose
address changes, such as a phone that leaves the Wi-Fi, stays connected.

```carrot
let mut links = LinkServer.open("0.0.0.0:7777", tls_config, LinkRules.standard(), admit)?
let link = GameLink.connect("play.example.org", 7777, &TrustStore.system(), "ticket")?
let link = GameLink.connect_web("wss://play.example.org:7777/", &TrustStore.system(), "ticket")?
```

`admit` gets the text a player joins with, such as a ticket from an account service, and
says whether they may enter. The server's certificate proves who the server is; without
`admit` checking something, nobody proves who a player is.

## From a web page

`sprout_net` does no I/O, so a game compiled for the web uses the same `NetClient`. The
page carries its bytes with the official [BrowserLink module](browser/link.mjs).
Serve the module alongside the compiled guest and its JavaScript bridge:

```js
import { BrowserLink } from "./link.mjs";

const link = new BrowserLink("wss://play.example.org:7777/", "ticket");

// In your regular simulation frame, not inside the network event handler:
function update() {
    if (link.state === "open") {
        for (const packet of link.take()) receive(packet);  // NetClient.receive
        // Let NetClient run the game step here; it owns protocol state.
        for (const packet of outgoing()) link.send(packet); // NetClient.outgoing
    }
    // Render pending admission, a refusal/reason, or the game normally.
}
```

The helper checks the server's admission acknowledgement before reporting open,
reports refusals and timeouts, retains a bounded incoming queue, and rejects
sends when the browser's buffer is saturated. Call close() to cancel a pending
join or close a live seat. It does not expose a way to turn off trusted TLS;
the browser needs a certificate it already trusts. The Studio's web export
does not automatically connect NetClient yet. The [browser yard sample](../../games/net-demo/web/README.md)
links the actual compiled NetClient and this bridge to a native game authority.
### Optional secure WebTransport

The compiler's verified native WebTransport extension can now serve Sprout's
same packet protocol. At dedicated-server setup call
LinkServer.attach_webtransport(provider_library, config, admit_ticket)
with a quic.WebTransportConfig. Bind a **different UDP port** than the
existing TCP/UDP game listener; pin the server authority, HTTPS origin and
route, provide a browser-trusted PEM identity, and use the explicit optional
Carrot provider shared library. One joined worker owns its native runtime,
keeps per-session mailboxes bounded, and calls the application admission
callback off the frame thread. Set a real service timeout for that callback.
Approved sessions consume the same overall seat budget as UDP/WSS.

Browser WebTransportLink implements the same state/take/send/close contract
as BrowserLink, uses an HTTPS route and an opaque short-lived URL-safe
one-time ticket (1–128 characters); do not put account passwords or
long-lived credentials in the URL. The ordinary WSS route remains explicit
when WebTransport is unavailable. Actual QUIC datagrams are used when they
fit; a 1200-byte packet that exceeds the peer's negotiated datagram limit
uses a bounded two-byte length-prefixed ordered bidirectional stream.
Partial writes retry without dropping framed bytes; incoming split or
coalesced stream chunks are parsed into the same Sprout packets. The client
does not publish an open game seat until the reliable admission receipt.

The ordinary systems acceptance fixture supports serve-h3 and the
scripts/check_net_webtransport.py gate uses a disposable short-lived TLS
identity, exact browser leaf pin, and real Chromium plus a native UDP Stage.
This route is optional, not part of unloaded game-library export or a
claim that all browsers, 200 H3 seats or a physical two-PC session
have been tested.

The same module passes five Node transition and queue tests and is exercised
over actual trusted WSS, including policy refusal and 200 simultaneous seats
with 1,600 exact echo payloads. Node implements the browser WebSocket interface;
that result does not qualify execution in a physical browser. To reproduce:

```sh
node --test packages/net_link/tests/browser_link.test.mjs
# Start the ws_fleet server (see benchmark below); wait for its port and public cert:
NODE_EXTRA_CA_CERTS=cert.pem node packages/net_link/tests/browser_fleet.mjs wss://127.0.0.1:PORT/
```

## Limits

- At most 64 players join at the same moment, four from one address, and each read of a
  joining player may take 5 s. That stops a careless client, not a determined attack: put
  a public server behind a service that filters traffic.
- Dedicated servers park WebSocket peers on the shared reactor; use the explicit embedded mode for a small unloadable library.
- `connect` and `connect_web` wait for the network. In a game with a window, call them on
  another thread.

## Verification

```sh
carrot test packages/net_link --locked
carrot build games/net-demo --locked --release -o net-demo
python scripts/check_net_demo.py net-demo
```

### Join without blocking a window

Use one JoinDesk beside the window or the game's connection supervisor.
begin takes an owned JoinRoute, trust store, and password and returns
immediately. Call poll after reading input on each frame; it yields one
successful GameLink or the typed LinkError. No listener or admission check
is bypassed. While pending, the game can keep drawing or mark the join as
cancelled; cancel simply discards its eventual result. The single pending
slot bounds repeated clicks. At final shutdown, the desk waits for an
outstanding native connection attempt so its code cannot outlive the host.

The native Tag demo uses this lane for both join and web. The headless TLS
test deliberately holds admission behind a gate while polling more frames,
then sends real UDP and checks that an untrusted certificate is reported.
This is native loopback, not a physical-world multiplayer playtest.

### Lockstep transport

Keep a LockstepLane for each authenticated GameLink or server link ID.
Put client LockstepOrder frames and authoritative LockstepTurn frames in its
bounded reliable window, and carry send_due packets over that same link.
Use receive on authenticated incoming packets, then decode the expected
application message for that direction. Never share a reliable lane across
two server link IDs. For a joining player, send checkpoint pieces only when
room reports availability; validate and restore the checkpoint before using
its following turns.

The native linked lockstep regression sends 64 turns via the actual
TLS-authenticated UDP socket path with a seeded 150 ms, 5% loss and reorder
model between endpoints. It compares all authoritative and client inputs and
requires both dropped packets and real reliable retransmission. Local
loopback does not establish physical-device Internet latency or full game
state parity.
### Verified WebSocket admission

New native clients offer `sprout-join-v1` and wait for server admission on the
join worker. A successful TLS upgrade by itself does not mean they have a seat.
Browser clients may offer the same WebSocket subprotocol. Send the pass as the
first text frame; wait for `sprout-seat-accepted`, then begin game packets. A
wrong pass or full lobby closes with a policy refusal. The acknowledgement is
omitted for older browser clients that do not offer the subprotocol, so their
existing binary-only receive handler remains compatible. New native clients
report that an older server needs an update rather than claiming they joined.

### 200 connected browser peers

A standalone `LinkServer.open` runs established WSS reads and writes as parked
Carrot reactor tasks. It does not reserve a native thread per peer. Authentication
may still run a bounded number of short-lived native calls (64 globally, four
per source); a trusted `admit` callback should set its own service timeout. UDP
keeps the existing path. Each peer's incoming and outgoing queues are bounded;
`receive` takes at most 32 WSS packets per peer per call, even under sustained
traffic. Engine libraries that can unload use `open_embedded`, whose joined
socket threads do not start a process-owned task scheduler from the library.

The example uses a temporary self-signed certificate that its local client
explicitly trusts. Keep real deployment trust checks enabled. To reproduce the
Linux measurement, with no external network or accounts:

```sh
carrot build packages/net_link --example ws_fleet --release --locked --offline -j1 -o /tmp/ws_fleet
python3 packages/net_link/examples/bench_ws.py /tmp/ws_fleet --pairs 3
```

Separate server and client processes opened 200 concurrent TLS WebSockets and
verified 1,600 exact echo payloads per run. On Linux x86-64 with Carrot
`21d84931de7f`, three alternating runs per path recorded server peak threads
**412 → 13**, median server peak RSS **37,988 → 29,700 KiB**, and median server
CPU time **13.07 → 3.84 seconds** (process CPU, not wall time). The reactor
CPU range was 2.77–4.62 seconds on the shared runner. This is a loopback fleet
measurement, not a physical two-computer session or a WAN capacity claim.
`--reactor-only` skips the thread-per-peer comparison on small hosts.

### Ordinary Sprout game systems

`ClientDesk.open` constructs the transport and NetClient on one native worker.
Keep its value in a transient resource (do not mark it as a save resource).
For opaque handles, implement the game's `ChangeKey` for the public lifecycle
state; put actual observed gameplay data in a separate serializable resource.
A fixed system submits `SeatStep.move_by(x, y)` (and optional `SeatCall` RPCs).
A frame system calls `poll` and applies the returned `SeatView`. A busy submit
returns the entire original command; retain any one-shot RPC until it is
accepted, and keep only the latest continuous movement sample. If a call is
not playing or rejected by its registered RPC schema, the result tells the
system why. `SeatStep.depart()` sends a disconnect and closes the socket on
the worker; allow it to finish before destroying the resource. Final Drop
joins the owned worker rather than letting it outlive an unloadable game.

See the actual [normal game systems sample and three-process verification](../../games/net-demo/README.md#replicated-networking-from-ordinary-game-systems).
The desk is native; the web bridge carries the same pure `sprout_net` packets.

Exact-pin Linux x86-64 Release receipt (Carrot 46770beb526b, actual Chromium
156.0.8078.159): incorrect certificate pin, ticket and cross-origin rejected;
native compiled UDP Stage and browser compiled Wasm NetClient used a single
authority. Browser 49 frames (37 during join), native 62 frames (41 during
join), both x=600, peer discovery, permitted and rejected RPCs, and two
clean leaves / two replies on the authority. Local IPv4 loopback, not
physical machines, latency benchmark, or H3 200-seat test.

### Real local HTTP/3 fleet receipt (#194)

The bounded native `h3_fleet` example and `scripts/check_h3_fleet.py` exercise
actual local Chromium sessions against the same H3 actor, provider and common
LinkServer admission counter. They keep all seats simultaneously live, refuse
one additional *valid* ticket after capacity is reached, verify eight mixed
64-byte datagram and 1,200-byte ordered packet echoes per seat, then retire and
re-admit a seat and verify its echo. Every payload is compared byte-for-byte;
the server must end with no live seats. The browser uses a disposable short-lived
leaf pin and trusted HTTPS origin, never disabled TLS verification.

    carrot build packages/net_link --example h3_fleet -O 0 -j1 -o h3-fleet
    python scripts/check_h3_fleet.py ./h3-fleet --seats 32 --provider /absolute/provider.so --chromium /absolute/chromium

Actual Linux x86-64 cloud observations, exact Carrot 46770beb526b, Chromium
156.0.8078.159, native example O0 and debug provider:

| live seats | exact echoes | join p50 / p99 ms | echo p50 / p99 ms | sampled server peak RSS KiB | peak threads | observed process CPU ms |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 32 | 257 | 20.9 / 41.1 | 5.0 / 9.1 | 16,824 | 15 | 260 |
| 48 | 385 | 24.8 / 45.0 | 5.3 / 8.0 | 17,864 | 15 | 300 |

Each run refused the excess valid seat, recycled the retired seat and ended
with zero remaining. These are one-run local loopback observations: joins
occurred in batches of four, all peers stayed live for eight mixed waves, and
latencies include browser polling/scheduling. RSS/thread/CPU are sampled
process counters, not a physical reference PC or network-load guarantee.
The provider's hard 64-session cap does not support a configured 200-seat
H3 authority; [Carrot #2342](https://github.com/RicardoMilos7/carrot/issues/2342)
tracks a larger bounded configuration. The separately tested 200-seat WSS
fleet is not a 200-seat H3 result.
