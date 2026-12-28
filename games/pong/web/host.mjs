import {instantiate} from "./sprout.mjs";

// The JS host owns the canvas, clock, and explicitly requested sounds. Positions,
// scores, controls, fixed steps and the recording come from Carrot, not a JS port.
export async function play(canvas, status, controls = {}) {
    const {auto = true, makeAudio = () => new AudioContext()} = controls;
    const game = await instantiate();
    const events = new AbortController();
    const on = (el, name, cb) => el.addEventListener(name, cb, {signal: events.signal});
    const held = new Set(), touches = new Map(), fields = Array(8);
    let edges = 0, ctx, audio, cue, voice, lastSound = Promise.resolve();
    let frame = 0, previous = null, lost = false, disposed = false, replay = false;
    let lastStatus = "", lastScore = -1, soundUnavailable = false;
    function active(name) {
        if (held.has(name)) return true;
        for (const action of touches.values()) if (action===name) return true;
        return false;
    }
    const buttons = () => Number(active("Serve")) | (Number(active("New")) << 1);
    function announce(text) {
        if (soundUnavailable) text += " · sound unavailable";
        if (text !== lastStatus) { status.textContent = text; lastStatus = text; }
    }
    function read() {
        for (let i=0; i<fields.length; i++) fields[i] = game.callExport("field", i);
    }
    function draw() {
        if (lost || disposed) return;
        const [,ls,rs,ly,ry,x,y,phase] = fields;
        ctx.fillStyle = "#101820"; ctx.fillRect(0,0,320,180);
        ctx.fillStyle = "#546864";
        for (let y=2; y<180; y+=10) ctx.fillRect(159,y,2,5);
        ctx.fillStyle = "#91dea9";
        ctx.fillRect(12,Math.round(ly/16)-17,4,34);
        ctx.fillRect(304,Math.round(ry/16)-17,4,34);
        ctx.fillStyle = "#ffe6a7";
        ctx.fillRect(Math.round(x/16)-3,Math.round(y/16)-3,6,6);
        const scoreKey = (replay ? 2048 : 0) | (soundUnavailable ? 1024 : 0) | (phase<<8) | (ls<<4) | rs;
        if (scoreKey!==lastScore) {
            lastScore=scoreKey;
            announce((replay ? "Recorded match" : ["Ready to serve","Rally","Left wins","Right wins"][phase])+" · "+ls+" : "+rs);
        }
    }
    // A short, non-pitched game click, synthesized after a key or button press.
    // No audio device is required to play, and a suspended tab never auto-starts it.
    function click() {
        if (soundUnavailable) return;
        try {
            audio ??= makeAudio();
            if (!cue) {
                cue = audio.createBuffer(1,320,16000);
                const pcm = cue.getChannelData(0);
                for (let i=1;i<104;i++) pcm[i] = (i%2 ? 1 : -1) * 0.18 * (1-i/104)**3;
            }
            const readiness = audio.state === "suspended" && typeof audio.startRendering !== "function"
                ? audio.resume() : Promise.resolve();
            lastSound = Promise.resolve(readiness).then(() => {
                if (disposed || lost) return;
                if (voice) { voice.stop(); voice.disconnect(); }
                const source = audio.createBufferSource();
                source.buffer = cue; source.connect(audio.destination);
                source.onended=()=>{ source.disconnect(); if(voice===source) voice=null; };
                voice = source; source.start();
            });
        } catch (error) { lastSound = Promise.reject(error); }
        lastSound = lastSound.catch(() => { soundUnavailable=true; draw(); });
    }
    function release() {
        held.clear(); touches.clear(); edges=0; previous=null;
        if (!replay && !disposed) game.callExport("step", 0, 0, 0, 0);
    }
    function tick(micros) {
        if (disposed || lost || replay) return;
        const left = Number(active("LeftDown")) - Number(active("LeftUp"));
        const right = Number(active("RightDown")) - Number(active("RightUp"));
        if (game.callExport("step",micros,left,right,buttons()|edges) !== 1) throw Error("Invalid game step");
        edges=0; read(); draw();
    }
    function loop(now) {
        frame = 0;
        if (disposed || lost || replay || document.hidden) { previous = null; return; }
        tick(previous===null ? 0 : Math.round(Math.max(0,Math.min(250,now-previous))*1000));
        previous=now; frame=requestAnimationFrame(loop);
    }
    function schedule() {
        if(auto && !frame && !lost && !replay && !disposed && !document.hidden) frame=requestAnimationFrame(loop);
    }
    function pause() { if (frame) cancelAnimationFrame(frame); frame=0; previous=null; }
    function begin() { pause(); release(); replay=false; game.callExport("start"); read(); draw(); schedule(); }
    function recorded() {
        pause(); release();
        if (game.callExport("show_replay")!==1) throw Error("Invalid recording");
        replay=true; read(); draw();
    }
    function choose(action,wasDown) {
        if (!action || wasDown || lost || disposed || replay) return;
        if (action==="Serve") { edges |= 4; click(); } else if (action==="New") edges |= 8;
    }
    const keys = new Map([["KeyW","LeftUp"],["KeyS","LeftDown"],["ArrowUp","RightUp"],
        ["ArrowDown","RightDown"],["Space","Serve"],["KeyR","New"]]);
    function dispose() {
        if (disposed) return;
        disposed = true; pause(); events.abort();
        if (voice) { voice.stop(); voice.disconnect(); }
        if (audio && typeof audio.close==="function") void audio.close().catch(()=>{});
        try { game.callExport("stop"); } finally { game.dispose(); }
    }
    try {
        if(game.run()!==0) throw Error("Carrot startup failed");
        ctx = canvas.getContext("2d", {alpha:false});
        if (!ctx) throw Error("A 2D canvas is unavailable; enable canvas or try another browser");
        canvas.width=320; canvas.height=180;
        on(canvas,"keydown",e=>{
            const key=keys.get(e.code); if (!key) return;
            e.preventDefault(); const old=active(key); held.add(key); choose(key,old);
        });
        on(canvas,"keyup",e=>{ const key=keys.get(e.code); if(key){ e.preventDefault(); held.delete(key); } });
        for (const [button,action] of controls.buttons ?? []) {
            on(button,"pointerdown",e=>{
                if(e.button!==0 || touches.has(e.pointerId) || touches.size>=8) return;
                const old=active(action); touches.set(e.pointerId,action);
                if(e.isTrusted) button.setPointerCapture(e.pointerId);
                choose(action,old);
            });
            for (const name of ["pointerup","pointercancel","lostpointercapture"])
                on(button,name,e=>touches.delete(e.pointerId));
            // Enter, Space, switch access, and assistive-tech activation also
            // work without a preceding pointerdown. A tap remains one fixed step.
            on(button,"click",e=>{
                if(e.detail!==0 || lost || replay) return;
                const old=active(action); held.add(action); choose(action,old);
                tick(10000); held.delete(action);
            });
        }
        on(canvas,"blur",e=>{
            // A touch control can take focus immediately after pointerdown.
            // Keep its captured pointer, but never leave a keyboard key held.
            if ([...(controls.buttons ?? [])].some(([button])=>button===e.relatedTarget)) held.clear();
            else release();
        });
        on(window,"blur",release);
        on(document,"visibilitychange",()=>{ if(document.hidden){ release(); pause(); } else schedule(); });
        on(canvas,"contextlost",()=>{
            release(); pause(); lost=true; announce("Display lost · waiting for the canvas to return");
        });
        on(canvas,"contextrestored",()=>{
            ctx=canvas.getContext("2d",{alpha:false});
            if(!ctx){ announce("Display unavailable · reload to retry"); return; }
            lost=false; previous=null; lastScore=-1; draw(); schedule();
        });
        begin();
        return {dispose,tick,recorded,begin,view:()=>fields.slice(),lastSound:()=>lastSound};
    } catch (error) { dispose(); throw error; }
}
