// Puts colours that a game changed where they belong in a texture: a rectangle
// for each area, and one of a single texel for a value of its own.
@group(0) @binding(0) var<storage, read> areas: array<vec4u>;
@group(0) @binding(1) var<storage, read> values: array<u32>;
@group(0) @binding(2) var<uniform> size: vec4f;
struct Out { @builtin(position) at: vec4f, @location(0) @interpolate(flat) area: u32 }
@vertex fn vs(@builtin(vertex_index) v: u32, @builtin(instance_index) i: u32) -> Out {
  let a = areas[i];
  let corner = vec2f(f32((0x32u >> v) & 1u), f32((0x2cu >> v) & 1u));
  let p = vec2f(f32(a.x & 0xffffu), f32(a.x >> 16u)) + corner * vec2f(f32(a.y & 0xffffu), f32(a.y >> 16u));
  var o: Out;
  o.at = vec4f(p.x / size.x * 2.0 - 1.0, 1.0 - p.y / size.y * 2.0, 0.0, 1.0);
  o.area = i;
  return o;
}
@fragment fn fs(o: Out) -> @location(0) vec4f {
  let a = areas[o.area];
  let p = vec2u(o.at.xy) - vec2u(a.x & 0xffffu, a.x >> 16u);
  return unpack4x8unorm(values[a.z + p.y * (a.y & 0xffffu) + p.x]);
}
