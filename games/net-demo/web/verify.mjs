// Use the same guest and BrowserLink as index.html with Node's WebSocket API.
// python scripts/check_net_browser.py <native systems binary> <browser dist>
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { connect } from "./host.mjs";

const source = await readFile(new URL("./sprout.wasm", import.meta.url));
const session = await connect(process.argv[2], "ordinary-replication-demo", source);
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
    assert(result?.x >= 600 && result?.pong && result?.rejected && result?.seen && waiting >= 12);
    console.log("WASM SYSTEMS frames=" + frames + " waiting=" + waiting + " x=" + result.x + " peer=true pong=true rejected=true");
} finally {
    session.close();
}
