import {readFile} from "node:fs/promises";
import assert from "node:assert/strict";
import {instantiate} from "./sprout.mjs";
import {screenScene} from "./sprout-screen-scene.mjs";
import {World2d} from "./sprout-world2d.mjs";
const source=await readFile(new URL("./sprout.wasm",import.meta.url));
const startup=await readFile(new URL("./sprout-scene.json",import.meta.url),"utf8");
const store=new Map(),storage={getItem:k=>store.get(k)??null,setItem:(k,v)=>store.set(k,v),removeItem:k=>store.delete(k)};
const start=performance.now();
let last;
const app=await screenScene({instantiate,source,startup,game:"org.sprout.game.sprout-world-demo",storage,headlessWorld:true,onFrame:f=>last=f});
try {
  assert(app.step(),app.fault());
  const firstMs=performance.now()-start;
  assert.equal(app.world.bodies.size,7);
  assert.equal(app.world.bodies.get("2").pose.x,-3);
  assert.equal(app.world.cameras.get("1").size,8);
  app.axes(1,0);
  for(let i=0;i<100;i++) assert(app.step(),app.fault());
  app.axes(0,0);
  assert(app.step(),app.fault());
  assert(app.world.bodies.get("2").pose.x>1.8);
  const x=app.world.bodies.get("2").pose.x;
  for(let i=0;i<4;i++)assert(app.step(),app.fault());
  assert.equal(app.world.bodies.get("2").pose.x,x);
  for(const id of ["3","4","5"])assert.equal(app.world.bodies.get(id).pose.visible,false);
  // A genuine runtime pose changes, then remains unchanged after input release.
  assert(last.world);
  const t=app.timings().sort((a,b)=>a-b);
  console.log(JSON.stringify({firstMs,frames:t.length,p50Ms:t[Math.floor(t.length*.5)],p99Ms:t[Math.floor(t.length*.99)],x,verified:"actual Stage movement and all three seed visibility changes"}));
}finally{app.dispose();}
const retained=new World2d();
const pose={id:"9223372036854775809",x:0,y:0,z:0,angle:0,sx:1,sy:1,visible:true,color:0xffffff};
retained.apply({spawned:[{mesh:"cube",pose}],moved:[],removed:[],cameras:[]});
assert(retained.bodies.has(pose.id));
assert.throws(()=>retained.apply({spawned:[],moved:[{...pose,x:4},{...pose,id:"9223372036854775810"}],removed:[],cameras:[]}),/unknown body/);
assert.equal(retained.bodies.get(pose.id).pose.x,0);
