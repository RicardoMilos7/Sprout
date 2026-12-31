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
cp games/net-demo/web/{index.html,host.mjs,proof.mjs,verify.mjs} net-site/
cp packages/net_link/browser/link.mjs net-site/
python3 scripts/check_net_browser.py ./systems net-site
```

The check runs three independent processes. A native server accepts the
native UDP Stage and actual compiled browser Wasm client at the same time.
Node 22 or newer supplies the browser-compatible WebSocket API, using
only the generated authority for the temporary server. On Linux, an installed
Chromium and certutil (libnss3-tools) also run the same proof in a real browser:

```sh
python3 scripts/check_net_browser.py ./systems net-site --chromium "$CHROMIUM"
```

The Chrome runner imports the one-day, disposable CA into a new test profile
and validates the IP-SAN leaf with NSS. It does not change the normal user
profile, disable TLS verification or switch off the browser sandbox.

For the interactive page, start `systems serve DIRECTORY` (create DIRECTORY
first) and use the listener port in DIRECTORY/port. Use
`python3 -m http.server 8000 --bind 127.0.0.1 --directory net-site`, open the
page, enter `wss://127.0.0.1:PORT/` and game pass
`ordinary-replication-demo`. The browser must trust the authority's public CA certificate
(DIRECTORY/trusted.pem); the authority creates it for this test session and
signs the IP-SAN leaf (DIRECTORY/leaf.pem). Neither private key is written.
The browser will reject an untrusted listener; use an isolated testing profile
and remove that profile when finished. Do not alter your everyday browser's
trust settings. There is no insecure WebSocket or disabled TLS option.

Move with the arrow keys or W/A/S/D, and ask the server for the 41→42 response.
Start a second client in another tab to see synchronized peers, or run
`systems udp DIRECTORY` in another process. This authority is an acceptance
fixture: it deliberately delays admission by 500 ms, supports two seats, and
its test session lasts 20 seconds. Production games should supply their own
admission and lifecycle policy. Do not reuse the sample pass for a service.

On destruction, the WebSocket bridge sends the guest's disconnect result,
closes the socket, and drops the native-shaped guest state exactly once.
Cancellation during module loading prevents a late connection; cancellation during admission closes the pending WebSocket.
Physical-browser or two-computer testing is separate from the Node-Wasm gate.

## Measured execution

On Linux x86-64, exact Carrot `21d84931de7f`, the release browser module was
**81,013 bytes** and its generated ES loader **29,447 bytes**. Real wasm32-browser
under Node's WebSocket API and a separate native UDP Stage joined the same
native authority. The native Stage ran 61 frames (40 waiting), the Wasm
client 46 (34 waiting). Both reached x=600, saw another seat, received 42,
reported the invalid RPC, and departed; the server recorded two responses and
two departures. The actual Wasm packet-batch test also passed (1/1). This is
network and Wasm runtime evidence, not a physical browser-rendering or WAN
benchmark. The real Chromium test is in hosted CI; local execution was blocked
by the missing Chromium binary and unavailable browser download.

The complete gate was rerun after switching to the disposable CA/IP-SAN leaf:
native UDP and WSS Stages advanced 61/60 frames (40/37 waiting), and in a
separate test the native UDP Stage and actual Wasm client advanced 60/46
frames (40/35 waiting). Both tests recorded two server responses, two graceful
departures and x=600. NSS certificate validation and independent OpenSSL
IP-address verification also passed on the actual Carrot-created CA/leaf.

## Optional WebTransport route

The browser accepts an HTTPS game endpoint for WebTransport or the existing
wss:// endpoint for WebSocket. The H3 endpoint needs the native Carrot
WebTransport provider installed on the dedicated authority, a distinct UDP
port, a TLS certificate appropriate for the browser, and exact HTTPS
origin/authority/path configuration. Use a short-lived URL-safe admission
ticket, not an account password.

The separate acceptance fixture runs a real Chromium Wasm guest with a
native UDP Stage on one authority; it tests wrong certificate pins, tickets,
and origins before joining the real game. It uses a generated short-lived
leaf, the standard explicit certificate hash option for the test fixture,
and an isolated browser trust database. It never disables certificate
validation.

    python scripts/check_net_webtransport.py /path/to/systems /path/to/web-dist --provider /absolute/libcarrot_webtransport_provider.so --chromium /path/to/chromium

The native example's serve-h3 mode is configured by the script inside its
private temporary directory. No keys are committed or placed in a user's
normal trust store. The optional protocol is not a physical two-PC or WAN
capacity measurement.
