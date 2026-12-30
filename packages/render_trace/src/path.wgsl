// The reference: whole paths of light, as many as one has time for.
@group(1) @binding(0) var before: texture_2d<f32>;

// tune.x: paths for each pixel now. tune.y: those that `before` holds. tune.z:
// the brightest path that counts. tune.w: 1 leaves out what is behind the scene;
// alpha is the part of a pixel that something covers.
// The mean is kept as half floats, and cards round those down. Over many calls that
// made it darker and darker, so chance decides here: right on average.
fn half_by_chance(v: vec4f) -> vec4f {
  let up = vec4u(vec4f(random(), random(), random(), random()) * 8192.0);
  return bitcast<vec4f>((bitcast<vec4u>(max(v, vec4f(0))) + up) & vec4u(0xffffe000u));
}

@fragment fn fs_path(@builtin(position) at: vec4f) -> @location(0) vec4f {
  begin_random(vec2u(at.xy), view.counts.z);
  var sum = vec4f(0);
  let n = u32(view.tune.x);
  for (var i = 0u; i < n; i++) {
    let p = floor(at.xy) + vec2f(random(), random());
    let ndc = vec2f(p.x / view.size.x * 2.0 - 1.0, 1.0 - p.y / view.size.y * 2.0);
    let a = view.back * vec4f(ndc, 0.0, 1.0);
    let b = view.back * vec4f(ndc, 1.0, 1.0);
    let near = a.xyz / a.w;
    var one = path(near, normalize(b.xyz / b.w - near), true);
    let bare = view.tune.w > 0.5 && first_open;
    if (bare) { one = vec3f(0); }
    // A number that is none would stay in the mean for ever.
    one *= min(1.0, view.tune.z / max(max(one.x, max(one.y, one.z)), 1e-6));
    if (all(one < vec3f(1e6))) { sum += vec4f(one, select(1.0, 0.0, bare)); }
  }
  let old = textureLoad(before, vec2u(at.xy), 0);
  return half_by_chance(mix(sum / view.tune.x, old, view.tune.y / (view.tune.x + view.tune.y)));
}
