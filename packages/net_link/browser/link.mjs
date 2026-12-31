// MIT. The browser transport for sprout_net; it carries bytes, not simulation.
// Use a browser-trusted certificate. There is deliberately no trust bypass.
export const JOIN_PROTOCOL = "sprout-join-v1";
export const MAX_PACKET_BYTES = 1200;
const JOIN_ACCEPTED = "sprout-seat-accepted";
const RECEIVE_WINDOW = 256;
const SEND_BUFFER = 16384;

/**
 * An asynchronous game seat for a browser (or Node's WebSocket API).
 * Create while your game continues drawing; expose state and failure in your UI.
 * Once open, hand take() packets to NetClient.receive and send() its outgoing
 * packets. Like UDP, a saturated buffer drops packets; the game's reliable
 * channels take care of retries. Never send an application packet before open.
 */
export class BrowserLink {
    #socket;
    #timer;
    #state = "joining";
    #why = "";
    #queue = [];
    #dropped = 0;

    constructor(url, password, timeoutMs = 10000) {
        const address = new URL(url);
        if (address.protocol !== "wss:" || address.username || address.password || address.hash ||
            address.href.length > 2048) {
            throw new TypeError("expected a bounded wss:// game server URL");
        }
        if (typeof password !== "string" || new TextEncoder().encode(password).byteLength > 1024) {
            throw new TypeError("expected a game pass of at most 1024 UTF-8 bytes");
        }
        if (!Number.isSafeInteger(timeoutMs) || timeoutMs < 1 || timeoutMs > 60000) {
            throw new RangeError("join timeout must be 1..60000 ms");
        }
        const socket = new WebSocket(address.href, JOIN_PROTOCOL);
        this.#socket = socket;
        socket.binaryType = "arraybuffer";
        const fail = (why) => this.#finish("failed", why);
        this.#timer = setTimeout(() => fail("game admission timed out"), timeoutMs);
        socket.onopen = () => {
            if (this.#state !== "joining") return;
            if (socket.protocol !== JOIN_PROTOCOL) {
                fail("this server does not support verified WSS admission; update it");
                return;
            }
            try {
                socket.send(password);
            } catch {
                fail("the game pass could not be sent");
            }
        };
        socket.onmessage = ({ data }) => {
            if (this.#state === "joining") {
                if (data !== JOIN_ACCEPTED) {
                    fail("server did not acknowledge the WSS seat");
                    return;
                }
                clearTimeout(this.#timer);
                this.#state = "open";
                return;
            }
            if (this.#state !== "open") return;
            if (!(data instanceof ArrayBuffer) || data.byteLength > MAX_PACKET_BYTES) {
                fail("the server sent an invalid game packet");
                return;
            }
            if (this.#queue.length >= RECEIVE_WINDOW) {
                this.#dropped++;
                return;
            }
            this.#queue.push(new Uint8Array(data));
        };
        // Browsers often deliver a generic error immediately before onclose.
        // Wait for that close so a policy denial (1008) stays distinguishable.
        socket.onerror = () => {
            if (this.#state === "joining" || this.#state === "open") {
                this.#why = "the secure game connection failed";
            }
        };
        socket.onclose = ({ code }) => {
            if (this.#state === "joining") {
                this.#finish(code === 1008 ? "refused" : "failed",
                    code === 1008 ? "the server did not let us in" : (this.#why || "the secure game connection closed"));
            } else if (this.#state === "open") {
                // Messages received before an ordinary remote close still
                // belong to this session, including its final game packet.
                this.#finish("closed", this.#why, true);
            }
        };
    }

    get state() { return this.#state; }
    get reason() { return this.#why; }
    get dropped() { return this.#dropped; }

    /** Owned binary packets which arrived since the previous frame. */
    take() {
        const out = this.#queue;
        this.#queue = [];
        return out;
    }

    /** True only when a bounded packet actually enters the browser's buffer. */
    send(packet) {
        if (!(packet instanceof Uint8Array) || packet.byteLength > MAX_PACKET_BYTES) {
            throw new TypeError("expected a game packet of at most 1200 bytes");
        }
        if (this.#state !== "open" || this.#socket.readyState !== WebSocket.OPEN) return false;
        if (this.#socket.bufferedAmount + packet.byteLength > SEND_BUFFER) {
            this.#dropped++;
            return false;
        }
        try {
            this.#socket.send(packet);
            return true;
        } catch {
            this.#finish("failed", "the game packet could not be sent");
            return false;
        }
    }

    /** Safe while a TLS handshake is pending; no late seat is published. */
    close() {
        if (this.#state === "joining") this.#finish("cancelled", "");
        else if (this.#state === "open") this.#finish("closed", "");
    }

    #finish(state, why, preservePackets = false) {
        clearTimeout(this.#timer);
        this.#state = state;
        this.#why = why;
        if (!preservePackets) this.#queue = [];
        if (this.#socket.readyState < WebSocket.CLOSING) {
            this.#socket.close(1000);
        }
    }
}

/**
 * Actual HTTP/3 WebTransport transport for sprout_net. The server requires
 * one URL-safe, short-lived ticket and acknowledges admission over one
 * framed bidirectional stream. Datagram-sized packets are best effort;
 * full 1200-byte packets fall back to bounded reliable framing when needed.
 * BrowserLink's WSS route remains available explicitly on older browsers.
 */
export class WebTransportLink {
    #transport;
    #timer;
    #state = "joining";
    #why = "";
    #queue = [];
    #dropped = 0;
    #streamWriter;
    #datagramWriter;
    #streamReader;
    #datagramReader;
    #pending = 0;

    constructor(url, ticket, timeoutMs = 10000, options = {}) {
        const address = new URL(url);
        if (typeof globalThis.WebTransport !== "function") {
            throw new TypeError("WebTransport is unavailable; choose the secure WSS endpoint instead");
        }
        if (address.protocol !== "https:" || address.username || address.password ||
            address.hash || address.search || address.href.length > 2048) {
            throw new TypeError("expected an HTTPS WebTransport game route without a query");
        }
        if (typeof ticket !== "string" || !/^[A-Za-z0-9._~-]{1,128}$/.test(ticket)) {
            throw new TypeError("expected a short-lived URL-safe WebTransport ticket");
        }
        if (!Number.isSafeInteger(timeoutMs) || timeoutMs < 1 || timeoutMs > 60000) {
            throw new RangeError("join timeout must be 1..60000 ms");
        }
        address.searchParams.set("ticket", ticket);
        const config = {};
        // Standard browser certificate pinning for a disposable trusted test
        // leaf (or deployment owner pin). Never allow disabled verification.
        if (options.serverCertificateHashes !== undefined) {
            config.serverCertificateHashes = options.serverCertificateHashes;
        }
        this.#transport = new WebTransport(address.href, config);
        this.#timer = setTimeout(() => this.#finish("failed", "WebTransport admission timed out"), timeoutMs);
        this.#transport.closed.then(
            () => this.#remoteClose("the secure WebTransport connection closed"),
            () => this.#remoteClose("the secure WebTransport connection failed"));
        void this.#start();
    }

    async #start() {
        try {
            await this.#transport.ready;
            if (this.#state !== "joining") return;
            const stream = await this.#transport.createBidirectionalStream();
            if (this.#state !== "joining") {
                void stream.readable.cancel().catch(() => {});
                void stream.writable.abort().catch(() => {});
                return;
            }
            this.#streamWriter = stream.writable.getWriter();
            this.#streamReader = stream.readable.getReader();
            this.#datagramWriter = this.#transport.datagrams.writable.getWriter();
            this.#datagramReader = this.#transport.datagrams.readable.getReader();
            void this.#readDatagrams();
            await this.#readFrames();
        } catch {
            if (this.#state === "joining" || this.#state === "open") {
                this.#finish("failed", "secure WebTransport admission or connection failed");
            }
        }
    }

    #active() { return this.#state === "joining" || this.#state === "open"; }
    #queuePacket(packet) {
        if (this.#state !== "open") return;
        if (!(packet instanceof Uint8Array) || packet.length === 0 || packet.length > MAX_PACKET_BYTES) {
            this.#finish("failed", "invalid WebTransport game packet");
            return;
        }
        if (this.#queue.length === RECEIVE_WINDOW) {
            this.#dropped++;
            return;
        }
        this.#queue.push(packet.slice());
    }
    #receiveFrame(packet) {
        if (this.#state === "joining") {
            if (new TextDecoder().decode(packet) !== JOIN_ACCEPTED) {
                this.#finish("failed", "server did not acknowledge the WebTransport seat");
                return;
            }
            clearTimeout(this.#timer);
            this.#state = "open";
        } else {
            this.#queuePacket(packet);
        }
    }
    async #readFrames() {
        let header = 0, prefix = 0, body, used = 0;
        try {
            while (this.#active()) {
                const {done, value} = await this.#streamReader.read();
                if (done) {
                    this.#remoteClose("game stream closed");
                    return;
                }
                for (const byte of value) {
                    if (!this.#active()) return;
                    if (prefix < 2) {
                        header |= byte << (8 * prefix++);
                        if (prefix === 2) {
                            if (header === 0 || header > MAX_PACKET_BYTES) {
                                this.#finish("failed", "invalid game stream frame size");
                                return;
                            }
                            body = new Uint8Array(header);
                        }
                    } else {
                        body[used++] = byte;
                        if (used === header) {
                            this.#receiveFrame(body);
                            header = prefix = used = 0;
                            body = undefined;
                        }
                    }
                }
            }
        } catch {
            if (this.#active()) this.#finish("failed", "the game stream failed");
        }
    }
    async #readDatagrams() {
        try {
            while (this.#active()) {
                const {done, value} = await this.#datagramReader.read();
                if (done) return;
                this.#queuePacket(value);
            }
        } catch {
            // The reliable stream remains responsible for fatal session
            // failure; datagrams themselves are best effort.
        }
    }
    get state() { return this.#state; }
    get reason() { return this.#why; }
    get dropped() { return this.#dropped; }
    take() {
        const out = this.#queue;
        this.#queue = [];
        return out;
    }
    send(packet) { return this.#send(packet, false); }
    // The host's explicit game-leave packet uses ordered stream framing,
    // allowing a graceful FIN rather than abandoning a final datagram.
    sendReliable(packet) { return this.#send(packet, true); }
    #send(packet, reliable) {
        if (!(packet instanceof Uint8Array) || packet.length === 0 || packet.length > MAX_PACKET_BYTES) {
            throw new TypeError("expected a game packet of 1..1200 bytes");
        }
        if (this.#state !== "open") return false;
        const datagram = !reliable && packet.length <= this.#transport.datagrams.maxDatagramSize;
        const writer = datagram ? this.#datagramWriter : this.#streamWriter;
        const count = packet.length + (datagram ? 0 : 2);
        // Keep a separate byte budget, independent of the browser's units or
        // high-water mark. No unbounded promises or borrowed Wasm views.
        if (this.#pending + count > SEND_BUFFER || writer.desiredSize === null || writer.desiredSize <= 0) {
            this.#dropped++;
            return false;
        }
        let bytes;
        if (datagram) bytes = packet.slice();
        else {
            bytes = new Uint8Array(count);
            bytes[0] = packet.length & 255;
            bytes[1] = packet.length >>> 8;
            bytes.set(packet, 2);
        }
        this.#pending += count;
        writer.write(bytes).catch(() => {
            this.#dropped++;
            if (!datagram && this.#active()) this.#finish("failed", "the game stream write failed");
        }).finally(() => { this.#pending -= count; });
        return true;
    }
    close() {
        if (this.#state === "joining") this.#finish("cancelled", "");
        else if (this.#state === "open") {
            // Ordered writes queued before close reach the stream's FIN.
            // Wait only a bounded time for the peer to close its session.
            this.#state = "closing";
            this.#queue = [];
            this.#timer = setTimeout(() => this.#finish("closed", ""), 1500);
            void this.#streamWriter.close().catch(() => this.#finish("closed", ""));
        }
    }
    #remoteClose(why) {
        if (this.#state === "joining") this.#finish("failed", why);
        else if (this.#state === "open") this.#finish("closed", why, true);
        else if (this.#state === "closing") this.#finish("closed", "");
    }
    #finish(state, why, preservePackets = false) {
        clearTimeout(this.#timer);
        this.#state = state;
        this.#why = why;
        if (!preservePackets) this.#queue = [];
        for (const reader of [this.#streamReader, this.#datagramReader]) {
            if (reader) void reader.cancel().catch(() => {});
        }
        for (const writer of [this.#streamWriter, this.#datagramWriter]) {
            if (writer) void writer.abort().catch(() => {});
        }
        try { this.#transport.close(); } catch {}
    }
}
