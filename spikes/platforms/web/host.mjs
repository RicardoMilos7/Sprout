import {instantiate} from "./triangle.mjs";

// Only these two capabilities cross the boundary: a named WebGPU canvas and
// a copied, bounded PCM/WAVE clip. No microphone, network or filesystem.
// An optional output bus lets a host meter or mix the cue before the destination.
export async function mount(canvas, status, makeAudio = () => new AudioContext(), outputBus = ctx => ctx.destination) {
    let wave, context, clip, audioReady, activeSource;
    let down = false, disposed = false, presses = 0;
    const session = await instantiate(undefined, {
        webgpu: {canvases: {sprout: canvas}},
        functions: {"sprout.click": bytes => {
            if (!(bytes instanceof Uint8Array) || bytes.length !== 1964) throw Error("Invalid Carrot click");
            wave = bytes.slice();
            return new Uint8Array();
        }},
    });
    const events = new AbortController();
    const listen = (element, name, cb) => element.addEventListener(name, cb, {signal: events.signal});
    function render() {
        if (session.callExport("draw", Number(down)) !== 1) throw Error("WebGPU did not present a frame");
    }
    function sound() {
        // Create/resume in the real gesture handler. One precomputed buffer,
        // at most one active source, no PCM synthesis on the audio thread.
        context ??= makeAudio();
        const resume = context.state === "suspended" && typeof context.resume === "function"
            && typeof context.startRendering !== "function" ? context.resume() : Promise.resolve();
        audioReady ??= context.decodeAudioData(wave.slice().buffer).then(decoded => { clip = decoded; });
        return Promise.all([resume, audioReady]).then(() => {
            if (disposed) return;
            if (activeSource) { activeSource.stop(); activeSource.disconnect(); }
            const source = context.createBufferSource();
            source.buffer = clip;
            source.connect(outputBus(context));
            source.onended = () => { source.disconnect(); if (activeSource === source) activeSource = null; };
            source.start();
            activeSource = source;
        });
    }
    let lastSound = Promise.resolve();
    function press() {
        if (down || disposed) return;
        down = true;
        presses++;
        render();
        status.textContent = "Pressed · orange";
        try { lastSound = sound(); }
        catch (error) { lastSound = Promise.reject(error); }
        lastSound.catch(error => { if (!disposed) status.textContent = "Audio unavailable: " + error.message; });
    }
    function release() {
        if (!down || disposed) return;
        down = false;
        render();
        status.textContent = "Ready · green";
    }
    function dispose() {
        if (disposed) return;
        disposed = true;
        events.abort();
        if (activeSource) { activeSource.stop(); activeSource.disconnect(); }
        if (context && typeof context.close === "function") void context.close().catch(() => {});
        try { session.callExport("stop"); } finally { session.dispose(); }
    }
    try {
        if (session.run() !== 0) throw Error("Carrot startup failed");
        let ticket = session.callExport("start");
        while (ticket > 0) {
            let timer;
            try {
                const state = await Promise.race([session.waitTask(ticket), new Promise((_, reject) => {
                    timer = setTimeout(() => reject(Error("WebGPU startup timed out")), 15000);
                })]);
                if (state !== 1) throw Error("WebGPU adapter/device request failed");
            } finally { clearTimeout(timer); }
            ticket = session.callExport("advance");
        }
        if (ticket !== 0 || !wave) throw Error("Incomplete platform startup");
        render();
        status.textContent = "Ready · green";
        let pointer = null, key = null;
        const sync = () => { if (pointer !== null || key !== null) press(); else release(); };
        listen(canvas, "pointerdown", event => {
            if (pointer !== null || event.button !== 0) return;
            pointer = event.pointerId;
            canvas.focus();
            if (canvas.hasPointerCapture?.(pointer) === false && event.isTrusted) canvas.setPointerCapture(pointer);
            sync();
        });
        const lift = event => { if (pointer === event.pointerId) { pointer = null; sync(); } };
        for (const name of ["pointerup", "pointercancel", "lostpointercapture"]) listen(canvas, name, lift);
        listen(canvas, "keydown", event => {
            if (!["Space", "Enter"].includes(event.code) || event.repeat || key !== null) return;
            event.preventDefault(); key = event.code; sync();
        });
        listen(canvas, "keyup", event => {
            if (event.code === key) { event.preventDefault(); key = null; sync(); }
        });
        const clear = () => { pointer = null; key = null; release(); };
        listen(canvas, "blur", clear);
        listen(document, "visibilitychange", () => { if (document.hidden) clear(); });
        return {dispose, render, lastSound: () => lastSound, get presses() { return presses; }};
    } catch (error) { dispose(); throw error; }
}
