// Pictures of probes into numbers and back, two for each texel.
@group(0) @binding(0) var picture: texture_2d<f32>;
@group(0) @binding(1) var<storage, read_write> out: array<vec2u>;
// The first pair is the width.
@group(0) @binding(2) var<storage, read> saved: array<vec2u>;

@compute @workgroup_size(8, 8) fn take(@builtin(global_invocation_id) id: vec3u) {
  let size = textureDimensions(picture);
  if (any(id.xy >= size)) { return; }
  let c = textureLoad(picture, id.xy, 0);
  out[id.x + id.y * size.x] = vec2u(pack2x16float(c.xy), pack2x16float(c.zw));
}
@vertex fn vs(@builtin(vertex_index) i: u32) -> @builtin(position) vec4f {
  return vec4f(f32(i & 1u) * 4.0 - 1.0, f32(i >> 1u) * 4.0 - 1.0, 0, 1);
}
@fragment fn give(@builtin(position) at: vec4f) -> @location(0) vec4f {
  let v = saved[1u + u32(at.x) + u32(at.y) * saved[0].x];
  return vec4f(unpack2x16float(v.x), unpack2x16float(v.y));
}
