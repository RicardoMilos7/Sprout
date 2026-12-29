// Asking a grid of probes for light. Each probe keeps three small pictures of all
// directions, folded into squares with a rim of one texel: the light around, the
// light from one direction, and how far one can see.
struct Field {
  // Cells of the grid that have probes, now and before the last update.
  first: vec4i,
  first_before: vec4i,
  // Probes along x, y, z, and side by side in the pictures.
  counts: vec4i,
  // Where cell 0 is, and how far a thing is pushed off its surface, in cells.
  origin: vec4f,
  // Between probes. w: the farthest distance that is kept.
  spacing: vec4f,
  // rays of a probe, how much of the past stays, 1 to forget, brightest ray
  tune: vec4f,
  // probes take turns: every how many updates, and whose turn it is
  turns: vec4u,
  spin: array<vec4f, 3>,
}
@group(2) @binding(0) var<uniform> field: Field;
@group(2) @binding(1) var field_light: texture_2d<f32>;
@group(2) @binding(2) var field_shine: texture_2d<f32>;
@group(2) @binding(3) var field_reach: texture_2d<f32>;
@group(2) @binding(4) var field_sampler: sampler;
const LIGHT_SIDE = 8;
const SHINE_SIDE = 16;
const REACH_SIDE = 16;

fn oct_in(d: vec3f) -> vec2f {
  let p = d.xy / (abs(d.x) + abs(d.y) + abs(d.z));
  return select((1.0 - abs(p.yx)) * select(vec2f(-1), vec2f(1), p >= vec2f(0)), p, d.z >= 0.0) * 0.5 + 0.5;
}
fn oct_out(e: vec2f) -> vec3f {
  let p = e * 2.0 - 1.0;
  var n = vec3f(p, 1.0 - abs(p.x) - abs(p.y));
  let t = max(-n.z, 0.0);
  n.x += select(t, -t, n.x >= 0.0);
  n.y += select(t, -t, n.y >= 0.0);
  return normalize(n);
}
// A cell keeps its place in the pictures while the grid moves with the camera.
fn slot_of(cell: vec3i) -> i32 {
  let n = field.counts.xyz;
  let w = ((cell % n) + n) % n;
  return w.x + n.x * (w.y + n.y * w.z);
}
fn cell_of(slot: i32) -> vec3i {
  let n = field.counts.xyz;
  let w = vec3i(slot % n.x, slot / n.x % n.y, slot / (n.x * n.y));
  return field.first.xyz + ((w - field.first.xyz) % n + n) % n;
}
fn probe_at(cell: vec3i) -> vec3f { return field.origin.xyz + vec3f(cell) * field.spacing.xyz; }
fn field_uv(slot: i32, side: i32, d: vec3f, size: vec2f) -> vec2f {
  let corner = vec2f(vec2i(slot % field.counts.w, slot / field.counts.w) * side);
  return (corner + 1.0 + oct_in(d) * f32(side - 2)) / size;
}

// around: mean radiance over the half sphere of the normal. ahead: from one
// direction, as a rough mirror would show it. sure: 0 outside of the grid.
struct Lit { around: vec3f, ahead: vec3f, sure: f32 }
fn field_at(at: vec3f, n: vec3f, eye: vec3f, ahead: vec3f) -> Lit {
  let step = min(field.spacing.x, min(field.spacing.y, field.spacing.z));
  let off = at + (n * 0.4 + eye * 0.6) * step * field.origin.w;
  let q = (off - field.origin.xyz) / field.spacing.xyz;
  let last = field.first.xyz + field.counts.xyz - 1;
  let base = clamp(vec3i(floor(q)), field.first.xyz, last - 1);
  let f = clamp(q - vec3f(base), vec3f(0), vec3f(1));
  let light_size = vec2f(textureDimensions(field_light));
  let shine_size = vec2f(textureDimensions(field_shine));
  let reach_size = vec2f(textureDimensions(field_reach));
  var out: Lit;
  var total = 0.0;
  for (var i = 0; i < 8; i++) {
    let o = vec3i(i & 1, (i >> 1u) & 1, i >> 2u);
    let cell = base + o;
    let p = probe_at(cell);
    let slot = slot_of(cell);
    // Rather those in front of the surface.
    let face = dot(normalize(p - at + n * 1e-4), n) * 0.5 + 0.5;
    var w = face * face + 0.05;
    // Rather those that can see the surface: the mean distance and its spread
    // say how likely something is in between.
    let to = off - p;
    let far = length(to);
    let d = to / max(far, 1e-5);
    let seen = textureSampleLevel(field_reach, field_sampler, field_uv(slot, REACH_SIDE, d, reach_size), 0.0).xy;
    if (far > seen.x) {
      let spread = max(abs(seen.y - seen.x * seen.x), 1e-5 * step * step);
      let beyond = far - seen.x;
      let chance = spread / (spread + beyond * beyond);
      w *= max(chance * chance * chance, 1e-4);
    }
    // A little light is no light, or walls would glow behind.
    if (w < 0.2) { w *= w * w * 25.0; }
    let share = mix(1.0 - f, f, vec3f(o));
    w *= share.x * share.y * share.z + 1e-4;
    let light = textureSampleLevel(field_light, field_sampler, field_uv(slot, LIGHT_SIDE, n, light_size), 0.0);
    // Negative: a probe inside of something.
    if (light.a <= 0.0) { continue; }
    out.around += light.rgb * w;
    out.ahead += textureSampleLevel(field_shine, field_sampler, field_uv(slot, SHINE_SIDE, ahead, shine_size), 0.0).rgb * w;
    total += w;
  }
  if (total <= 0.0) { return out; }
  out.around /= total;
  out.ahead /= total;
  let outside = max(vec3f(field.first.xyz) - q, q - vec3f(last));
  // Probes a little inside of the walls still answer for them.
  out.sure = clamp(2.0 - 2.0 * max(outside.x, max(outside.y, outside.z)), 0.0, 1.0);
  return out;
}
