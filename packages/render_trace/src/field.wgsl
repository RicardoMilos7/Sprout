// Keeping the probes of a grid up to date: a few rays from each, then what they
// found is taken in. Light that bounces again comes from the probes themselves.
@group(1) @binding(0) var found: texture_2d<f32>;
@group(1) @binding(1) var kept: texture_2d<f32>;
@group(1) @binding(2) var kept_shine: texture_2d<f32>;
@group(1) @binding(3) var kept_reach: texture_2d<f32>;

fn ray_of(i: u32) -> vec3f {
  let n = field.tune.x;
  let a = f32(i) * 2.39996323;
  let y = 1.0 - (2.0 * f32(i) + 1.0) / n;
  let r = sqrt(max(1.0 - y * y, 0.0));
  let d = vec3f(cos(a) * r, y, sin(a) * r);
  return normalize(field.spin[0].xyz * d.x + field.spin[1].xyz * d.y + field.spin[2].xyz * d.z);
}
fn probes() -> i32 { return field.counts.x * field.counts.y * field.counts.z; }

// One row for each probe whose turn it is. alpha: how far, negative from inside.
@fragment fn fs_field_rays(@builtin(position) at: vec4f) -> @location(0) vec4f {
  let slot = i32(u32(at.y) * field.turns.x + field.turns.y);
  if (slot >= probes()) { return vec4f(0); }
  begin_random(vec2u(at.xy), view.counts.z);
  let d = ray_of(u32(at.x));
  // Grids and walls both like round numbers. A millimetre earlier, a ray always
  // meets the wall that its probe lies in, and not by chance of rounding.
  let o = probe_at(cell_of(slot)) - d * 0.001;
  let h = trace(o, d, FAR, false);
  if (missed(h)) { return vec4f(sky_light(d, false), 1e4); }
  let s = surface_of(h, o, d);
  if (s.back) { return vec4f(0, 0, 0, -h.t); }
  if s.unlit { return vec4f(s.albedo,h.t); }
  var light = s.glow + direct_light(s, -d);
  let around = field_at(s.at, s.normal, -d, s.normal);
  light += mix(sky_light(s.normal, false), around.around, around.sure) * s.albedo * (1.0 - 0.3 * s.metallic);
  let most = max(light.x, max(light.y, light.z));
  if (!(most < 1e6)) { light = vec3f(0); }
  return vec4f(light * min(1.0, field.tune.w / max(most, 1e-6)), h.t);
}

struct Texel { slot: i32, row: i32, mine: bool, fresh: bool, d: vec3f }
fn texel_at(at: vec4f, side: i32) -> Texel {
  let px = vec2i(at.xy);
  var t: Texel;
  t.slot = px.x / side + px.y / side * field.counts.w;
  t.row = t.slot / i32(field.turns.x);
  t.mine = t.slot < probes() && u32(t.slot) % field.turns.x == field.turns.y;
  if (t.slot < probes()) {
    let c = cell_of(t.slot);
    t.fresh = field.tune.z > 0.5
      || any(c < field.first_before.xyz) || any(c >= field.first_before.xyz + field.counts.xyz);
  }
  var e = (vec2f(px % side) - 0.5) / f32(side - 2);
  // The rim repeats what lies across the fold.
  if (e.x < 0.0) { e = vec2f(-e.x, 1.0 - e.y); }
  if (e.x > 1.0) { e = vec2f(2.0 - e.x, 1.0 - e.y); }
  if (e.y < 0.0) { e = vec2f(1.0 - e.x, -e.y); }
  if (e.y > 1.0) { e = vec2f(1.0 - e.x, 2.0 - e.y); }
  t.d = oct_out(e);
  return t;
}
// The share of the past after `age` updates: a plain mean at first.
fn stays(age: f32) -> f32 { return min(field.tune.y, age / (age + 1.0)); }

