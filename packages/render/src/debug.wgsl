struct Segment { endpoints: vec4f, style: vec4f, tint: vec4f }
@group(0) @binding(0) var<storage, read> lines: array<Segment>;
@group(0) @binding(1) var<uniform> viewport: vec4f;
struct Out { @builtin(position) pos: vec4f, @location(0) color: vec4f }
@vertex fn vs(@builtin(vertex_index) n:u32,@builtin(instance_index) i:u32)->Out {
    let v=array<vec2f,6>(vec2f(0,-1),vec2f(1,-1),vec2f(0,1),vec2f(0,1),vec2f(1,-1),vec2f(1,1))[n];
    let l=lines[i]; let a=l.endpoints.xy; let b=l.endpoints.zw;
    let delta=b-a;
    let normal=normalize(vec2f(-delta.y,delta.x));
    let px=mix(a,b,v.x)+normal*(v.y*l.style.x*0.5);
    var out:Out;out.pos=vec4f(px.x*viewport.x*2.0-1.0,1.0-px.y*viewport.y*2.0,0.0,1.0);
    out.color=vec4f(l.tint.rgb*l.tint.a,l.tint.a);return out;
}
@fragment fn fs(i:Out)->@location(0)vec4f{return i.color;}
