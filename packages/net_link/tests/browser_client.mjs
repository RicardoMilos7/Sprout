// Joins a Sprout server the way a web page does: only what every browser has.
// Node checks it here: NODE_EXTRA_CA_CERTS=cert.pem node browser_client.mjs wss://localhost:7777/
const url = process.argv[2];
const socket = new WebSocket(url, "sprout-join-v1");
let admitted = false;
socket.binaryType = "arraybuffer";

// What NetClient sends first. A web game takes these bytes from NetClient.outgoing.
const asked = new DataView(new ArrayBuffer(16 + 9));
asked.setUint32(0, 0x53505254, true); // "a Sprout packet"
asked.setUint16(4, 1, true); // protocol version
asked.setUint16(14, 9, true); // unreliable, 9 bytes
asked.setUint8(16, 1); // may I join?
asked.setBigUint64(17, 0x1234567890n, true); // a random number of ours

const fail = (why) => { console.error("FAIL: " + why); process.exit(1); };
const late = setTimeout(() => fail("no answer in 10 s"), 10000);
socket.onerror = (e) => fail(e.message ?? "the connection failed");
socket.onopen = () => {
  socket.send(""); // the pass, as text
};
socket.onmessage = ({ data }) => {
  if (!admitted) {
    if (data !== "sprout-seat-accepted") return fail("the server never admitted this browser seat");
    admitted = true;
    socket.send(asked.buffer);
    return;
  }
  const answer = new DataView(data);
  const right = data.byteLength === 16 + 25 && answer.getUint32(0, true) === 0x53505254
    && answer.getUint8(16) === 2 && answer.getBigUint64(17, true) === 0x1234567890n;
  if (!right) fail("not the server's challenge");
  clearTimeout(late);
  console.log("PASS: a browser's WebSocket joined over TLS and got the server's challenge");
  socket.close();
};
