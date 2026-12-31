// Reproduce the retained host-map microbenchmark (no Canvas or Wasm involved).
// Usage: git show <initial-world-commit>:packages/game/browser/world2d.mjs > /tmp/old-world.mjs
// node --expose-gc games/world-web-demo/web/bench-deltas.mjs /tmp/old-world.mjs
import {pathToFileURL} from "node:url";
import {resolve} from "node:path";
import {World2d as After} from "../../../packages/game/browser/world2d.mjs";
const {World2d:Before}=await import(pathToFileURL(resolve(process.argv[2])));
const shape={x:0,y:0,z:0,angle:0,sx:1,sy:1,visible:true,color:0xffffff};
const delta=(fields={})=>({spawned:[],moved:[],removed:[],cameras:[],sprites:[],...fields});
function measure(World){
 const world=new World();
 world.apply(delta({spawned:Array.from({length:10000},(_,i)=>({mesh:"cube",pose:{...shape,id:String(i+1)}}))}));
 const moves=Array.from({length:1000},(_,i)=>delta({moved:[{...shape,id:"1",x:i%100}]}));
 for(const m of moves.slice(0,200))world.apply(m);
 global.gc?.();
 const start=performance.now();
 for(const m of moves)world.apply(m);
 if(world.bodies.size!==10000||world.bodies.get("1").pose.x!==99)throw Error("wrong delta");
 return performance.now()-start;
}
const old=[],fresh=[];
for(let i=0;i<4;i++){old.push(measure(Before));fresh.push(measure(After));fresh.push(measure(After));old.push(measure(Before));}
const median=x=>{x.sort((a,b)=>a-b);return (x[3]+x[4])/2};
console.log(JSON.stringify({n:10000,moves:1000,old,fresh,oldMs:median(old),newMs:median(fresh)}))
