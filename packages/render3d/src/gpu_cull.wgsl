// Stable, bounded stream compaction (max 65,536 per scene). All entries have
// the same mesh/material within a dispatch. Sort only on initial upload, not
// on camera motion. All draw ranges start at zero (no optional feature).
struct Instance { curr:mat4x4f, prev:mat4x4f, ids:vec4f };
struct Candidate { instance:Instance, center:vec4f, half_size:vec4f };
struct Planes { eq:array<vec4f,6> };
@group(0) @binding(0) var<uniform> camera:Planes;
@group(0) @binding(1) var<storage,read> source:array<Candidate>;
@group(0) @binding(2) var<storage,read_write> ranks:array<u32>;
@group(0) @binding(3) var<storage,read_write> offsets:array<u32>;
@group(0) @binding(4) var<storage,read_write> output:array<Instance>;
@group(0) @binding(5) var<storage,read_write> args:array<u32>;
var<workgroup> prefix:array<u32,64>;
// Scale the roundoff guard by the sum of *absolute* dot products (before
// cancellation). Borderline cases, giant coordinates and edge contacts survive.
fn visible(i:u32)->bool {
    let c=source[i].center;
    if c.w==0.0{return true;}
    let h=source[i].half_size.xyz;
    let m=source[i].instance.curr;
    for(var k=0u;k<6u;k++){
        let p=camera.eq[k]; let normal=p.xyz; let an=abs(normal);
        let n=vec3f(dot(normal,m[0].xyz),dot(normal,m[1].xyz),dot(normal,m[2].xyz));
        let d=dot(n,c.xyz)+dot(normal,m[3].xyz)+p.w;
        let r=dot(abs(n),h);
        let magnitude=vec3f(dot(an,abs(m[0].xyz)),dot(an,abs(m[1].xyz)),dot(an,abs(m[2].xyz)));
        let eps=0.000012*(1.0+abs(p.w)+dot(an,abs(m[3].xyz))+dot(magnitude,abs(c.xyz)+h));
        if d+r < -eps {return false;}
    }
    return true;
}
fn inclusive_sum(lane:u32,value:u32)->u32 {
    prefix[lane]=value; workgroupBarrier();
    for(var shift=1u;shift<64u;shift*=2u){
        var add=0u; if lane>=shift{add=prefix[lane-shift];}
        workgroupBarrier(); prefix[lane]+=add; workgroupBarrier();
    }
    return prefix[lane];
}
@compute @workgroup_size(64)
fn classify(@builtin(global_invocation_id) id:vec3u,@builtin(local_invocation_index) lane:u32,@builtin(workgroup_id) g:vec3u){
    let in_range=id.x<arrayLength(&source);
    var flag=0u;if in_range{flag=select(0u,1u,visible(id.x));}
    let rank=inclusive_sum(lane,flag);
    if in_range{ranks[id.x]=select(0u,rank,flag!=0u);}
    if lane==63u{offsets[g.x]=rank;}
}
// At most 1,024 group totals. Each lane first scans its contiguous stripe,
// then adds the prefix totals of the preceding stripes.
@compute @workgroup_size(64)
fn scan(@builtin(local_invocation_index) lane:u32){
    let n=arrayLength(&offsets); let width=(n+63u)/64u;
    let start=lane*width; let end=min(start+width,n);
    var sum=0u;
    for(var j=start;j<end;j++){let v=offsets[j];offsets[j]=sum;sum+=v;}
    let total=inclusive_sum(lane,sum);
    for(var j=start;j<end;j++){offsets[j]+=total-sum;}
    if lane==63u{args[1]=total;}
}
@compute @workgroup_size(64)
fn scatter(@builtin(global_invocation_id) id:vec3u,@builtin(workgroup_id) g:vec3u){
    let i=id.x;if i>=arrayLength(&source){return;}
    let rank=ranks[i];if rank!=0u{output[offsets[g.x]+rank-1u]=source[i].instance;}
}
