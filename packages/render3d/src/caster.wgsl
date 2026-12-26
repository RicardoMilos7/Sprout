// One fullscreen atlas tile per pass viewport. Depth is written only after the
// true material-side/alpha test (vertex-only depth would make cutouts opaque).
struct I { model:mat4x4f, previous:mat4x4f, ids:vec4f };
struct M { base:vec4f, emissive:vec4f, parameters:vec4f };
@group(0) @binding(0) var<uniform> light_clip:mat4x4f;
@group(0) @binding(1) var<storage,read> instances:array<I>;
@group(0) @binding(2) var<storage,read> materials:array<M>;
struct In { @location(0) position:vec4f, @location(2) color:vec4f, @builtin(instance_index) i:u32 };
struct Out { @builtin(position) position:vec4f, @location(0) @interpolate(flat) mat:u32, @location(1) alpha:f32 };
@vertex fn vs(v:In)->Out {
  let obj=instances[v.i];
  var out:Out;out.position=light_clip*(obj.model*vec4f(v.position.xyz,1.0));out.mat=u32(obj.ids.x);out.alpha=v.color.a;return out;
}
@fragment fn fs(v:Out,@builtin(front_facing) front:bool)->@location(0)vec4f {
  let m=materials[v.mat];
  if (!front && m.parameters.w<0.5) || m.parameters.z>1.5 || (m.parameters.z>0.5 && m.base.a*v.alpha<m.parameters.y) {discard;}
  return vec4f(0.0);
}
