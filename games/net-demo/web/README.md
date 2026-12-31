# Network yard: real browser-target Sprout networking

This is a portable client for the ordinary sample authority in
`games/net-demo/examples/systems.ct`. The real Carrot NetClient is compiled
to `wasm32-browser`. It owns schema-checked RPCs, prediction, authoritative
reconciliation, interpolation and reliable and unreliable channels.
JavaScript owns only the browser's WebSocket, input, and Canvas2D view.
Packets are batched as a little-endian 16-bit length followed by each payload;
the guest validates the whole incoming batch before mutating simulation state.
A bounded copied snapshot publishes all visible positions at once, not one
host call for every entity coordinate.

Build both real clients and the native server with the pinned compiler:

```sh
carrot build games/net-demo --example systems --locked --offline -j1 -o systems
mkdir -p net-site
carrot build games/net-demo/web --target wasm32-browser --release --locked --offline -j1 -o net-site/sprout.wasm
cp games/net-demo/web/{index.html,host.mjs,verify.mjs} net-site/
cp packages/net_link/browser/link.mjs net-site/
python3 scripts/check_net_browser.py ./systems net-site
```

The check runs three independent processes. A native server accepts the
native UDP Stage and actual compiled browser Wasm client at the same time.
Node 22 or newer supplies the browser-compatible WebSocket API, using
only the generated certificate for the temporary server.

For the interactive page, start `systems serve DIRECTORY` (create DIRECTORY
first) and use the listener port in DIRECTORY/port. Use
`python3 -m http.server 8000 --bind 127.0.0.1 --directory net-site`, open the
page, enter `wss://127.0.0.1:PORT/` and game pass
`ordinary-replication-demo`. The browser must trust the authority's certificate
(DIRECTORY/trusted.pem). The browser will reject an untrusted listener; use an
isolated testing profile and explicitly trust only that test certificate, or
use your own normally trusted deployment certificate. There is no insecure
WebSocket or disabled TLS option.

Move with the arrow keys or W/A/S/D, and ask the server for the 41→42 response.
Start a second client in another tab to see synchronized peers, or run
`systems udp DIRECTORY` in another process. This authority is an acceptance
fixture: it deliberately delays admission by 500 ms, supports two seats, and
its test session lasts 20 seconds. Production games should supply their own
admission and lifecycle policy. Do not reuse the sample pass for a service.

On destruction, the WebSocket bridge sends the guest's disconnect result,
closes the socket, and drops the native-shaped guest state exactly once.
Cancellation during module loading immediately closes the pending WebSocket.
Physical-browser or two-computer testing is separate from the Node-Wasm gate.
