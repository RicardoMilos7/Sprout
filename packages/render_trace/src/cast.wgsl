struct Ask { o: vec3f, most: f32, d: vec3f, any: u32 }
@group(1) @binding(0) var<storage, read> asks: array<Ask>;
// Distance, place and place within the triangle.
@group(1) @binding(1) var<storage, read_write> found: array<vec4f>;
@compute @workgroup_size(64) fn main(@builtin(global_invocation_id) id: vec3u) {
  if (id.x >= arrayLength(&asks)) { return; }
  let a = asks[id.x];
  let h = trace(a.o, a.d, a.most, a.any != 0u);
  found[id.x] = select(vec4f(h.t, f32(places[min(h.place, arrayLength(&places) - 1u)].number), h.at), vec4f(-1), missed(h));
}
