// The surfaces that were drawn, from which light is looked for.
@group(1) @binding(0) var depth: texture_depth_2d;
@group(1) @binding(1) var normals: texture_2d<f32>;

struct Seen { there: bool, at: vec3f, normal: vec3f, roughness: f32, eye: vec3f, start: vec3f }
fn seen_at(at: vec4f) -> Seen {
  var s: Seen;
  let px = min(vec2i(at.xy) * i32(view.tune.x), vec2i(view.size.xy) - 1);
  let z = textureLoad(depth, px, 0);
  if (z >= 1.0) { return s; }
  let p = (vec2f(px) + 0.5 - view.size.zw) / view.size.xy;
  let h = view.back * vec4f(p.x * 2.0 - 1.0, 1.0 - p.y * 2.0, z, 1.0);
  let n = textureLoad(normals, px, 0);
  s.there = true;
  s.at = h.xyz / h.w;
  s.normal = normalize(n.xyz);
  s.roughness = n.w;
  s.eye = normalize(view.eye.xyz - s.at);
  s.start = s.at + s.normal * (2e-4 + 1e-3 * dot(s.at - view.eye.xyz, view.ahead.xyz));
  return s;
}
fn tame(c: vec3f) -> vec3f {
  let most = max(c.x, max(c.y, c.z));
  if (!(most < 1e6)) { return vec3f(0); }
  return c * min(1.0, view.tune.w / max(most, 1e-6));
}
