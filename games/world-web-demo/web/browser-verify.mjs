import {World2d} from "./sprout-world2d.mjs";
const require=(value,why)=>{if(!value)throw Error(why);};
async function until(predicate,why,ms=12000){
  const end=performance.now()+ms;
  while(!predicate()){
    if(performance.now()>end)throw Error(typeof why==="function"?why():why);
    await new Promise(resolve=>setTimeout(resolve,17));
  }
}
function rgb(canvas,x,y){
  const scale=canvas.height/8;
  return Array.from(canvas.getContext("2d").getImageData(Math.floor(canvas.width/2+x*scale),Math.floor(canvas.height/2-y*scale),1,1).data).slice(0,3).join(",");
}
function click(doc,key){
  const button=doc.querySelector(`button[data-sprout-key="${key}"]`);
  require(button && !button.disabled,`missing enabled button ${key}`);
  button.click();
}
async function load(frame){
  const previous=frame.contentWindow?.sproutGarden?.app;
  frame.src="./index.html";
  await until(()=>{
    const mounted=frame.contentWindow?.sproutGarden;
    return mounted && mounted.app!==previous && frame.contentDocument.querySelector('[data-sprout-key="save"]');
  },()=>`garden did not mount: ${frame.contentDocument?.querySelector("#status")?.textContent}`);
  return frame.contentWindow.sproutGarden;
}
// Independent browser-pixel oracle for the production renderer. The game test
// below additionally opens the actual originally exported Wasm page.
export function verifyHost(){
  const canvas=document.createElement("canvas");
  canvas.style.cssText="width:320px;height:240px";
  document.body.append(canvas);
  const texture={file:"art/probe.png",width:2,height:2,rgba:[255,0,0,255,0,255,0,255,0,0,255,128,255,255,255,0]};
  const world=new World2d(canvas,[texture]);
  const p={x:0,y:0,z:0,angle:0,sx:1,sy:1,visible:true,color:0xffffff};
  const sprite={id:"2",texture:texture.file,height:2,flip:false,layer:2,pixelated:true,removed:false};
  const delta=(fields={})=>({spawned:[],moved:[],removed:[],cameras:[],sprites:[],...fields});
  try {
    world.apply(delta({spawned:[
      {mesh:"",pose:{...p,id:"1"}},
      {mesh:"",pose:{...p,id:"2",color:0x80ffff}},
      {mesh:"cube",pose:{...p,id:"3",sx:2,sy:2,color:0x334455}}
    ],cameras:[{id:"1",current:true,size:8,removed:false}],sprites:[sprite]}));
    world.paint();
    require(rgb(canvas,-.5,.5)==="128,0,0","sprite tint/top orientation");
    require(rgb(canvas,.5,.5)==="0,255,0","sprite filtering/top-right");
    require(rgb(canvas,.5,-.5)==="51,68,85","transparent sprite alpha/layer");
    const blend=rgb(canvas,-.5,-.5).split(",").map(Number);
    require(Math.abs(blend[0]-25)<=1&&Math.abs(blend[1]-34)<=1&&Math.abs(blend[2]-170)<=1,"sprite alpha composite");
    world.apply(delta({sprites:[{...sprite,flip:true}]}));world.paint();
    require(rgb(canvas,-.5,.5)==="0,255,0"&&rgb(canvas,.5,.5)==="128,0,0","sprite mirror");
    world.apply(delta({removed:["2"]}));world.paint();
    require(rgb(canvas,-.5,.5)==="51,68,85","sprite removal");
    return "actual browser Canvas2D pixels: tint, texture orientation, alpha, layer, mirror, removal";
  }finally{world.dispose();canvas.remove();}
}
export async function verify(){
  const host=verifyHost();
  const frame=document.createElement("iframe");
  frame.style.cssText="width:920px;height:780px;border:0";
  const store=localStorage,key="sprout/slots/v1/org.sprout.game.sprout-world-demo/data/garden";
  store.removeItem(key);
  document.body.append(frame);
  let originalSetItem,proto;
  try{
    let mounted=await load(frame);
    let doc=frame.contentDocument,w=frame.contentWindow,app=mounted.app,canvas=doc.querySelector("canvas");
    const text=()=>doc.querySelector('[data-sprout-key="score"]')?.textContent;
    require(text()==="Seeds: 0","initial score missing");
    require(doc.querySelector('[data-sprout-key="garden-title"]')?.textContent==="Seed Garden","authored screen title/data missing");
    require(doc.querySelector('[data-sprout-key="garden-note"]')?.textContent==="Seed Garden — Collect the three seeds before the light fades.","authored screen text and ordinary data missing");
    require(rgb(canvas,-3,0)==="128,199,166","Gardener is not drawn");
    require(rgb(canvas,-1.5,0)==="242,193,78","seed is not drawn");
    click(doc,"save");
    await until(()=>store.getItem(key)!==null,"initial save did not reach browser Storage");
    const saved=store.getItem(key);
    require(saved.includes("Score")&&saved.includes("Seed"),"initial save lost game state");
    canvas.focus();
    canvas.dispatchEvent(new w.KeyboardEvent("keydown",{code:"ArrowRight",bubbles:true}));
    await until(()=>text()==="Seeds: 3",()=>`collection failed: ${text()} ${app.fault()}`);
    canvas.dispatchEvent(new w.KeyboardEvent("keyup",{code:"ArrowRight",bubbles:true}));
    await until(()=>app.world.bodies.get("2").pose.x>1,"walker not moved");
    const x=app.world.bodies.get("2").pose.x;
    require(rgb(canvas,-1.5,0)==="38,60,50","collected seed remains rendered");
    require(rgb(canvas,x,0)==="128,199,166","moved gardener not rendered");
    await new Promise(resolve=>setTimeout(resolve,150));
    require(app.world.bodies.get("2").pose.x===x,"released movement did not stop");
    proto=w.Storage.prototype;
    originalSetItem=proto.setItem;
    proto.setItem=function(k,v){if(k===key)throw new w.DOMException("Injected quota","QuotaExceededError");return originalSetItem.call(this,k,v);};
    click(doc,"save");
    await until(()=>doc.querySelector("#status").textContent.startsWith("slot garden:"),"refused write was not surfaced");
    require(store.getItem(key)===saved,"failed save replaced previous checkpoint");
    proto.setItem=originalSetItem;originalSetItem=null;
    click(doc,"save");
    await until(()=>store.getItem(key)!==saved,"new save did not replace initial checkpoint");
    const saved3=store.getItem(key);
    require(saved3.includes("Score")&&saved3.includes("Seed"),"save lost collected state");
    const firstMs=mounted.firstFrameMs;
    const fresh=await load(frame);
    doc=frame.contentDocument;
    require(text()==="Seeds: 0","fresh page did not reset live state");
    click(doc,"load");
    await until(()=>text()==="Seeds: 3",()=>`fresh page did not restore saved score: ${text()} ${fresh.app.fault()}`);
    require(doc.querySelector('[data-sprout-key="garden-title"]')?.textContent==="Seed Garden","fresh page lost authored data screen");
    await until(()=>fresh.app.timings().length>=120,"browser did not produce 120 frames",20000);
    const t=fresh.app.timings().sort((a,b)=>a-b);
    return JSON.stringify({browser:navigator.userAgent,firstMs,frames:t.length,p50Ms:t[Math.floor(t.length*.5)],p99Ms:t[Math.min(t.length-1,Math.floor(t.length*.99))],x,score:text(),host,verified:"authored Stage, authored screen/data, keyboard input, canvas pixels, real localStorage, quota refusal and fresh-page load"});
  }finally{
    if(originalSetItem)proto.setItem=originalSetItem;
    frame.contentWindow?.sproutGarden?.app.dispose();
    frame.remove();store.removeItem(key);
  }
}
