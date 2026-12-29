// The rays of a frame: a few for each pixel, full of noise.
// size: the drawn picture and its shift. tune: pixels of it for each of these,
// radius of the sun, roughness up to which reflections are traced, brightest
// sample. more: 1 to trace the sun, 1 for reflections, 0 no indirect light,
// 1 only what the sky sends or 2 whole paths, reach of the sky's rays.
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

@fragment fn fs_around(@builtin(position) at: vec4f) -> @location(0) vec4f {
  let s = seen_at(at);
  if (!s.there || view.more.z < 0.5) { return vec4f(0); }
  begin_random(vec2u(at.xy), view.counts.z);
  let d = cosine_direction(s.normal);
  if (view.more.z < 1.5) {
    if (!missed(trace(s.start, d, view.more.w, true))) { return vec4f(0, 0, 0, 1); }
    return vec4f(sky_light(d, false), 1);
  }
  return vec4f(tame(path(s.start, d, false)), 1);
}

// alpha: how far the reflected thing is from the surface, negative in shadow.
@fragment fn fs_ahead(@builtin(position) at: vec4f) -> @location(0) vec4f {
  let s = seen_at(at);
  if (!s.there) { return vec4f(0); }
  begin_random(vec2u(at.xy) + vec2u(4099, 0), view.counts.z);
  var light = vec3f(0);
  first_reach = 0.0;
  if (view.more.y > 0.5 && s.roughness < view.tune.z) {
    var d = reflect(-s.eye, half_direction(s.normal, s.roughness));
    if (dot(d, s.normal) <= 0.0) { d = reflect(-s.eye, s.normal); }
    if (dot(d, s.normal) > 0.0) { light = tame(path(s.start, d, false)); }
  }
  var arrives = 1.0;
  if (view.more.x > 0.5) {
    let l = normalize(-lamps[0].toward.xyz);
    if (dot(l, s.normal) > 0.0) {
      let r = view.tune.y * sqrt(random());
      let a = 2.0 * PI * random();
      let d = normalize(around(l, vec3f(r * cos(a), r * sin(a), 1.0)));
      if (!missed(trace(s.start, d, FAR, true))) { arrives = 0.0; }
    }
  }
  return vec4f(light, (first_reach + 1e-3) * (arrives * 2.0 - 1.0));
}