// The mean light of all rays of a probe.
fn mean_of(row: i32) -> f32 {
  var sum = 0.0;
  for (var i = 0u; i < u32(field.tune.x); i++) {
    let c = textureLoad(found, vec2i(i32(i), row), 0);
    if (c.a > 0.0) { sum += dot(c.rgb, vec3f(0.3333)); }
  }
  return sum / field.tune.x;
}
// Less than 1 when something has happened to the light. Single directions change
// from one update to the next by chance, so this compares the mean of all rays
// over a few updates with that over many.
fn calm(t: Texel) -> f32 {
  let corner = vec2i(t.slot % field.counts.w, t.slot / field.counts.w);
  let slow = textureLoad(kept_shine, corner * SHINE_SIDE, 0).a;
  let fast = textureLoad(kept_reach, corner * REACH_SIDE, 0).z;
  return 1.0 - 0.9 * smoothstep(0.04, 0.2, abs(slow - fast) / max(max(slow, fast), 1e-4));
}

// alpha: updates so far, negative where many rays start inside of something.
@fragment fn fs_field_light(@builtin(position) at: vec4f) -> @location(0) vec4f {
  let t = texel_at(at, LIGHT_SIDE);
  var old = textureLoad(kept, vec2i(at.xy), 0);
  if (t.fresh) { old = vec4f(0); }
  if (!t.mine) { return old; }
  var sum = vec3f(0);
  var total = 0.0;
  var inside = 0.0;
  for (var i = 0u; i < u32(field.tune.x); i++) {
    let c = textureLoad(found, vec2i(i32(i), t.row), 0);
    if (c.a < 0.0) { inside += 1.0; continue; }
    let w = max(dot(ray_of(i), t.d), 0.0);
    sum += c.rgb * w;
    total += w;
  }
  let now = sum / max(total, 1e-4);
  let age = abs(old.a);
  let past = stays(age) * calm(t);
  let next = min(age + 1.0, 1000.0);
  return vec4f(mix(now, old.rgb, past), select(next, -next, inside > 0.25 * field.tune.x));
}
// alpha: the mean light of the probe over many updates.
@fragment fn fs_field_shine(@builtin(position) at: vec4f) -> @location(0) vec4f {
  let t = texel_at(at, SHINE_SIDE);
  var old = textureLoad(kept, vec2i(at.xy), 0);
  if (t.fresh) { old = vec4f(0); }
  if (!t.mine) { return old; }
  var sum = vec3f(0);
  var total = 0.0;
  for (var i = 0u; i < u32(field.tune.x); i++) {
    let c = textureLoad(found, vec2i(i32(i), t.row), 0);
    if (c.a < 0.0) { continue; }
    let w = pow(max(dot(ray_of(i), t.d), 0.0), 32.0);
    sum += c.rgb * w;
    total += w;
  }
  let past = stays(textureLoad(kept_reach, vec2i(at.xy), 0).a * select(1.0, 0.0, t.fresh)) * calm(t);
  let mean = mix(mean_of(t.row), old.a, past);
  if (total < 1e-3) { return vec4f(old.rgb, mean); }
  return vec4f(mix(sum / total, old.rgb, past), mean);
}
// Distance, its square, the mean light over a few updates, updates so far.
@fragment fn fs_field_reach(@builtin(position) at: vec4f) -> @location(0) vec4f {
  let t = texel_at(at, REACH_SIDE);
  var old = textureLoad(kept, vec2i(at.xy), 0);
  if (t.fresh) { old = vec4f(0); }
  if (!t.mine) { return old; }
  var sum = vec2f(0);
  var total = 0.0;
  for (var i = 0u; i < u32(field.tune.x); i++) {
    let c = textureLoad(found, vec2i(i32(i), t.row), 0);
    let w = pow(max(dot(ray_of(i), t.d), 0.0), 50.0);
    // Seen from behind, a wall counts as near.
    let far = min(select(c.a, -0.2 * c.a, c.a < 0.0), field.spacing.w);
    sum += vec2f(far, far * far) * w;
    total += w;
  }
  let mean = mix(mean_of(t.row), old.z, min(stays(old.a), pow(0.5, f32(field.turns.x))));
  if (total < 1e-3) { return vec4f(old.xy, mean, old.a); }
  return vec4f(mix(sum / total, old.xy, stays(old.a)), mean, min(old.a + 1.0, 1000.0));
}
