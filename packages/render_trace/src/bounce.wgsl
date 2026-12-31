// All light that comes back along one path. `sun` shows the glow of the sun in
// the sky to its first ray.
// How far its first ray went.
var<private> first_reach: f32;
// Whether that ray met nothing.
var<private> first_open: bool;
fn path(start: vec3f, toward: vec3f, sun: bool) -> vec3f {
  var o = start;
  var d = toward;
  var sum = vec3f(0);
  var left = vec3f(1);
  for (var bounce = 0u; bounce <= view.counts.w; bounce++) {
    // Stochastic alpha coverage chooses either the surface or transmission
    // to the next candidate, without adding an opaque shadow. Do not disturb
    // the random stream for the existing opaque/cutout-only case.
    var h: Hit;
    if (view.sky[2].w > 1.5) {
      h=trace_sampled(o,d,FAR,u32(random()*16777216.0));
    } else {
      h=trace(o,d,FAR,false);
    }
    if (bounce == 0u) {
      first_reach = min(h.t, 1e4);
      first_open = missed(h);
    }
    if (missed(h)) {
      sum += left * sky_light(d, sun && bounce == 0u);
      break;
    }
    let s = surface_of(h, o, d);
    if s.unlit { sum += left * s.albedo; break; }
    sum += left * s.glow;
    let v = -d;
    sum += left * direct_light(s, v);
    if (bounce == view.counts.w) {
      sum += left * rest_of(s, v);
      break;
    }
    // Follow the shiny or the matt part, and divide by the chance of the way
    // taken under both.
    let nv = max(dot(s.normal, v), 1e-4);
    let f = fresnel(nv, mix(vec3f(0.04), s.albedo, s.metallic));
    let shiny = dot(f, vec3f(0.3333));
    let matt = dot((vec3f(1) - f) * s.albedo, vec3f(0.3333)) * (1.0 - s.metallic);
    if (shiny + matt <= 0.0) { break; }
    let chance = clamp(shiny / (shiny + matt), 0.1, 1.0);
    let shiny_chance = select(chance, 1.0, s.metallic >= 1.0);
    if (random() < shiny_chance) {
      d = reflect(-v, half_direction(s.normal, s.roughness));
    } else {
      d = cosine_direction(s.normal);
    }
    let nl = dot(s.normal, d);
    if (nl <= 0.0 || dot(s.flat_normal, d) <= 0.0) { break; }
    let half_way = normalize(v + d);
    let nh = max(dot(s.normal, half_way), 0.0);
    let hv = max(dot(half_way, v), 1e-4);
    let odds = shiny_chance * ggx(nh, s.roughness) * nh / (4.0 * hv) + (1.0 - shiny_chance) * nl / PI;
    left *= reflect_light(s, v, d) / max(odds, 1e-9);
    if (bounce >= 2u) {
      let keep = clamp(max(left.x, max(left.y, left.z)), 0.05, 1.0);
      if (random() >= keep) { break; }
      left /= keep;
    }
    o = off(s);
  }
  return sum;
}
