// The same browser-compatible transport joined 200 native reactor seats over
// real TLS. The separate ws_fleet example verifies exactly 1600 echoes.
// NODE_EXTRA_CA_CERTS=cert.pem node browser_fleet.mjs wss://127.0.0.1:PORT/
import assert from "node:assert/strict";
import { BrowserLink } from "../browser/link.mjs";

const url = process.argv[2];
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
async function waitFor(condition, description, ms = 10000) {
    const until = Date.now() + ms;
    while (Date.now() < until) {
        if (condition()) return;
        await sleep(5);
    }
    throw new Error(description);
}

const wrong = new BrowserLink(url, "wrong pass");
await waitFor(() => wrong.state !== "joining", "refusal timed out");
assert.equal(wrong.state, "refused");
assert.equal(wrong.send(new Uint8Array(1)), false);
const peers = [];
try {
    // Limit admission concurrency (server intentionally permits four pending
    // callbacks from one IP). All established peers remain connected.
    for (let i = 0; i < 200; i++) {
        const link = new BrowserLink(url, "fleet-demo");
        peers.push(link);
        await waitFor(() => link.state !== "joining", "browser seat timed out");
        assert.equal(link.state, "open", link.reason);
    }
    const enc = new TextEncoder();
    const dec = new TextDecoder();
    let verified = 0;
    for (let wave = 0; wave < 8; wave++) {
        const waiting = new Set(peers.keys());
        for (const [seat, link] of peers.entries()) {
            assert(link.send(enc.encode(wave + ":" + seat)));
        }
        await waitFor(() => {
            for (const seat of [...waiting]) {
                const packets = peers[seat].take();
                if (packets.length === 0) continue;
                assert.deepEqual(packets.map(p => dec.decode(p)), [wave + ":" + seat]);
                waiting.delete(seat);
                verified++;
            }
            return waiting.size === 0;
        }, "fleet echo timed out");
        await sleep(250);
    }
    assert.equal(verified, 1600);
    assert(peers.every(p => p.dropped === 0));
    console.log("PASS: policy refusal, 200 open verified browser-style seats, 1600 exact echoes");
} finally {
    for (const link of peers) link.close();
}
