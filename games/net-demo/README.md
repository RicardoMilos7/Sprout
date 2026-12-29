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
