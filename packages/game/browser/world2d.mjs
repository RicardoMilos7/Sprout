/** CPU Canvas2D presentation of bounded, authoritative Sprout world deltas.
 * No physics, simulation, model loading or shader evaluation takes place here.
 * This profile draws only the documented planar primitives and Camera2D. */
const MAX = 16384, ID = /^[1-9][0-9]{0,19}$/;
const meshes = new Set(["", "cube", "sphere", "cone"]);
const fail = why => { throw Error(why); };
const id = value => {
  if (typeof value !== "string" || !ID.test(value) || BigInt(value) > 18446744073709551615n) fail("Invalid durable world ID");
  return value;
};
const compareId = (a,b) => a.length - b.length || (a < b ? -1 : a > b ? 1 : 0);
const finite = (value,bound) => Number.isFinite(value) && Math.abs(value) <= bound;
function pose(p) {
  if (!p || ![p.x,p.y,p.z].every(n => finite(n,1000000)) || !Number.isFinite(p.angle) ||
      ![p.sx,p.sy].every(n => finite(n,10000)) || !Number.isSafeInteger(p.color) || p.color < 0 || p.color > 0xffffff ||
      typeof p.visible !== "boolean") fail("Invalid planar pose");
  id(p.id);
  return {...p};
}
function bounded(value) {
  if (!Array.isArray(value) || value.length > MAX) fail("Oversized world delta");
  return value;
}
/** Local retained picture of the Stage, not a local gameplay world. A malformed
 * update never publishes a partially applied body/camera update. */
export class World2d {
  constructor(canvas = null) {
    this.canvas = canvas;
    this.context = canvas?.getContext("2d", {alpha:false}) ?? null;
    if (canvas && !this.context) fail("Browser Canvas2D unavailable");
    this.bodies = new Map(); this.cameras = new Map();
    this.order = []; this.dirty = true;
  }
  apply(frame) {
    if (!frame) fail("Missing 2D world delta");
    const spawned=bounded(frame.spawned), moved=bounded(frame.moved), removed=bounded(frame.removed), cameras=bounded(frame.cameras);
    if (!(spawned.length || moved.length || removed.length || cameras.length)) return false;
    const bodies=new Map(this.bodies), eyes=new Map(this.cameras);
    let changedOrder = spawned.length > 0 || removed.length > 0;
    for (const body of spawned) {
      if (!meshes.has(body?.mesh)) fail("Unsupported world mesh");
      const p=pose(body.pose);
      bodies.set(p.id,{mesh:body.mesh,pose:p});
    }
    for (const value of moved) {
      const p=pose(value), previous=bodies.get(p.id);
      if (!previous) fail("Moved an unknown body");
      changedOrder ||= previous.pose.z !== p.z;
      bodies.set(p.id,{mesh:previous.mesh,pose:p});
    }
    for (const camera of cameras) {
      const key=id(camera?.id);
      if (typeof camera.removed !== "boolean" || typeof camera.current !== "boolean" || !finite(camera.size,10000) || camera.size < .01) fail("Invalid flat camera");
      if (camera.removed) eyes.delete(key);
      else {
        if (!bodies.has(key)) fail("Camera without body pose");
        eyes.set(key,{current:camera.current,size:camera.size});
      }
    }
    for (const key of removed) { bodies.delete(id(key)); eyes.delete(key); }
    if (bodies.size > MAX || eyes.size > MAX) fail("World entity limit exceeded");
    this.bodies=bodies; this.cameras=eyes;
    if (changedOrder) this.order=[...bodies.keys()].sort((a,b) => bodies.get(a).pose.z-bodies.get(b).pose.z || compareId(a,b));
    this.dirty=true;
    return true;
  }
  paint() {
    if (!this.canvas) return;
    const rect=this.canvas.getBoundingClientRect();
    if (!(rect.width>0 && rect.height>0)) return;
    const ratio=Math.min(2,Math.max(1,globalThis.devicePixelRatio || 1));
    const width=Math.min(4096,Math.max(1,Math.round(rect.width*ratio))), height=Math.min(4096,Math.max(1,Math.round(rect.height*ratio)));
    if (this.canvas.width !== width || this.canvas.height !== height) {
      this.canvas.width=width; this.canvas.height=height; this.dirty=true;
    }
    if (!this.dirty) return;
    const camera=[...this.cameras.keys()].sort(compareId).find(key=>this.cameras.get(key).current);
    if (!camera) fail("world-2d-v1 requires an active Camera2D");
    const eye=this.bodies.get(camera).pose, scale=height/this.cameras.get(camera).size;
    const ctx=this.context;
    ctx.setTransform(1,0,0,1,0,0); ctx.fillStyle="#14231d"; ctx.fillRect(0,0,width,height);
    ctx.translate(width/2,height/2); ctx.scale(scale,-scale); ctx.translate(-eye.x,-eye.y);
    for (const key of this.order) {
      const body=this.bodies.get(key), p=body.pose;
      if (!p.visible || !body.mesh || !p.sx || !p.sy) continue;
      ctx.save(); ctx.translate(p.x,p.y); ctx.rotate(p.angle*(Math.PI/180)); ctx.scale(p.sx,p.sy);
      ctx.fillStyle="#"+p.color.toString(16).padStart(6,"0");
      if (body.mesh === "cube") ctx.fillRect(-.5,-.5,1,1);
      else {
        ctx.beginPath();
        if (body.mesh === "sphere") ctx.arc(0,0,.5,0,2*Math.PI);
        else { ctx.moveTo(-.5,-.5); ctx.lineTo(.5,-.5); ctx.lineTo(0,.5); ctx.closePath(); }
        ctx.fill();
      }
      ctx.restore();
    }
    ctx.setTransform(1,0,0,1,0,0); this.dirty=false;
  }
  dispose() {
    if (this.context) {
      this.context.setTransform(1,0,0,1,0,0);
      this.context.clearRect(0,0,this.canvas.width,this.canvas.height);
    }
    this.bodies.clear(); this.cameras.clear(); this.order=[];
  }
}
