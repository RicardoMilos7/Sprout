import { test } from "node:test";
import assert from "node:assert/strict";
import { BrowserLink, JOIN_PROTOCOL, MAX_PACKET_BYTES } from "../browser/link.mjs";

// A fake only tests JavaScript queue, cancellation and timing transitions;
// browser_client.mjs and the fleet test verify the actual network separately.
class Socket {
    static OPEN = 1;
    static CLOSING = 2;
    static last;
    readyState = 0;
    bufferedAmount = 0;
    sent = [];
    constructor(url, protocol) {
        this.url = url;
        this.requested = protocol;
        Socket.last = this;
    }
    upgrade(protocol = JOIN_PROTOCOL) {
        this.readyState = 1;
        this.protocol = protocol;
        this.onopen?.();
    }
    message(data) { this.onmessage?.({ data }); }
    send(data) { this.sent.push(data); }
    close() { this.readyState = 2; }
    end(code = 1000) { this.readyState = 3; this.onclose?.({ code }); }
}
globalThis.WebSocket = Socket;
const url = "wss://localhost:7777/";
const frame = () => new ArrayBuffer(MAX_PACKET_BYTES);

test("no application packet before authenticated admission; binary only after", () => {
    const link = new BrowserLink(url, "pass");
    const socket = Socket.last;
    assert.equal(socket.requested, JOIN_PROTOCOL);
    assert.equal(link.send(new Uint8Array(1)), false);
    socket.upgrade();
    assert.deepEqual(socket.sent, ["pass"]);
    assert.equal(link.send(new Uint8Array(1)), false);
    socket.message("sprout-seat-accepted");
    assert.equal(link.state, "open");
    assert.equal(link.send(new Uint8Array(1)), true);
    assert.equal(socket.sent.length, 2);
    socket.message(frame());
    assert.equal(link.take()[0].byteLength, MAX_PACKET_BYTES);
    assert.equal(link.take().length, 0);
    socket.message("wrong");
    assert.equal(link.state, "failed");
});

test("cancel, denied admission, old server, and timeout do not publish a seat", async () => {
    let link = new BrowserLink(url, "pass");
    const cancelled = Socket.last;
    link.close();
    cancelled.upgrade();
    cancelled.message("sprout-seat-accepted");
    assert.equal(link.state, "cancelled");
    assert.equal(cancelled.sent.length, 0);
    link = new BrowserLink(url, "");
    Socket.last.upgrade();
    Socket.last.onerror();
    Socket.last.end(1008);
    assert.equal(link.state, "refused");
    link = new BrowserLink(url, "");
    Socket.last.upgrade("");
    assert.equal(link.state, "failed");
    link = new BrowserLink(url, "", 5);
    await new Promise(resolve => setTimeout(resolve, 20));
    assert.equal(link.state, "failed");
    assert.match(link.reason, /timed out/);
});

test("bounded packet queue and browser send backpressure", () => {
    const link = new BrowserLink(url, "");
    const socket = Socket.last;
    socket.upgrade();
    socket.message("sprout-seat-accepted");
    for (let i = 0; i < 300; i++) socket.message(frame());
    assert.equal(link.take().length, 256);
    assert.equal(link.dropped, 44);
    socket.bufferedAmount = 16384;
    assert.equal(link.send(new Uint8Array(1)), false);
    assert.equal(link.dropped, 45);
    assert.throws(() => link.send(new Uint8Array(MAX_PACKET_BYTES + 1)));
    socket.message(new ArrayBuffer(MAX_PACKET_BYTES + 1));
    assert.equal(link.state, "failed");
    assert.equal(link.take().length, 0);
});

test("reject unsafe and oversized connection configuration before opening a socket", () => {
    assert.throws(() => new BrowserLink("ws://localhost", ""));
    assert.throws(() => new BrowserLink("wss://name:pass@localhost/", ""));
    assert.throws(() => new BrowserLink(url, "é".repeat(513)));
    assert.throws(() => new BrowserLink(url, "", 0));
});

test("a remote close retains its final already-admitted binary packet", () => {
    const link = new BrowserLink(url, "");
    const socket = Socket.last;
    socket.upgrade();
    socket.message("sprout-seat-accepted");
    socket.message(new Uint8Array([19]).buffer);
    socket.end();
    assert.equal(link.state, "closed");
    assert.deepEqual(link.take().map(p => [...p]), [[19]]);
    assert.equal(link.send(new Uint8Array(1)), false);
});
