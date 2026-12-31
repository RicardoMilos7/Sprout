// Joins a Sprout server the way a web page does. The same browser transport is
// used directly, with no Node-only socket or certificate verification bypass.
// NODE_EXTRA_CA_CERTS=cert.pem node browser_client.mjs wss://localhost:7777/
import { BrowserLink } from "../browser/link.mjs";

const link = new BrowserLink(process.argv[2], process.argv[3] ?? "");
// NetClient sends this first; real games obtain these bytes from its outgoing().
const asked = new DataView(new ArrayBuffer(16 + 9));
asked.setUint32(0, 0x53505254, true);
asked.setUint16(4, 1, true);
asked.setUint16(14, 9, true);
asked.setUint8(16, 1);
asked.setBigUint64(17, 0x1234567890n, true);

const fail = (why) => { console.error("FAIL: " + why); process.exit(1); };
let sent = false;
const until = Date.now() + 10000;
while (Date.now() < until) {
    if (link.state !== "joining" && link.state !== "open") fail(link.reason);
    if (!sent && link.state === "open") sent = link.send(new Uint8Array(asked.buffer));
    for (const data of link.take()) {
        const answer = new DataView(data.buffer, data.byteOffset, data.byteLength);
        const right = data.byteLength === 16 + 25 && answer.getUint32(0, true) === 0x53505254
            && answer.getUint8(16) === 2 && answer.getBigUint64(17, true) === 0x1234567890n;
        if (!right) fail("not the server's challenge");
        link.close();
        console.log("PASS: browser transport joined over TLS and got the server's challenge");
        process.exit(0);
    }
    await new Promise(resolve => setTimeout(resolve, 10));
}
fail("no answer in 10 s");
