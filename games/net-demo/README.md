# Tag over the network

A small game for two to eight players on [`sprout_net`](../../packages/net/README.md) and
[`sprout_net_link`](../../packages/net_link/README.md). Yellow is you, blue the others.
Arrows or WASD walk, Space tags the player with the white frame, Escape leaves. A dot
above a player is a point.

```sh
carrot build games/net-demo --release --locked -o net-demo

./net-demo host                         # a server and a player at this computer
./net-demo join 192.168.1.20 cert.pem   # the second player
./net-demo serve play.example.org       # or: a server without a window
./net-demo join localhost --bad         # 150 ms, 5% loss, 10% disorder each way
```

The server writes `net-demo-cert.pem`, a certificate it made for itself and for the name
given after `serve` or `host`. Take that file to the other computer. The names inside are
that name, `localhost` and `127.0.0.1`: start the server with the address the others use.
`web` in place of `join` takes the way of a browser.

## The check

`net-demo check` plays a match of two scripted players against a server in the same
process, over real sockets: one on UDP, one on a WebSocket. On top of them lies a
simulated network, `NetSimConfig.typical_wan(2027)`: 150 ms each way, up to 15 ms more or
less, 5% of the packets lost, 10% out of order. Half way the first player's network is cut
for three seconds. It fails unless

- both are where the server has them at the end, and each sees the other there,
- the server never moved a player elsewhere than their own computer had shown,
- the lost player returned to the same place, and
- four of five tags or more hit what the player saw.

Measured on December 29, 2026, on Windows 11 (Ryzen 7 5800X3D), 24 s:

| | UDP | WebSocket |
| --- | --- | --- |
| Times the server moved the player back | 0 | 0 |
| Measured way there and back | 348 ms | 367 ms |
| Sent to the server, average / worst second | 2.0 / 2.4 kB/s | 2.4 / 2.7 kB/s |
| Sent by the server, average / worst second | 1.0 / 1.2 kB/s | 1.0 / 1.2 kB/s |

22 of 23 tags were good. Six more runs of 23 to 28 s each had no wrong guess and 18 of 20
to 27 of 27 good tags. A tag that is lost twice comes too late, and one on its way when
the network is cut gets no answer. Bytes are those of the session: sealing adds 32 to
each UDP packet, and IP and UDP 28 more.

## Two-computer acceptance

On the first computer, start `net-demo host 192.168.1.20` using its actual LAN
address, then copy `net-demo-cert.pem` (the public certificate, not a private
key) to the second computer. Connect the second with
`net-demo join 192.168.1.20 net-demo-cert.pem`. Both TCP and UDP use port 7777.
Use `net-demo web 192.168.1.20 net-demo-cert.pem` instead to test secure
WebSocket. Reject an incorrect certificate before accepting the correct one.
This example accepts everyone who trusts its test host; it is not an account
service for a public game.

Record the two OSes, transport, whether the join window continued drawing,
whether both players saw the same position and score after a tag, and whether
leaving/rejoining produced a clean return. Repeat once with `--bad`. This is a
manual qualification recipe. The loopback test above does not certify it on
physical computers or an actual lossy internet link.

The new pinned Carrot provider exposes secure WebTransport sessions. The
ordinary systems browser sample also has an optional H3 listener with its
own UDP port and short-lived ticket admission. WSS remains the portable
browser route; see the web README for the real Chromium acceptance gate and
provider setup. The manual physical two-computer qualification is separate.

## Replicated networking from ordinary game systems

The headless [systems example](examples/systems.ct) is a real
`sprout_game.Stage` with resources and registered Startup, Fixed and Update
systems. The transient Network resource owns a ClientDesk. Fixed submits
movement and RPC commands; Update applies completed replicated state, observes
another player and consumes a server RPC. The socket and NetClient never run
on those system calls. A schema-rejected RPC is reported as a typed error.

```sh
carrot build games/net-demo --example systems --locked --offline -j1 -o systems
python3 scripts/check_net_systems.py ./systems
```

The runner starts **three independent processes**, a server and two actual
game Stages, one using sealed UDP and one using WSS. The server deliberately
holds each seat's admission for 500 ms. On Linux x86-64, exact Carrot
`21d84931de7f`, the UDP Stage advanced 63 frames (41 waiting), and the WSS
Stage advanced 62 (39 waiting). Both saw the other player, moved to x=600,
verified the server's 41→42 response, observed rejection of an unknown RPC
and departed. The authoritative server recorded exactly two responses and
two departures, x=600. These are native local processes, not the two-computer
LAN qualification above.
