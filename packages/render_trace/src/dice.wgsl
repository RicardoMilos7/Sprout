// Chance: numbers, and directions around a normal.
// Random numbers: PCG, one stream for each pixel and frame.
var<private> seed: u32;
fn begin_random(px: vec2u, frame: u32) {
  seed = px.x * 1973u + px.y * 9277u + frame * 26699u + 1u;
  _ = random(); _ = random();
}
fn random() -> f32 {
  seed = seed * 747796405u + 2891336453u;
  let w = ((seed >> ((seed >> 28u) + 4u)) ^ seed) * 277803737u;
  return f32((w >> 22u) ^ w) * (1.0 / 4294967808.0);
}

fn around(n: vec3f, q: vec3f) -> vec3f {
  let s = select(-1.0, 1.0, n.z >= 0.0);
  let a = -1.0 / (s + n.z);
  let b = n.x * n.y * a;
  return vec3f(1.0 + s * n.x * n.x * a, s * b, -s * n.x) * q.x + vec3f(b, s + n.y * n.y * a, -n.y) * q.y + n * q.z;
}
fn cosine_direction(n: vec3f) -> vec3f {
  let r = sqrt(random());
  let a = 2.0 * PI * random();
  return around(n, vec3f(r * cos(a), r * sin(a), sqrt(max(1.0 - r * r, 0.0))));
}
fn half_direction(n: vec3f, roughness: f32) -> vec3f {
  let a2 = pow(roughness, 4.0);
  let r = random();
  let c = sqrt((1.0 - r) / (1.0 + (a2 - 1.0) * r));
  let a = 2.0 * PI * random();
  let e = sqrt(max(1.0 - c * c, 0.0));
  return around(n, vec3f(e * cos(a), e * sin(a), c));
}
