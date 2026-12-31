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
export async function verify(){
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
    return JSON.stringify({browser:navigator.userAgent,firstMs:mounted.firstFrameMs,frames:t.length,p50Ms:t[Math.floor(t.length*.5)],p99Ms:t[Math.floor(t.length*.99)],x,score:text(),verified:"authored Stage, keyboard input, canvas pixels, score and release"});
  }finally{frame.contentWindow?.sproutGarden?.app.dispose();frame.remove();}
}
