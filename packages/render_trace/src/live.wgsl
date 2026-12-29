// The rays of a frame: a few for each pixel, full of noise.
// size: the drawn picture and its shift. tune: pixels of it for each of these,
// radius of the sun, roughness up to which reflections are traced, brightest
// sample. more: 1 to trace the sun, 1 for reflections, 2 for those of
// the probes, 0 no indirect light,
// 1 only what the sky sends or 2 whole paths, reach of the sky's rays.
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
  if (view.more.y > 1.5) {
    light = tame(mirrored(s.at, s.normal, s.eye));
  } else if (view.more.y > 0.5 && s.roughness < view.tune.z) {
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
