// Original Sprout GPU deformation. Immutable input / target arrays are uploaded
// once. Output is exactly the 48-byte Stage A vertex stream, directly drawable.
struct Source { pos_u:vec4f, norm_v:vec4f, color:vec4f, joints:vec4u, influence:vec4f };
struct Delta { pos:vec4f, norm:vec4f };
struct Vertex { pos_u:vec4f, norm_v:vec4f, color:vec4f };
@group(0) @binding(0) var<storage,read> rest:array<Source>;
@group(0) @binding(1) var<storage,read> shapes:array<Delta>;
@group(0) @binding(2) var<storage,read> frame:array<f32>;
@group(0) @binding(3) var<storage,read_write> output_vertices:array<Vertex>;
@group(0) @binding(4) var<storage,read_write> previous_positions:array<vec4f>;

fn matrix(base:u32,j:u32)->mat4x4f {
    let a=base+16u*j;
    return mat4x4f(vec4f(frame[a],frame[a+1u],frame[a+2u],frame[a+3u]),
                   vec4f(frame[a+4u],frame[a+5u],frame[a+6u],frame[a+7u]),
                   vec4f(frame[a+8u],frame[a+9u],frame[a+10u],frame[a+11u]),
                   vec4f(frame[a+12u],frame[a+13u],frame[a+14u],frame[a+15u]));
}

fn safe_unit(v:vec3f, fallback:vec3f)->vec3f{
    let m=max(abs(v.x),max(abs(v.y),abs(v.z)));
    if m == 0.0 {return fallback;}
    let s=v/m;return s*inverseSqrt(dot(s,s));
}

@compute @workgroup_size(64)
fn main(@builtin(global_invocation_id) id:vec3u){
    let vertex=id.x;let count=u32(frame[0]);if vertex>=count{return;}
    let source=rest[vertex];let joints=u32(frame[1]);let targets=u32(frame[2]);
    var p=source.pos_u.xyz;var n=source.norm_v.xyz;
    for(var t=0u;t<targets;t++){
        let delta=shapes[t*count+vertex];let w=frame[4u+joints*16u+t];
        p+=delta.pos.xyz*w;n+=delta.norm.xyz*w;
    }
    var blend=mat4x4f();
    for(var k=0u;k<4u;k++){
        let w=source.influence[k];
        if w>0.0 {blend+=matrix(4u,source.joints[k])*w;}
    }
    let position=(blend*vec4f(p,1.0)).xyz;
    let a=blend[0].xyz;let b=blend[1].xyz;let c=blend[2].xyz;
    let nc=cross(a,b);let cofactor=mat3x3f(cross(b,c),cross(c,a),nc);
    let bind_normal=safe_unit(n,source.norm_v.xyz);
    // Inverse transpose up to magnitude. Reflection needs the determinant sign;
    // a collapsed normal keeps the authored direction rather than producing NaN.
    let sign=select(1.0,-1.0,dot(nc,c)<0.0);
    let norm=safe_unit((cofactor*bind_normal)*sign,bind_normal);
    // Evaluate the previous sample with exactly the same skin/morph equations.
    // The W component is a history-valid flag, not a homogeneous coordinate.
    var old=position;
    if frame[3]>0.5 {
        let base=4u+joints*16u+targets;
        var q=source.pos_u.xyz;
        for(var t=0u;t<targets;t++){
            q+=shapes[t*count+vertex].pos.xyz*frame[base+joints*16u+t];
        }
        var prior=mat4x4f();
        for(var k=0u;k<4u;k++){
            let w=source.influence[k];
            if w>0.0 {prior+=matrix(base,source.joints[k])*w;}
        }
        old=(prior*vec4f(q,1)).xyz;
    }
    previous_positions[vertex]=vec4f(old,frame[3]);
    output_vertices[vertex]=Vertex(vec4f(position,source.pos_u.w),vec4f(norm,source.norm_v.w),source.color);
}
