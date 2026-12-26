// One invocation owns one immutable contiguous cell. Deterministic point-then-
// spot enumeration matches the brute-force reference. Overflow retains *all*
// lights via the fragment shader's fallback, never an arbitrary first N.
struct Settings {
    clip:mat4x4f, eye_near:vec4f, facing_far:vec4f,
    dims:vec4f, viewport:vec4f, counts:vec4f,
};
struct Point {pos_range:vec4f,color_intensity:vec4f,flags:vec4f};
struct Spot {pos_range:vec4f,dir_inner:vec4f,color_outer:vec4f,intensity_flags:vec4f};
struct Stats { valid:atomic<u32>, overflow:atomic<u32>, retained:atomic<u32>, peak:atomic<u32> };
@group(0) @binding(0) var<uniform> c:Settings;
@group(0) @binding(1) var<storage,read> points:array<Point>;
@group(0) @binding(2) var<storage,read> spots:array<Spot>;
@group(0) @binding(3) var<storage,read_write> table:array<u32>;
@group(0) @binding(4) var<storage,read_write> stats:Stats;

fn intersects(p:vec4f, planes:array<vec4f,4>, lengths:vec4f, near:f32, far:f32)->bool{
    let d=dot(p.xyz-c.eye_near.xyz,c.facing_far.xyz);
    // Plane distances are unnormalized. Roundoff near cell walls must make
    // bins conservative, particularly when world-space origins are large.
    let ep=0.00002*(1.0+abs(d)+p.w+length(p.xyz)+length(c.eye_near.xyz));
    if d+p.w+ep<near || d-p.w-ep>far {return false;}
    for(var i=0u;i<4;i++){let plane=planes[i];
        let value=dot(plane,vec4f(p.xyz,1.0));
        let eps=0.00002*(1.0+abs(plane.w)+dot(abs(plane.xyz),abs(p.xyz))+p.w*lengths[i]);
        if value+p.w*lengths[i]+eps<0.0{return false;}
    }
    return true;
}
@compute @workgroup_size(64)
fn main(@builtin(global_invocation_id) id:vec3u){
    let dims=vec3u(c.dims.xyz);let cell=id.x;if cell>=dims.x*dims.y*dims.z{return;}
    let z=cell/(dims.x*dims.y);let y=(cell/dims.x)%dims.y;let x=cell%dims.x;
    let window=c.viewport.xy;let tile=c.dims.w;
    // Optionally expand the stable camera edges outwards, including beyond
    // the outer viewport, to cover every raster displacement in the guard.
    let g=c.counts.w;let lo=(vec2f(f32(x),f32(y))*tile-g)/window;
    let hi=(min((vec2f(f32(x),f32(y))+1.0)*tile,window)+g)/window;
    let xmin=2.0*lo.x-1.0;let xmax=2.0*hi.x-1.0;let ymax=1.0-2.0*lo.y;let ymin=1.0-2.0*hi.y;
    let t=transpose(c.clip);
    let planes=array<vec4f,4>(t[0]-xmin*t[3], xmax*t[3]-t[0],t[1]-ymin*t[3],ymax*t[3]-t[1]);
    let lengths=vec4f(length(planes[0].xyz),length(planes[1].xyz),length(planes[2].xyz),length(planes[3].xyz));
    let near=c.eye_near.w*exp2(c.counts.z*f32(z)/f32(dims.z));
    let far=c.eye_near.w*exp2(c.counts.z*f32(z+1u)/f32(dims.z));
    let cap=u32(c.viewport.z);let start=cell*(cap+1u);
    let pc=u32(c.counts.x);let sc=u32(c.counts.y);var used=0u;
    for(var i=0u;i<pc+sc;i++){
       var sphere:vec4f;var idx:u32;
       if i<pc { sphere=points[i].pos_range;idx=i; }
       else {sphere=spots[i-pc].pos_range;idx=(i-pc)|0x80000000u;}
       // A whole range sphere encloses every finite spot cone, no need to
       // discard boundary lights on the basis of an approximate cone test.
       if intersects(sphere,planes,lengths,near,far){
           if used==cap {table[start]=0xffffffffu;atomicAdd(&stats.overflow,1u);return;}
           table[start+1u+used]=idx;used++;
       }
    }
    table[start]=used;atomicAdd(&stats.valid,1u);atomicAdd(&stats.retained,used);atomicMax(&stats.peak,used);
}
