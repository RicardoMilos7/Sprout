import {mount} from "./host.mjs";
const check = (v, message) => { if (!v) throw Error(message); };

async function offlineAndPixels() {
    const canvas = document.createElement("canvas");
    document.body.append(canvas);
    const status = document.createElement("output");
    const audio = new OfflineAudioContext(1, 960, 16000);
    const app = await mount(canvas, status, () => audio);
    const probe = document.createElement("canvas");
    probe.width = probe.height = 256;
    const pixels = probe.getContext("2d", {willReadFrequently: true});
    function colors(inside) {
        app.render(); // snapshot the actual presented canvas before the browser retires the swapchain image
        pixels.drawImage(canvas, 0, 0);
        const point = (x, y, expected) => {
            const rgba = pixels.getImageData(x,y,1,1).data;
            check([...rgba].every((v,i) => Math.abs(v - expected[i]) <= 2),
                `(${x},${y}): got ${rgba}, expected ${expected}`);
        };
        point(128, 128, inside);
        point(12, 12, [16,24,32,255]);
        point(40, 50, [16,24,32,255]);
    }
    try {
        colors([64,191,128,255]);
        canvas.dispatchEvent(new PointerEvent("pointerdown", {button:0, pointerId:7}));
        colors([255,128,64,255]);
        canvas.dispatchEvent(new PointerEvent("pointerup", {pointerId:8}));
        check(app.presses === 1 && status.textContent.startsWith("Pressed"), "unrelated pointer released capture");
        await app.lastSound();
        canvas.dispatchEvent(new KeyboardEvent("keydown", {code:"Space"}));
        canvas.dispatchEvent(new KeyboardEvent("keydown", {code:"Space", repeat:true}));
        canvas.dispatchEvent(new PointerEvent("pointercancel", {pointerId:7}));
        colors([255,128,64,255]); // a held key still owns the press
        check(app.presses === 1, "overlap/repeat retriggered the click");
        canvas.dispatchEvent(new KeyboardEvent("keyup", {code:"Space"}));
        colors([64,191,128,255]);
        canvas.dispatchEvent(new KeyboardEvent("keydown", {code:"Enter"}));
        colors([255,128,64,255]);
        check(app.presses === 2, "fresh keyboard press ignored");
        await app.lastSound();
        canvas.dispatchEvent(new Event("blur"));
        colors([64,191,128,255]);
        const pcm = (await audio.startRendering()).getChannelData(0);
        const peak = pcm.reduce((v,x) => Math.max(v, Math.abs(x)), 0);
        check(pcm.length === 960 && peak > 0.1 && peak < 0.26 && pcm[0] === 0 && Math.abs(pcm[959]) < 0.001,
            "Carrot click missing, over range, or not faded; peak=" + peak);
        check(status.textContent.startsWith("Ready"), "blur did not release input");
        return "WebGPU: triangle pixels, pointer/key overlaps, cancel and blur; Web Audio: 960 rendered PCM samples";
    } finally { app.dispose(); canvas.remove(); }
}

// A real, suspended device context must start from a trusted gesture. The
// Worklet copies the signal to the actual AudioDestinationNode and reports
// what its realtime render thread consumed (not source.start() or a timer).
async function realtime() {
    const canvas = document.createElement("canvas");
    document.body.append(canvas);
    const status = document.createElement("output");
    const context = new AudioContext({sampleRate: 48000});
    let node, app, timeout;
    try {
        await context.suspend();
        await context.audioWorklet.addModule("./live-meter.mjs");
        node = new AudioWorkletNode(context, "sprout-live-meter",
            {numberOfInputs: 1, numberOfOutputs: 1, outputChannelCount: [1]});
        node.connect(context.destination);
        const reading = new Promise((resolve, reject) => {
            node.port.onmessage = event => resolve(event.data);
            node.onprocessorerror = () => reject(Error("live AudioWorklet stopped"));
        });
        app = await mount(canvas, status, () => context, () => node);
        let trusted = false;
        canvas.addEventListener("pointerdown", event => { trusted = event.isTrusted; }, {once: true});
        // The previous instance and its drawable were disposed. Verify this new
        // canvas independently before triggering the real input/audio path.
        app.render();
        const sample = document.createElement("canvas");
        sample.width = sample.height = 256;
        const pixel = sample.getContext("2d", {willReadFrequently: true});
        pixel.drawImage(canvas, 0, 0);
        const center = pixel.getImageData(128, 128, 1, 1).data;
        check([...center].every((v, i) => Math.abs(v - [64,191,128,255][i]) <= 2), "recreated canvas not green");
        canvas.dataset.sproutAudioReady = "true"; // driver taps this element via Chrome's input dispatcher
        const seen = await Promise.race([reading, new Promise((_, reject) => {
            timeout = setTimeout(() => reject(Error("live audio timed out: " + context.state + " / " + status.textContent)), 15000);
        })]);
        await app.lastSound();
        const expected = Math.round(context.sampleRate * 960 / 16000);
        const span = seen.last - seen.first + 1;
        check(trusted && app.presses === 1 && context.state === "running", "context did not start on one trusted browser press");
        check(context.currentTime > 0 && seen.first >= 0 && seen.nonzero > expected * 0.8 &&
            Math.abs(span - expected) <= context.sampleRate * 0.004 && seen.peak > 0.1 && seen.peak < 0.26,
            "bad realtime destination signal: " + JSON.stringify(seen));
        return "live Web Audio: " + seen.nonzero + " nonzero frames; span " + span + "/" + expected +
            " at " + context.sampleRate + " Hz, peak " + seen.peak.toFixed(5) + "; recreated canvas, trusted press resumed the realtime sink";
    } finally {
        clearTimeout(timeout);
        if (node) { node.port.close(); node.disconnect(); }
        app?.dispose();
        if (context.state !== "closed") await context.close().catch(() => {});
        canvas.remove();
    }
}

export async function verify() {
    const reference = await offlineAndPixels();
    return reference + "; " + await realtime();
}
