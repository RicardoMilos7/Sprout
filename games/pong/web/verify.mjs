import {play} from "./host.mjs";
const check=(v,m)=>{if(!v)throw Error(m)};
const key=(canvas,name,code)=>canvas.dispatchEvent(new KeyboardEvent(name,{code,cancelable:true}));
function pixel(canvas,x,y){return [...canvas.getContext("2d").getImageData(x,y,1,1).data].join(",");}

export async function verify(){
    const at=performance.now(), canvas=document.body.appendChild(document.createElement("canvas"));
    const status=document.createElement("output"), left=document.createElement("button"), right=document.createElement("button");
    const sound=new OfflineAudioContext(1,320,16000); let opens=0;
    const app=await play(canvas,status,{auto:false,makeAudio:()=>{opens++;return sound;},buttons:[[left,"LeftUp"],[right,"RightDown"]]});
    const first=(performance.now()-at).toFixed(1), keys=app.view(), errors=[];
    const pointer=(button,type,id)=>button.dispatchEvent(new PointerEvent(type,{button:0,pointerId:id,cancelable:true}));
    try{
        check(opens===0 && keys[0]===0 && keys[3]===1440 && keys[6]===1440,"wrong startup or attempted autoplay");
        check(pixel(canvas,160,90)==="255,230,167,255", "real canvas has no centered ball");
        pointer(left,"pointerdown",7); canvas.dispatchEvent(new FocusEvent("blur",{relatedTarget:left})); pointer(right,"pointerdown",8);
        app.tick(10000); const active=app.view();
        check(active[3]<keys[3] && active[4]>keys[4] && active[0]===1,"two independent pointers did not move both paddles");
        pointer(left,"pointercancel",7);pointer(right,"pointerup",8);
        app.tick(10000);check(app.view()[3]===active[3] && app.view()[4]===active[4],"paddle remained captured");
        key(canvas,"keydown","Space");key(canvas,"keyup","Space");app.tick(10000);
        const live=app.view();check(live[7]===1 && opens===1,"quick tap never served or audio preceded gesture");
        await app.lastSound();
        const pcm=(await sound.startRendering()).getChannelData(0), peak=pcm.reduce((a,b)=>Math.max(a,Math.abs(b)),0);
        check(pcm.length===320 && peak>0.1 && peak<0.2 && pcm[0]===0 && pcm[319]===0,"rendered click is absent or clipped");
        key(canvas,"keydown","KeyS");app.tick(10000);const beforeLoss=app.view();
        // Browsers need not expose real GPU/canvas destruction to JS. Exercise
        // the actual Canvas2D lifecycle handlers using the standard DOM events.
        canvas.dispatchEvent(new Event("contextlost"));
        app.tick(60000);check(app.view()[0]===beforeLoss[0] && status.textContent.includes("lost"),"lost canvas kept advancing");
        canvas.dispatchEvent(new Event("contextrestored"));
        check(!status.textContent.includes("lost"),"did not restore visible status");
        app.tick(10000);check(app.view()[3]===beforeLoss[3] && app.view()[0]===beforeLoss[0]+1,"lost input carried across restore");
        app.recorded();const golden=[487,3,1,1680,1200,3090,1610,1];
        check(JSON.stringify(app.view())===JSON.stringify(golden), "native/wasm replay disagreement: "+app.view());
        check(pixel(canvas,Math.round(3090/16),Math.round(1610/16))==="255,230,167,255","replay ball missing on real canvas");
        app.begin();check(app.view()[0]===0 && app.view()[7]===0,"new match retained recorded state");
    }finally{app.dispose();canvas.remove();}
    const silentCanvas=document.createElement("canvas"), msg=document.createElement("output");
    const silent=await play(silentCanvas,msg,{auto:false,makeAudio:()=>{throw Error("no audio device")}});
    try{
        key(silentCanvas,"keydown","Space");silent.tick(10000);await silent.lastSound();
        check(msg.textContent.includes("sound unavailable") && silent.view()[7]===1,"no-audio game did not serve normally");
        silent.tick(40000);check(silent.view()[0]===5,"silent game stopped running");
    }finally{silent.dispose();}
    const absent=document.createElement("canvas"); absent.getContext=()=>null;
    try{const impossible = await play(absent,document.createElement("output"),{auto:false});impossible.dispose();errors.push("unexpected success");}
    catch(e){if(!e.message.includes("2D canvas is unavailable"))errors.push(e.message);}
    check(errors.length===0,"unsupported canvas is not actionable: "+errors);
    return `Pong: ${navigator.userAgent}; Canvas2D; first frame ${first} ms; 320 rendered Web Audio PCM samples; actual two-player inputs, simulated canvas loss/recovery, denied sound, exact 487-tick 3:1 replay.`;
}
