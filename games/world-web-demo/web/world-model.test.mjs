import test from "node:test";
import assert from "node:assert/strict";
import {World2d} from "../../../packages/game/browser/world2d.mjs";
const id="9223372036854775809";
const p={id,x:0,y:0,z:0,angle:0,sx:1,sy:1,visible:true,color:0xffffff};
const delta=(fields={})=>({spawned:[],moved:[],removed:[],cameras:[],sprites:[],...fields});
const image={file:"art/garden.png",width:1,height:1,rgba:[255,0,0,128]};
const picture={id,texture:image.file,height:2,flip:false,layer:12,pixelated:true,removed:false};
test("high IDs, initial sprite pixels, updates and removal are retained exactly",()=>{
  const world=new World2d(null,[image]);
  world.apply(delta({spawned:[{mesh:"",pose:p}],sprites:[picture]}));
  assert.equal(world.sprites.get(id).height,2);
  assert.deepEqual([...world.textures.get(image.file).pixels],image.rgba);
  world.apply(delta({moved:[{...p,x:3}],sprites:[{...picture,flip:true}]}));
  assert.equal(world.bodies.get(id).pose.x,3);
  assert.equal(world.sprites.get(id).flip,true);
  world.apply(delta({removed:[id]}));
  assert.equal(world.bodies.size+world.sprites.size,0);
});
test("invalid dynamic texture and missing body do not mutate a valid world",()=>{
  const world=new World2d(null,[image]);
  world.apply(delta({spawned:[{mesh:"",pose:p}],sprites:[picture]}));
  assert.throws(()=>world.apply(delta({moved:[{...p,x:10}],sprites:[{...picture,texture:"art/missing.png"}]})),/sprite/);
  assert.equal(world.bodies.get(id).pose.x,0);
  assert.equal(world.sprites.get(id).texture,image.file);
  assert.throws(()=>world.apply(delta({moved:[{...p,id:"2"}]})),/unknown body/);
  assert.throws(()=>world.apply(delta({spawned:[{mesh:"cube",pose:{...p,id:"18446744073709551616"}}]})),/world ID/);
});
test("invalid texture paths, dimensions, duplicates and pixel bytes are rejected",()=>{
  for(const entry of [{...image,file:"art/../secret.png"},{...image,width:513},{...image,rgba:[999,0,0,128]},
    {...image,rgba:[2,3,4]}]) assert.throws(()=>new World2d(null,[entry]),/sprite texture/);
  assert.throws(()=>new World2d(null,[image,image]),/sprite texture/);
  assert.throws(()=>new World2d(null,Array(129).fill(image)),/texture set/);
});
test("a small delta never replaces the complete retained Map",()=>{
  const world=new World2d();
  world.apply(delta({spawned:Array.from({length:10000},(_,i)=>({mesh:"cube",pose:{...p,id:String(i+1)}}))}));
  const map=world.bodies,body=map.get("9999"),order=world.order;
  for(let i=0;i<100;i++) world.apply(delta({moved:[{...p,id:"1",x:i}]}));
  assert.equal(world.bodies,map);
  assert.equal(world.bodies.get("9999"),body);
  assert.equal(world.order,order);
  assert.equal(map.get("1").pose.x,99);
});
