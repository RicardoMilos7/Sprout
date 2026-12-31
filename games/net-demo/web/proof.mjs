// Shared asynchronous proof for an actual browser and Node's WebSocket API.
// python scripts/check_net_browser.py <native systems binary> <browser dist>
import { connect } from "./host.mjs";

export async function playProof(url, source = undefined, transportOptions = undefined) {
    const session = await connect(url, "ordinary-replication-demo", source, undefined, transportOptions);
    let frames = 0, waiting = 0, asked = false;
    let result;
    try {
        const until = Date.now() + 15000;
        while (Date.now() < until) {
            const view = session.frame(1, 0, !asked && result?.x > 0);
            frames++;
            if (view.state === "joining") waiting++;
            else if (view.state === "playing") {
                if (!asked && result?.x > 0) asked = true;
                result = view;
                if (view.x >= 600 && view.pong && view.rejected && view.seen) break;
            } else throw Error(view.state + " " + view.reason);
            await new Promise(resolve => setTimeout(resolve, 17));
        }
        if (!(result?.x >= 600 && result?.pong && result?.rejected && result?.seen && waiting >= 12)) {
            throw Error("actual wasm client did not satisfy its replication/RPC receipt");
        }
        return "WASM SYSTEMS frames=" + frames + " waiting=" + waiting + " x=" + result.x + " peer=true pong=true rejected=true";
    } finally {
        session.close();
    }
}
