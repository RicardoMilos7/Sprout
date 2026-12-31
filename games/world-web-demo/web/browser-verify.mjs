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
  frame.src="./index.html";document.body.append(frame);
  try{
    await until(()=>frame.contentWindow?.sproutGarden,()=>frame.contentDocument?.querySelector("#status")?.textContent);
    const doc=frame.contentDocument, w=frame.contentWindow, mounted=w.sproutGarden, app=mounted.app, canvas=doc.querySelector("canvas");
    const text=()=>doc.querySelector('[data-sprout-key="score"]')?.textContent;
    require(text()==="Seeds: 0","initial score missing");
    require(rgb(canvas,-3,0)==="128,199,166","Gardener is not drawn");
    require(rgb(canvas,-1.5,0)==="242,193,78","seed is not drawn");
    canvas.focus();
    canvas.dispatchEvent(new w.KeyboardEvent("keydown",{code:"ArrowRight",bubbles:true}));
    await until(()=>text()==="Seeds: 3",()=>`collection failed: ${text()} ${app.fault()}`);
    canvas.dispatchEvent(new w.KeyboardEvent("keyup",{code:"ArrowRight",bubbles:true}));
    await until(()=>app.world.bodies.get("2").pose.x>1, "walker not moved");
    const x=app.world.bodies.get("2").pose.x;
    require(rgb(canvas,-1.5,0)==="38,60,50","collected seed remains rendered");
    require(rgb(canvas,x,0)==="128,199,166","moved gardener not rendered");
    await new Promise(resolve=>setTimeout(resolve,150));
    require(app.world.bodies.get("2").pose.x===x,"released movement did not stop");
    const t=app.timings().sort((a,b)=>a-b);
    return JSON.stringify({browser:navigator.userAgent,firstMs:mounted.firstFrameMs,frames:t.length,p50Ms:t[Math.floor(t.length*.5)],p99Ms:t[Math.floor(t.length*.99)],x,score:text(),host,verified:"authored Stage, keyboard input, canvas pixels, score and release"});
  }finally{frame.contentWindow?.sproutGarden?.app.dispose();frame.remove();}
}
