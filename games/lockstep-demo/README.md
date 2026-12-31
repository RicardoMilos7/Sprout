# County Ledger: an input-only multiplayer strategy game

Two independently running Sprout games keep one accounting ledger. The server
simulates seat zero and the authenticated peer owns seat one. The game itself
registers a typed `Harvest` message and a fixed system that reads `TurnInputs`,
folding both players' moves in seat order. The server sends only the input
authority's decisions, never position or resource updates each tick.

```sh
carrot build games/lockstep-demo --release --locked --offline -j1 -o /tmp/sprout-lockstep
python3 games/lockstep-demo/run.py /tmp/sprout-lockstep
```

The local test starts an actual encrypted UDP server and an independent player.
The server has already applied four turns. The new player gets a bounded, compressed SPS2 campaign save
from tick two, restores its own Stage, catches up using the recorded turns, then
contributes inputs to each new simulation tick. A seeded impairment queue models
150 ms one-way delay, 5% loss and reordering in both directions. The assertion
requires slow-seat waiting and a real reliable retry after intentionally losing
the first checkpoint packet even if the modeled loss hits acknowledgments only. The demo
then opens the saved input history in a separate replay process and compares
its Stage trace to both network peers and an independent arithmetic oracle. Finally it deliberately changes one
field and checks that the diagnostic gives the first divergent entity and field.

Use the exact same content, simulation build and protocol on all peers. The
sample credential and temporary certificate are for local testing, not public
servers. A real lobby binds each authenticated account to its own seat and
negotiates compatibility before publishing a checkpoint. This is a headless
loopback test, not a physical two-computer session or a WAN capacity benchmark.

For the smallest offline example, see [a typed local turn](../../packages/game/examples/lockstep_local.ct).
The example source also checks for wasm32-browser, Android arm64, Windows x64
and macOS arm64 without importing a native transport.

On Linux x86-64 at Carrot `21d84931de7f`, the authority, remote process and
replay agreed at tick 24 with digest `4320371132915387250`. The independent
arithmetic oracle found 387 grain and ledger `7439663107937884838`. The peer
loaded an 882-byte SPS2 checkpoint, the server detected a late seat, and the
forced checkpoint loss produced six reliable retransmits in this run. The
injected mismatch was reported as `tick 24 entity 42 County.grain`.

### Replacing a lost connection

The demo also deliberately drops its first remote connection after turn 12.
It discards the old Stage, opens a different authenticated UDP seat with the
same remote credential, and starts a fresh reliable lane. The authority
retires the old transport, sends the bounded turn-two campaign again, and
replays its retained input history through the current authoritative turn.
The returning game reconstructs its world, then contributes new turns. The
runner requires two complete checkpoint restorations and an authenticated
replacement at turn 12 before checking the same final digest and mismatch
oracle. This exercise runs the existing wire and save protocol, not a local
simulation of reconnect. Production games must bind a distinct credential to
each seat; the sample only authorizes its one designated remote seat.

The actual native Debug executable at Carrot `21d84931de7f` passed that
replacement scenario on Linux x86-64: two independent 882-byte SPS2 restores,
a new authenticated link at tick 12, 2 modeled packet drops plus the forced
first loss, and 11 reliable retransmissions. The final state digest was still
`4320371132915387250` at tick 24 and the independent replay and arithmetic
oracle agreed. The mismatch checker still named `tick 24 entity 42 County.grain`.
The native CI lane runs the full scenario on Linux x64, Windows x64, and
Apple Silicon. Physical multi-computer behavior remains a separate test.
