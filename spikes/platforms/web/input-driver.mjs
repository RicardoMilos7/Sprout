// Gate only: send one genuine Chrome input at the ready canvas, without
// changing autoplay policy. Connect only to our private profile on loopback.
import {readFile} from "node:fs/promises";
import {join} from "node:path";
import {setTimeout as sleep} from "node:timers/promises";
const [profile, page] = process.argv.slice(2);
const until = Date.now() + 40000;
async function wait(read, target) {
    for (; Date.now() < until; await sleep(50)) {
        const found = await read(); if (found) return found;
    }
    throw Error("timed out waiting for " + target);
}
const port = await wait(async () => {
    try { return (await readFile(join(profile, "DevToolsActivePort"), "utf8")).split("\n")[0].match(/^\d+$/)?.[0]; }
    catch (e) { if (e.code !== "ENOENT") throw e; }
}, "Chrome debugger");
const wsUrl = await wait(async () => {
    const tabs = await (await fetch("http://127.0.0.1:" + port + "/json/list")).json();
    return tabs.find(t => t.type === "page" && t.url === page)?.webSocketDebuggerUrl;
}, "local verifier");
const endpoint = new URL(wsUrl);
if (endpoint.hostname !== "127.0.0.1" || endpoint.port !== port || endpoint.protocol !== "ws:")
    throw Error("nonlocal Chrome target");
const socket = new WebSocket(wsUrl);
const pending = new Map(); let seq = 0;
socket.onmessage = ({data}) => {
    const msg = JSON.parse(data); const p = pending.get(msg.id); if (!p) return;
    pending.delete(msg.id); if (msg.error) p.reject(Error(JSON.stringify(msg.error))); else p.resolve(msg.result);
};
await new Promise((resolve, reject) => { socket.onopen = resolve; socket.onerror = reject; });
function call(method, params) {
    return new Promise((resolve, reject) => {
        const id = ++seq; pending.set(id, {resolve,reject}); socket.send(JSON.stringify({id,method,params}));
    });
}
try {
    const point = await wait(async () => {
        const r = await call("Runtime.evaluate", {returnByValue: true, expression:
            '(() => {const e=document.querySelector("canvas[data-sprout-audio-ready]"); if (!e) return null; e.scrollIntoView(); const b=e.getBoundingClientRect();return {x:b.x+b.width/2,y:b.y+b.height/2};})()'});
        if (r.exceptionDetails) throw Error(r.exceptionDetails.text);
        return r.result.value;
    }, "live canvas");
    await call("Input.dispatchMouseEvent", {type:"mousePressed", ...point, button:"left", buttons:1, clickCount:1});
    await call("Input.dispatchMouseEvent", {type:"mouseReleased", ...point, button:"left", buttons:0, clickCount:1});
} finally { socket.close(); }
