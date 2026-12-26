// Axis-aligned hard shadow casters, in top-left pixel coordinates of base.
// Bounds and counts are constrained before enqueueing. One output pixel per
// fragment, no CPU readback or per-light intermediate textures.
struct Lamp { geometry: vec4<f32>, color: vec4<f32> }
@group(0) @binding(0) var base: texture_2d<f32>;
@group(0) @binding(1) var<storage, read> lamps: array<Lamp>;
@group(0) @binding(2) var<storage, read> boxes: array<vec4<f32>>;
@group(0) @binding(3) var<uniform> settings: vec4<f32>;

@vertex fn vs(@builtin(vertex_index) n: u32) -> @builtin(position) vec4<f32> {
    let v = array<vec2<f32>,3>(vec2(-1.0,-1.0), vec2(3.0,-1.0), vec2(-1.0,3.0));
    return vec4(v[n],0.0,1.0);
}
fn slab(origin: f32, delta: f32, lower: f32, upper: f32) -> vec2<f32> {
    if abs(delta)<0.000001 {
        if origin<lower || origin>upper { return vec2(1e20,-1e20); }
        return vec2(-1e20,1e20);
    }
    let a=(lower-origin)/delta;
    let b=(upper-origin)/delta;
    return vec2(min(a,b),max(a,b));
}
fn blocked(start:vec2<f32>, end:vec2<f32>, box:vec4<f32>) -> bool {
    let d=end-start;
    let x=slab(start.x,d.x,box.x,box.x+box.z);
    let y=slab(start.y,d.y,box.y,box.y+box.w);
    return max(max(x.x,y.x),0.00001)<=min(min(x.y,y.y),0.99999);
}
@fragment fn fs(@builtin(position) p:vec4<f32>) -> @location(0) vec4<f32> {
    let color=textureLoad(base,vec2<i32>(p.xy),0);
    var illumination=vec3(settings.z);
    for(var i=0u;i<u32(settings.x);i+=1u) {
        let lamp=lamps[i];
        let dist=distance(p.xy,lamp.geometry.xy);
        if dist>=lamp.geometry.z { continue; }
        var shadow=false;
        for(var j=0u;j<u32(settings.y);j+=1u) {
            if blocked(lamp.geometry.xy,p.xy,boxes[j]) {shadow=true;break;}
        }
        if !shadow {
            let f=1.0-dist/lamp.geometry.z;
            illumination+=lamp.color.rgb*(f*f*lamp.geometry.w);
        }
    }
    return vec4(color.rgb*min(illumination,vec3(1.0)),color.a);
}
