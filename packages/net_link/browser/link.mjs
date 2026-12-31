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
