import {mount} from "./host.mjs";
const check = (v, message) => { if (!v) throw Error(message); };

export async function verify() {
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
        const pcm = (await audio.startRendering()).getChannelData(0);
        const peak = pcm.reduce((v,x) => Math.max(v, Math.abs(x)), 0);
        check(pcm.length === 960 && peak > 0.1 && peak < 0.26 && pcm[0] === 0 && Math.abs(pcm[959]) < 0.001,
            "Carrot click missing, over range, or not faded; peak=" + peak);
        canvas.dispatchEvent(new PointerEvent("pointercancel", {pointerId:7}));
        colors([64,191,128,255]);
        check(status.textContent.startsWith("Ready"), "cancel did not release input");
        return "WebGPU: actual triangle canvas pixels before/after/cancel; Web Audio: 960 real rendered PCM samples";
    } finally { app.dispose(); canvas.remove(); }
}
