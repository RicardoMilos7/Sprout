import {instantiate} from "./contact.mjs";

// A new, short clip per UI request; real-time mixing in Sprout stays separate
// from this browser control-thread decode.
export async function renderContact(context) {
    let wave;
    const session = await instantiate(undefined, {functions: {
        "sprout.audio.contact"(bytes) {
            if (!(bytes instanceof Uint8Array) || bytes.length !== 4140)
                throw Error("Expected a complete 1024-frame 48 kHz stereo WAV");
            wave = bytes.slice();
            return new Uint8Array();
        },
    }});
    try {
        if (session.run() !== 0 || session.callExport("prepare_contact") !== 1 || !wave)
            throw Error("Sprout could not prepare the click");
    } finally { session.dispose(); }
    return context.decodeAudioData(wave.buffer);
}

export async function checkContact() {
    // Pin the oracle rate; user playback may resample to its device rate.
    const ctx = new OfflineAudioContext(2, 1024, 48000);
    const decoded = await renderContact(ctx);
    const source = ctx.createBufferSource();
    source.buffer = decoded;
    source.connect(ctx.destination);
    source.start();
    const out = await ctx.startRendering();
    const l = out.getChannelData(0), r = out.getChannelData(1);
    const near = (a,b) => Math.abs(a-b) <= 1/32768;
    if (out.numberOfChannels !== 2 || out.sampleRate !== 48000 || out.length !== 1024 ||
        !near(l[0],.25) || !near(r[0],.5) || !near(l[96],-.125) || !near(r[96],-.25) ||
        l.slice(192).some(x => x !== 0) || r.slice(192).some(x => x !== 0)) throw Error("PCM oracle mismatch");
    return "Web Audio: 1024 stereo frames matched the Carrot impulse and rebound";
}
