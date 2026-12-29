// The light of all bounces that a path does not follow, from the probes.
fn rest_of(s: Surface, v: vec3f) -> vec3f {
  let l = field_at(s.at, s.normal, v, reflect(-v, s.normal));
  let f = fresnel(max(dot(s.normal, v), 1e-4), mix(vec3f(0.04), s.albedo, s.metallic));
  let ahead = mix(l.ahead, l.around, smoothstep(0.4, 0.9, s.roughness));
  return (l.around * (vec3f(1) - f) * s.albedo * (1.0 - s.metallic) + ahead * f) * l.sure;
}
fn mirrored(at: vec3f, n: vec3f, eye: vec3f) -> vec3f {
  let d = reflect(-eye, n);
  let l = field_at(at, n, eye, d);
  return mix(sky_light(d, false), l.ahead, l.sure);
}
