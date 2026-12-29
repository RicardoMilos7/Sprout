// Materials and lamps of a TraceScene, and the light that things send back. The
// sums are those of the forward renderer.
struct Coat { base: vec4f, glow: vec3f, metallic: f32, roughness: f32, texel: u32, size: vec2u }
// at.w: 0 sun, 1 point, 2 spot. toward.w: range. power.w and more.x: cosines of the cone.
struct Lamp { at: vec4f, toward: vec4f, power: vec4f, more: vec4f }
@group(0) @binding(4) var<storage, read> coats: array<Coat>;
@group(0) @binding(5) var<storage, read> lamps: array<Lamp>;
@group(0) @binding(6) var<storage, read> texels: array<u32>;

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

struct Surface {
  at: vec3f,
  flat_normal: vec3f,
  normal: vec3f,
  albedo: vec3f,
  metallic: f32,
  roughness: f32,
  glow: vec3f,
}
fn light_of(c: vec3f) -> vec3f {
  return select(pow((c + 0.055) / 1.055, vec3f(2.4)), c / 12.92, c <= vec3f(0.04045));
}
fn texel_of(c: Coat, x: i32, y: i32) -> vec3f {
  let s = vec2i(c.size);
  let q = vec2u(((vec2i(x, y) % s) + s) % s);
  return light_of(unpack4x8unorm(texels[c.texel + q.y * c.size.x + q.x]).rgb);
}
fn picture_of(c: Coat, uv: vec2f) -> vec3f {
  let p = uv * vec2f(c.size) - 0.5;
  let i = vec2i(floor(p));
  let f = fract(p);
  return mix(mix(texel_of(c, i.x, i.y), texel_of(c, i.x + 1, i.y), f.x),
             mix(texel_of(c, i.x, i.y + 1), texel_of(c, i.x + 1, i.y + 1), f.x), f.y);
}
fn surface_of(h: Hit, o: vec3f, d: vec3f) -> Surface {
  let t = tris[h.tri];
  let p = places[h.place];
  let c = coats[p.paint];
  let w = 1.0 - h.at.x - h.at.y;
  let across = cross(t.u, t.v);
  let round = unfold(t.n0) * w + unfold(t.n1) * h.at.x + unfold(t.n2) * h.at.y;
  var s: Surface;
  s.at = o + d * h.t;
  s.flat_normal = normalize(p.x.xyz * across.x + p.y.xyz * across.y + p.z.xyz * across.z);
  s.normal = normalize(p.x.xyz * round.x + p.y.xyz * round.y + p.z.xyz * round.z);
  // Whatever the ray sees is the front.
  if (dot(s.normal, s.flat_normal) < 0.0) { s.flat_normal = -s.flat_normal; }
  if (dot(s.flat_normal, d) > 0.0) { s.flat_normal = -s.flat_normal; s.normal = -s.normal; }
  s.albedo = c.base.rgb * unpack4x8unorm(t.tint).rgb;
  if (c.size.x > 0u) {
    let uv = unpack2x16float(t.uv.x) * w + unpack2x16float(t.uv.y) * h.at.x + unpack2x16float(t.uv.z) * h.at.y;
    s.albedo *= picture_of(c, uv);
  }
  s.metallic = c.metallic;
  s.roughness = c.roughness;
  s.glow = c.glow;
  return s;
}
// A start that does not hit the surface it leaves.
fn off(s: Surface) -> vec3f {
  return s.at + s.flat_normal * (1e-4 + 2e-4 * max(max(abs(s.at.x), abs(s.at.y)), abs(s.at.z)));
}

fn ggx(nh: f32, roughness: f32) -> f32 {
  let a2 = pow(roughness, 4.0);
  let d = nh * nh * (a2 - 1.0) + 1.0;
  return a2 / max(PI * d * d, 1e-9);
}
fn mask(x: f32, roughness: f32) -> f32 {
  let k = (roughness + 1.0) * (roughness + 1.0) * 0.125;
  return x / max(x * (1.0 - k) + k, 1e-6);
}
fn fresnel(c: f32, f0: vec3f) -> vec3f { return f0 + (vec3f(1) - f0) * pow(clamp(1.0 - c, 0.0, 1.0), 5.0); }
// What a surface sends towards v of light from l, cosine included.
fn reflect_light(s: Surface, v: vec3f, l: vec3f) -> vec3f {
  let nl = dot(s.normal, l);
  if (nl <= 0.0 || dot(s.flat_normal, l) <= 0.0) { return vec3f(0); }
  let nv = max(dot(s.normal, v), 1e-4);
  let h = normalize(v + l);
  let nh = max(dot(s.normal, h), 0.0);
  let f = fresnel(max(dot(h, v), 0.0), mix(vec3f(0.04), s.albedo, s.metallic));
  let spec = ggx(nh, s.roughness) * mask(nv, s.roughness) * mask(nl, s.roughness) * f / max(4.0 * nv * nl, 1e-4);
  return ((vec3f(1) - f) * (1.0 - s.metallic) * s.albedo / PI + spec) * nl;
}

struct Beam { l: vec3f, far: f32, power: vec3f }
fn beam_of(i: u32, at: vec3f) -> Beam {
  let k = lamps[i];
  if (k.at.w < 0.5) { return Beam(normalize(-k.toward.xyz), FAR, k.power.rgb); }
  let delta = k.at.xyz - at;
  let far = length(delta);
  if (!(far > 1e-5 && far < k.toward.w)) { return Beam(vec3f(0, 1, 0), 0.0, vec3f(0)); }
  let l = delta / far;
  var cone = 1.0;
  if (k.at.w > 1.5) {
    cone = clamp((dot(-l, normalize(k.toward.xyz)) - k.more.x) / max(k.power.w - k.more.x, 1e-4), 0.0, 1.0);
  }
  let r = far / k.toward.w;
  let window = clamp(1.0 - r * r * r * r, 0.0, 1.0);
  return Beam(l, far, k.power.rgb * (cone * cone * window * window / max(far * far, 1e-4)));
}
// Light straight from lamps: from one of them, chosen by chance and counted for all.
fn direct_light(s: Surface, v: vec3f) -> vec3f {
  let n = view.counts.y;
  if (n == 0u) { return vec3f(0); }
  let i = min(u32(random() * f32(n)), n - 1u);
  let b = beam_of(i, s.at);
  if (b.far <= 0.0) { return vec3f(0); }
  let c = reflect_light(s, v, b.l) * b.power * f32(n);
  if (max(c.x, max(c.y, c.z)) <= 0.0) { return vec3f(0); }
  if (!missed(trace(off(s), b.l, b.far * 0.9999, true))) { return vec3f(0); }
  return c;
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
