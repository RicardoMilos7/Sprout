/** CPU Canvas2D presentation of bounded, authoritative Sprout world deltas.
 * No physics, simulation, model loading or shader evaluation takes place here.
 * This profile draws planar primitives, Camera2D and bounded immutable sprites. */
const MAX = 16384, ID = /^[1-9][0-9]{0,19}$/;
const PIXEL_BYTES = 1024*1024, MAX_TEXTURES=128, TINT_CACHE=8;
const portableTexture = name => typeof name === "string" && name.startsWith("art/") && !/[\x00-\x1f\\:]/.test(name) && !name.split("/").some(part=>!part || part.startsWith(".")) && /\.(png|qoi)$/.test(name);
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
  constructor(canvas = null, textures = []) {
    this.canvas = canvas;
    this.context = canvas?.getContext("2d", {alpha:false}) ?? null;
    if (canvas && !this.context) fail("Browser Canvas2D unavailable");
    this.bodies = new Map(); this.cameras = new Map(); this.sprites = new Map();
    this.textures = new Map(); this.tinted = new Map();
    if (!Array.isArray(textures) || textures.length > MAX_TEXTURES) fail("Oversized sprite texture set");
    let bytes=0;
    for (const t of textures) {
      if (!portableTexture(t?.file) || this.textures.has(t.file) ||
          !Number.isSafeInteger(t.width) || !Number.isSafeInteger(t.height) ||
          t.width<1 || t.height<1 || t.width>512 || t.height>512 ||
          !Array.isArray(t.rgba) || t.rgba.length!==4*t.width*t.height ||
          t.rgba.length>PIXEL_BYTES-bytes ||
          t.rgba.some(n=>!Number.isInteger(n)||n<0||n>255)) fail("Invalid or oversized sprite texture");
      bytes+=t.rgba.length;
      this.textures.set(t.file,{width:t.width,height:t.height,pixels:Uint8ClampedArray.from(t.rgba)});
    }
    this.order = []; this.dirty = true;
  }
  apply(frame) {
    if (!frame) fail("Missing 2D world delta");
    const spawned=bounded(frame.spawned), moved=bounded(frame.moved), removed=bounded(frame.removed),
      cameras=bounded(frame.cameras), sprites=bounded(frame.sprites??[]);
    if (!(spawned.length || moved.length || removed.length || cameras.length || sprites.length)) return false;
    // Validate with touched-object overlays, not a complete Map copy for one
    // moving body. No partial mutation occurs if any delta is invalid.
    const updates=new Map(), eyes=new Map(), pictures=new Map(), gone=new Set();
    const bodyFor=key=>updates.get(key)??this.bodies.get(key);
    let changedOrder = spawned.length > 0 || removed.length > 0 || sprites.length > 0;
    for (const body of spawned) {
      if (!meshes.has(body?.mesh)) fail("Unsupported world mesh");
      const p=pose(body.pose);
      updates.set(p.id,{mesh:body.mesh,pose:p});
    }
    for (const value of moved) {
      const p=pose(value), previous=bodyFor(p.id);
      if (!previous) fail("Moved an unknown body");
      changedOrder ||= previous.pose.z !== p.z;
      updates.set(p.id,{mesh:previous.mesh,pose:p});
    }
    for (const camera of cameras) {
      const key=id(camera?.id);
      if (typeof camera.removed !== "boolean" || typeof camera.current !== "boolean" || !finite(camera.size,10000) || camera.size < .01) fail("Invalid flat camera");
      if (camera.removed) eyes.set(key,null);
      else {
        if (!bodyFor(key)) fail("Camera without body pose");
        eyes.set(key,{current:camera.current,size:camera.size});
      }
    }
    for (const sprite of sprites) {
      const key=id(sprite?.id);
      if (typeof sprite.removed!=="boolean") fail("Invalid sprite delta");
      if (sprite.removed) pictures.set(key,null);
      else {
        if (!bodyFor(key) || !this.textures.has(sprite.texture) || !finite(sprite.height,10000) || sprite.height<.01 ||
            typeof sprite.flip!=="boolean" || typeof sprite.pixelated!=="boolean" ||
            !Number.isInteger(sprite.layer) || sprite.layer< -2147483648 || sprite.layer>2147483647) fail("Unknown or invalid 2D sprite");
        pictures.set(key,{texture:sprite.texture,height:sprite.height,flip:sprite.flip,pixelated:sprite.pixelated,layer:sprite.layer});
      }
    }
    for (const key of removed) gone.add(id(key));
    let count=this.bodies.size;
    for (const key of updates.keys()) if (!this.bodies.has(key)) count++;
    for (const key of gone) if (bodyFor(key)) count--;
    if (count > MAX) fail("World entity limit exceeded");
    for (const [key,body] of updates) this.bodies.set(key,body);
    for (const [key,eye] of eyes) if (eye) this.cameras.set(key,eye); else this.cameras.delete(key);
    for (const [key,picture] of pictures) if (picture) this.sprites.set(key,picture); else this.sprites.delete(key);
    for (const key of gone) { this.bodies.delete(key); this.cameras.delete(key); this.sprites.delete(key); }
    if (changedOrder) this.order=[...this.bodies.keys()].sort((a,b) =>
      (this.sprites.get(a)?.layer??0)-(this.sprites.get(b)?.layer??0) ||
      this.bodies.get(a).pose.z-this.bodies.get(b).pose.z || compareId(a,b));
    this.dirty=true;
    return true;
  }
  texture(file,color) {
    const key=file+"#"+color, cached=this.tinted.get(key);
    if(cached){this.tinted.delete(key);this.tinted.set(key,cached);return cached;}
    const source=this.textures.get(file);
    const c=this.canvas.ownerDocument.createElement("canvas");
    c.width=source.width;c.height=source.height;
    const ctx=c.getContext("2d"), image=ctx.createImageData(c.width,c.height);
    image.data.set(source.pixels);
    if(color!==0xffffff){
      const r=color>>>16,g=(color>>>8)&255,b=color&255;
      for(let i=0;i<image.data.length;i+=4){
        image.data[i]=Math.round(image.data[i]*r/255);
        image.data[i+1]=Math.round(image.data[i+1]*g/255);
        image.data[i+2]=Math.round(image.data[i+2]*b/255);
      }
    }
    ctx.putImageData(image,0,0);
    if(this.tinted.size>=TINT_CACHE)this.tinted.delete(this.tinted.keys().next().value);
    this.tinted.set(key,c);
    return c;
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
      const sprite=this.sprites.get(key);
      if (!p.visible || (!body.mesh&&!sprite) || !p.sx || !p.sy) continue;
      ctx.save(); ctx.translate(p.x,p.y); ctx.rotate(p.angle*(Math.PI/180));
      if(sprite){
        // Native 2D cards remain upright in image coordinates, mirror X on
        // negative scale, and keep the author-selected filtering and layer.
        const image=this.texture(sprite.texture,p.color);
        const h=sprite.height*Math.abs(p.sy),w=sprite.height*image.width/image.height*Math.abs(p.sx);
        ctx.scale(sprite.flip !== (p.sx<0)?-1:1,-1);
        ctx.imageSmoothingEnabled=!sprite.pixelated;
        ctx.drawImage(image,-w/2,-h/2,w,h);
        ctx.restore();
        continue;
      }
      ctx.scale(p.sx,p.sy);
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
    this.bodies.clear(); this.cameras.clear(); this.sprites.clear(); this.textures.clear(); this.tinted.clear(); this.order=[];
  }
}
