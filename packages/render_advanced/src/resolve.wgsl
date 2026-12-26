// Fixed-size 1:1 temporal raster pass. Input/output color is display sRGB on
// UNORM; clip and blend in linear RGB. History ping-pongs on GPU.
struct Params { value:vec4f, jitter:vec4f } // current weight, sigma, depth threshold, reset
@group(0) @binding(0) var current:texture_2d<f32>;
@group(0) @binding(1) var history:texture_2d<f32>;
@group(0) @binding(2) var motion:texture_2d<f32>;
@group(0) @binding(3) var z:texture_depth_2d;
@group(0) @binding(4) var history_z:texture_2d<f32>;
@group(0) @binding(5) var<uniform> cfg:Params;
@vertex fn vs(@builtin(vertex_index)i:u32)->@builtin(position)vec4f{
    let p=array<vec2f,3>(vec2f(-1,-1),vec2f(3,-1),vec2f(-1,3));
    return vec4f(p[i],0,1);
}
fn linearize(v:vec3f)->vec3f{return select(pow((v+0.055)/1.055,vec3f(2.4)),v/12.92,v<=vec3f(0.04045));}
fn encode(v:vec3f)->vec3f{let c=clamp(v,vec3f(0.0),vec3f(1.0));return select(1.055*pow(c,vec3f(1.0/2.4))-0.055,c*12.92,c<=vec3f(0.0031308));}
fn ycc(v:vec3f)->vec3f{return vec3f(dot(v,vec3f(0.25,0.5,0.25)),(v.r-v.b)*0.5,dot(v,vec3f(-0.25,0.5,-0.25)));}
fn rgb(v:vec3f)->vec3f{return vec3f(v.x+v.y-v.z,v.x+v.z,v.x-v.y-v.z);}
@fragment fn fs(@builtin(position) p:vec4f)->@location(0)vec4f{
    let pos=vec2i(p.xy);let dims=vec2i(textureDimensions(current));let now=textureLoad(current,pos,0);
    // translucent UI/edges must not accumulate opaque history
    if cfg.value.w>0.5 || now.a<0.999 {return now;}
    let m=vec4u(round(255.0*textureLoad(motion,pos,0)));
    let codes=vec2u(m.x+256u*m.y,m.z+256u*m.w);
    if any(codes==vec2u(0u)){return now;}
    let delta=(vec2f(codes)-32768.0)/32767.0;
    let prev=vec2i(floor(p.xy-delta*vec2f(dims)+cfg.jitter.xy));
    if any(prev<vec2i(0)) || any(prev>=dims){return now;}
    let hb=vec3u(round(255.0*textureLoad(history_z,prev,0).rgb));
    let old_depth=f32(hb.x+(hb.y<<8u)+(hb.z<<16u))/16777215.0;
    if abs(textureLoad(z,pos,0)-old_depth)>cfg.value.z{return now;}
    let old=textureLoad(history,prev,0);
    if old.a<0.999{return now;}
    var first=vec3f(0);var second=vec3f(0);
    for(var dy=-1;dy<=1;dy++){for(var dx=-1;dx<=1;dx++){
        let at=clamp(pos+vec2i(dx,dy),vec2i(0),dims-vec2i(1));
        let v=ycc(linearize(textureLoad(current,at,0).rgb));
        first+=v;second+=v*v;
    }}
    let mean=first/9.0;
    let ext=sqrt(max(second/9.0-mean*mean,vec3f(0.0)))*cfg.value.y+vec3f(1e-6);
    let offset=ycc(linearize(old.rgb))-mean;
    let size=abs(offset/ext);let ray=max(max(size.x,size.y),size.z);
    let clipped=mean+offset/max(1.0,ray);
    return vec4f(encode(rgb(mix(clipped,ycc(linearize(now.rgb)),cfg.value.x))),now.a);
}
// One reused depth-history image. Encode after resolving so this pass never
// samples a texture it writes. Raw bytes represent normalized GPU depth.
@fragment fn store_depth(@builtin(position)p:vec4f)->@location(0)vec4f{
    let v=u32(round(clamp(textureLoad(z,vec2i(p.xy),0),0.0,1.0)*16777215.0));
    return vec4f(f32(v&255u),f32((v>>8u)&255u),f32((v>>16u)&255u),255.0)/255.0;
}
