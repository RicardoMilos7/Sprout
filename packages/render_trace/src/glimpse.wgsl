// Light without following rays through the scene: from the probes alone, or from
// what the last picture shows, and from the probes where it shows nothing.
@group(1) @binding(2) var flow: texture_2d<f32>;
@group(1) @binding(3) var last: texture_2d<f32>;

fn asked(s: Seen, n: vec3f, ahead: vec3f) -> Lit {
  var l = field_at(s.at, n, s.eye, ahead);
  l.around = mix(sky_light(n, false), l.around, l.sure);
  l.ahead = mix(sky_light(ahead, false), l.ahead, l.sure);
  return l;
}
@fragment fn fs_field_around(@builtin(position) at: vec4f) -> @location(0) vec4f {
  let s = seen_at(at);
  if (!s.there) { return vec4f(0, 0, 0, -1); }
  return vec4f(asked(s, s.normal, s.normal).around, 1);
}
@fragment fn fs_field_ahead(@builtin(position) at: vec4f) -> @location(0) vec4f {
  let s = seen_at(at);
  if (!s.there) { return vec4f(-1); }
  let l = asked(s, s.normal, reflect(-s.eye, s.normal));
  return vec4f(mix(l.ahead, l.around, smoothstep(0.4, 0.9, s.roughness)), -1);
}

struct Glimpse { hit: bool, light: vec3f, far: f32 }
// Walk along a ray over the picture, in steps that grow.
fn glimpse(s: Seen, d: vec3f, reach: f32, steps: i32) -> Glimpse {
  var out: Glimpse;
  // No last picture yet.
  if (view.more.w <= 0.0) { return out; }
  let shift = random();
  var before = 0.0;
  for (var i = 0; i < steps; i++) {
    let part = (f32(i) + shift + 0.3) / f32(steps);
    let along = reach * part * part;
    let p = s.start + d * along;
    let c = view.clip * vec4f(p, 1.0);
    if (c.w <= 1e-4) { break; }
    let uv = vec2f(c.x / c.w * 0.5 + 0.5, 0.5 - c.y / c.w * 0.5);
    if (any(uv <= vec2f(0)) || any(uv >= vec2f(1))) { break; }
    let px = vec2i(uv * view.size.xy + view.size.zw);
    let z = textureLoad(depth, min(px, vec2i(view.size.xy) - 1), 0);
    if (z < 1.0) {
      let h = view.back * vec4f(uv.x * 2.0 - 1.0, 1.0 - uv.y * 2.0, z, 1.0);
      let behind = dot(p - h.xyz / h.w, view.ahead.xyz);
      let deep = dot(p - view.eye.xyz, view.ahead.xyz);
      let thick = 0.05 + 0.02 * deep + (along - before) * 1.5;
      if (behind > 1e-3 * deep && behind < thick) {
        // The back of a thing is not in the picture.
        if (dot(textureLoad(normals, px, 0).xyz, d) > 0.1) { break; }
        let code = vec4u(round(textureLoad(flow, px, 0) * 255.0));
        let pair = vec2u(code.x + code.y * 256u, code.z + code.w * 256u);
        if (pair.x == 0u || pair.y == 0u) { break; }
        let was = uv - (vec2f(pair) - 32768.0) / 32767.0;
        if (any(was <= vec2f(0)) || any(was >= vec2f(1))) { break; }
        out.hit = true;
        out.light = tame(textureLoad(last, vec2i(was * view.size.xy), 0).rgb);
        out.far = along;
        return out;
      }
    }
    before = along;
  }
  return out;
}
@fragment fn fs_screen_around(@builtin(position) at: vec4f) -> @location(0) vec4f {
  let s = seen_at(at);
  if (!s.there) { return vec4f(0); }
  begin_random(vec2u(at.xy), view.counts.z);
  let d = cosine_direction(s.normal);
  let g = glimpse(s, d, view.more.w, 12);
  if (g.hit) { return vec4f(g.light, 1); }
  return vec4f(asked(s, s.normal, d).ahead, 1);
}
@fragment fn fs_screen_ahead(@builtin(position) at: vec4f) -> @location(0) vec4f {
  let s = seen_at(at);
  if (!s.there) { return vec4f(0); }
  if (s.roughness >= view.tune.z) { return vec4f(0, 0, 0, 1e-3); }
  begin_random(vec2u(at.xy) + vec2u(4099, 0), view.counts.z);
  var d = reflect(-s.eye, half_direction(s.normal, s.roughness));
  if (dot(d, s.normal) <= 0.0) { d = reflect(-s.eye, s.normal); }
  let g = glimpse(s, d, 30.0, 40);
  if (g.hit) { return vec4f(g.light, g.far + 1e-3); }
  return vec4f(asked(s, s.normal, d).ahead, 1e3);
}
