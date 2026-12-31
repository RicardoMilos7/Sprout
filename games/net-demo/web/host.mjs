// MIT. The browser only supplies real WebSocket bytes, input, and presentation.
import { instantiate } from "./sprout.mjs";
import { BrowserLink, WebTransportLink, MAX_PACKET_BYTES } from "./link.mjs";

const LIMIT = 256;
function batch(packets) {
    if (packets.length > LIMIT) throw Error("too many packets");
    let size = 0;
    for (const p of packets) {
        if (p.length === 0 || p.length > MAX_PACKET_BYTES) throw Error("invalid packet length");
        size += p.length + 2;
    }
    const bytes = new Uint8Array(size);
    let at = 0;
    for (const p of packets) {
        bytes[at++] = p.length & 255;
        bytes[at++] = p.length >> 8;
        bytes.set(p, at);
        at += p.length;
    }
    return bytes;
}
function packets(bytes) {
    if (bytes.length > LIMIT * (MAX_PACKET_BYTES + 2)) throw Error("oversized packet batch");
    const result = [];
    let at = 0;
    while (at < bytes.length) {
        if (bytes.length - at < 2) throw Error("truncated packet header");
        const n = bytes[at] | (bytes[at + 1] << 8);
        at += 2;
        if (!n || n > MAX_PACKET_BYTES || n > bytes.length - at || result.length >= LIMIT) {
            throw Error("invalid packet batch");
        }
        result.push(bytes.subarray(at, at + n));
        at += n;
    }
    return result;
}

/** One actual compiled Sprout NetClient (not a JS replica). */
export async function connect(url, password, source = undefined, signal = undefined, transportOptions = undefined) {
    let app, snapshot, link, leaving = false;
    const abort = () => link?.close();
    signal?.addEventListener("abort", abort, { once: true });
    try {
        app = await instantiate(source, { functions: {
            "game.take": () => batch(link.take()),
            "game.send": bytes => {
                // Validate *all* framing before sending the first packet.
                for (const packet of packets(bytes)) {
                    if (leaving && link instanceof WebTransportLink) link.sendReliable(packet);
                    else link.send(packet);
                }
                return new Uint8Array();
            },
            "game.view": bytes => {
                if (bytes.length < 12) throw Error("truncated view");
                const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.length);
                const count = v.getUint16(2, true), flags = bytes[1];
                const state = ["joining", "playing", "lost", "refused", "left"][bytes[0]];
                if (!state || flags > 7 || count > 128 || bytes.length !== 12 + count * 8) throw Error("invalid view");
                const peers = [];
                for (let at = 12; at < bytes.length; at += 8) {
                    peers.push({ x: v.getInt32(at, true), y: v.getInt32(at + 4, true) });
                }
                snapshot = { state, x: v.getInt32(4, true), y: v.getInt32(8, true), peers,
                    pong: !!(flags & 1), rejected: !!(flags & 2), seen: !!(flags & 4) };
                return new Uint8Array();
            },
        }});
        if (app.run() !== 0) throw Error("Wasm entry point failed");
        // Start admission after the guest is ready; frames can immediately
        // continue while TLS/the admission callback waits.
        if (signal?.aborted) throw Error("join cancelled");
        link = new URL(url).protocol === "https:"
            ? new WebTransportLink(url, password, 10000, transportOptions)
            : new BrowserLink(url, password);
    } catch (e) {
        signal?.removeEventListener("abort", abort);
        link?.close();
        app?.dispose();
        throw e;
    }
    let started = false, disposed = false, epoch = 0;
    function frame(x = 0, y = 0, ask = false) {
        if (disposed) throw Error("session disposed");
        if (link.state !== "open") return { state: link.state, reason: link.reason };
        if (!started) {
            const salt = crypto.getRandomValues(new BigUint64Array(1))[0];
            app.callExport("start", salt);
            epoch = performance.now();
            started = true;
        }
        const now = BigInt(Math.max(0, Math.floor(performance.now() - epoch)));
        snapshot = undefined;
        if (app.callExport("advance", now, x, y, Number(ask)) !== 1 || !snapshot) {
            throw Error("network guest rejected the frame");
        }
        return snapshot;
    }
    function close() {
        if (disposed) return;
        try {
            if (started && link.state === "open") {
                leaving = true;
                const now = BigInt(Math.max(0, Math.floor(performance.now() - epoch)));
                if (app.callExport("advance", now, 0, 0, 2) !== 1) throw Error("network guest rejected leave");
            }
        } finally {
            try { app.callExport("stop"); }
            finally {
                signal?.removeEventListener("abort", abort);
                link.close();
                app.dispose();
                disposed = true;
            }
        }
    }
    return { frame, close };
}
