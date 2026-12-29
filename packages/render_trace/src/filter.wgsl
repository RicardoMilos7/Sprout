// From few rays to a calm picture: gather over frames, smooth along surfaces,
// and fill the drawn picture. No pass here follows a ray.
@group(1) @binding(0) var depth: texture_depth_2d;
@group(1) @binding(1) var normals: texture_2d<f32>;
@group(1) @binding(2) var flow: texture_2d<f32>;
@group(1) @binding(3) var guide: texture_2d<f32>;
@group(1) @binding(4) var guide_before: texture_2d<f32>;
@group(1) @binding(5) var fresh: texture_2d<f32>;
@group(1) @binding(6) var gathered: texture_2d<f32>;
@group(1) @binding(7) var<uniform> hop: vec4f;
@group(1) @binding(8) var other: texture_2d<f32>;

fn fold(n: vec3f) -> vec2f {
  let p = n.xy / (abs(n.x) + abs(n.y) + abs(n.z));
  return select((1.0 - abs(p.yx)) * select(vec2f(-1), vec2f(1), p >= vec2f(0)), p, n.z >= 0.0);
}
fn spread(e: vec2f) -> vec3f {
  var n = vec3f(e, 1.0 - abs(e.x) - abs(e.y));
  let t = max(-n.z, 0.0);
  n.x += select(t, -t, n.x >= 0.0);
  n.y += select(t, -t, n.y >= 0.0);
  return normalize(n);
}
fn luma(c: vec3f) -> f32 { return dot(c, vec3f(0.2126, 0.7152, 0.0722)); }
fn drawn(px: vec2i) -> vec2i { return min(px * i32(view.tune.x), vec2i(view.size.xy) - 1); }
// The point at a depth ahead of the camera, behind a pixel of the drawn picture.
fn point(px: vec2i, deep: f32) -> vec3f {
  let p = (vec2f(px) + 0.5 - view.size.zw) / view.size.xy;
  let ndc = vec2f(p.x * 2.0 - 1.0, 1.0 - p.y * 2.0);
  let a = view.back * vec4f(ndc, 0.0, 1.0);
  let b = view.back * vec4f(ndc, 1.0, 1.0);
  let near = a.xyz / a.w;
  let along = b.xyz / b.w - near;
  return near + along * ((deep - dot(near - view.eye.xyz, view.ahead.xyz)) / dot(along, view.ahead.xyz));
}

// Normal, roughness and depth of the surfaces that the rays start from.
@fragment fn fs_guide(@builtin(position) at: vec4f) -> @location(0) vec4f {
  let px = drawn(vec2i(at.xy));
  let z = textureLoad(depth, px, 0);
  if (z >= 1.0) { return vec4f(0); }
  let p = (vec2f(px) + 0.5 - view.size.zw) / view.size.xy;
  let h = view.back * vec4f(p.x * 2.0 - 1.0, 1.0 - p.y * 2.0, z, 1.0);
  let n = textureLoad(normals, px, 0);
  return vec4f(fold(n.xyz), n.w, dot(h.xyz / h.w - view.eye.xyz, view.ahead.xyz));
}

struct Before { light: vec4f, frames: f32 }
// What the last frames found on the same surface; no frames where it was hidden.
// `beyond` is the distance from the surface to what it mirrors: that seems to lie
// behind it, and moves as a thing there would.
fn before(px: vec2i, g: vec4f, size: vec2i, beyond: f32) -> Before {
  var out: Before;
  let code = vec4u(round(textureLoad(flow, drawn(px), 0) * 255.0));
  let pair = vec2u(code.x + code.y * 256u, code.z + code.w * 256u);
  if (pair.x == 0u || pair.y == 0u || hop.w > 0.5) { return out; }
  var moved = (vec2f(pair) - 32768.0) / 32767.0;
  if (beyond > 0.0) {
    let here = point(drawn(px), g.w);
    let image = vec4f(here + normalize(here - view.eye.xyz) * beyond, 1.0);
    let a = view.previous * vec4f(here, 1.0);
    let b = view.previous * image;
    // The surface itself may move; the camera's part of it is replaced.
    if (a.w > 1e-5 && b.w > 1e-5) { moved += (a.xy / a.w - b.xy / b.w) * vec2f(0.5, -0.5); }
  }
  let p = vec2f(px) - moved * view.size.xy / view.tune.x;
  let corner = vec2i(floor(p));
  let f = fract(p);
  let n = spread(g.xy);
  let deep = dot(point(drawn(px), g.w) - view.eye_before.xyz, view.ahead_before.xyz);
  var sum = vec4f(0);
  var frames = 0.0;
  var total = 0.0;
  for (var i = 0; i < 4; i++) {
    let o = vec2i(i & 1, i >> 1u);
    let q = corner + o;
    if (any(q < vec2i(0)) || any(q >= size)) { continue; }
    let old = textureLoad(guide_before, q, 0);
    if (old.w <= 0.0 || abs(old.w - deep) > 0.06 * deep || dot(spread(old.xy), n) < 0.85) { continue; }
    let share = select(1.0 - f, f, o == vec2i(1));
    let w = share.x * share.y + 1e-4;
    sum += textureLoad(gathered, q, 0) * w;
    frames += textureLoad(other, q, 0).a * w;
    total += w;
  }
  if (total < 0.01) { return out; }
  out.light = sum / total;
  out.frames = frames / total;
  return out;
}
fn sharp_at(px: vec2i) -> vec4f {
  let c = textureLoad(fresh, px, 0);
  return vec4f(c.rgb, step(0.0, c.a));
}
struct Near { mean: vec4f, spread: vec4f }
// What the pixels around it found in this frame, on surfaces like this one.
fn nearby(px: vec2i, g: vec4f, size: vec2i, wide: i32) -> Near {
  let reach = abs(wide);
  let n = spread(g.xy);
  var sum = vec4f(0);
  var squares = vec4f(0);
  var total = 0.0;
  for (var y = -reach; y <= reach; y++) {
    for (var x = -reach; x <= reach; x++) {
      let q = px + vec2i(x, y);
      if (any(q < vec2i(0)) || any(q >= size)) { continue; }
      let h = textureLoad(guide, q, 0);
      if (h.w <= 0.0 || abs(h.w - g.w) > 0.1 * g.w || dot(spread(h.xy), n) < 0.8) { continue; }
      var c = textureLoad(fresh, q, 0);
      if (wide < 0) { c.a = step(0.0, c.a); }
      sum += c;
      squares += c * c;
      total += 1.0;
    }
  }
  let mean = sum / max(total, 1.0);
  return Near(mean, sqrt(max(squares / max(total, 1.0) - mean * mean, vec4f(0))));
}
// hop: most frames, how far from this frame's mean the past may be, in its
// spread, unused, 1 to forget. alpha of the result: frames so far.
@fragment fn fs_gather_around(@builtin(position) at: vec4f) -> @location(0) vec4f {
  let px = vec2i(at.xy);
  let g = textureLoad(guide, px, 0);
  if (g.w <= 0.0) { return vec4f(0); }
  let size = vec2i(textureDimensions(guide));
  let now = textureLoad(fresh, px, 0).rgb;
  let old = before(px, g, size, 0.0);
  let near = nearby(px, g, size, 3);
  let past = clamp(old.light.rgb, near.mean.rgb - near.spread.rgb * hop.y, near.mean.rgb + near.spread.rgb * hop.y);
  let frames = min(old.frames + 1.0, hop.x);
  return vec4f(mix(past, now, 1.0 / frames), frames);
}
// `other` holds the frames that fs_gather_around counted a frame ago.
@fragment fn fs_gather_ahead(@builtin(position) at: vec4f) -> @location(0) vec4f {
  let px = vec2i(at.xy);
  let g = textureLoad(guide, px, 0);
  if (g.w <= 0.0) { return vec4f(0); }
  let size = vec2i(textureDimensions(guide));
  let now = sharp_at(px);
  let calm = smoothstep(0.05, 0.35, g.z);
  let old = before(px, g, size, abs(textureLoad(fresh, px, 0).a) * (1.0 - calm));
  let under = before(px, g, size, 0.0);
  let near = nearby(px, g, size, -2);
  let width = vec4f(vec3f(hop.y), 0.6);
  let past = clamp(vec4f(old.light.rgb, under.light.a), near.mean - near.spread * width, near.mean + near.spread * width);
  let frames = min(vec4f(vec3f(old.frames), under.frames) + 1.0, vec4f(vec3f(hop.x), 16.0));
  return mix(past, now, 1.0 / frames);
}

const TENT = array<f32, 3>(0.375, 0.25, 0.0625);
fn alike(px: vec2i, g: vec4f, n: vec3f, here: vec3f, q: vec2i, h: vec4f, sharp: f32) -> f32 {
  if (h.w <= 0.0) { return 0.0; }
  let off_plane = abs(dot(point(drawn(q), h.w) - here, n));
  return pow(max(dot(spread(h.xy), n), 0.0), sharp) * exp(-off_plane / (0.01 * g.w + 1e-4));
}
// hop.x: distance of the taps.
@fragment fn fs_smooth_around(@builtin(position) at: vec4f) -> @location(0) vec4f {
  let px = vec2i(at.xy);
  let g = textureLoad(guide, px, 0);
  let mid = textureLoad(fresh, px, 0);
  if (g.w <= 0.0) { return mid; }
  let size = vec2i(textureDimensions(guide));
  let n = spread(g.xy);
  let here = point(drawn(px), g.w);
  // The longer it gathered, the more a difference means something.
  let mine = luma(mid.rgb);
  let loose = hop.y / sqrt(max(mid.a, 1.0));
  var sum = mid.rgb * TENT[0] * TENT[0];
  var total = TENT[0] * TENT[0];
  for (var y = -2; y <= 2; y++) {
    for (var x = -2; x <= 2; x++) {
      if (x == 0 && y == 0) { continue; }
      let q = px + vec2i(x, y) * i32(hop.x);
      if (any(q < vec2i(0)) || any(q >= size)) { continue; }
      let c = textureLoad(fresh, q, 0).rgb;
      let theirs = luma(c);
      let w = TENT[abs(x)] * TENT[abs(y)] * alike(px, g, n, here, q, textureLoad(guide, q, 0), 16.0)
        * exp(-abs(theirs - mine) / (loose * (theirs + mine) + 1e-4));
      sum += c * w;
      total += w;
    }
  }
  return vec4f(sum / total, mid.a);
}
@fragment fn fs_smooth_ahead(@builtin(position) at: vec4f) -> @location(0) vec4f {
  let px = vec2i(at.xy);
  let g = textureLoad(guide, px, 0);
  let mid = textureLoad(fresh, px, 0);
  if (g.w <= 0.0) { return mid; }
  let size = vec2i(textureDimensions(guide));
  let n = spread(g.xy);
  let here = point(drawn(px), g.w);
  // A mirror stays sharp.
  let blur = smoothstep(0.08, 0.3, g.z);
  let sharp = mix(256.0, 24.0, blur);
  let mine = luma(mid.rgb);
  var sum = mid * TENT[0] * TENT[0];
  var total = vec2f(TENT[0] * TENT[0]);
  for (var y = -2; y <= 2; y++) {
    for (var x = -2; x <= 2; x++) {
      if (x == 0 && y == 0) { continue; }
      let q = px + vec2i(x, y) * i32(hop.x);
      if (any(q < vec2i(0)) || any(q >= size)) { continue; }
      let c = textureLoad(fresh, q, 0);
      let h = textureLoad(guide, q, 0);
      let w = TENT[abs(x)] * TENT[abs(y)] * alike(px, g, n, here, q, h, sharp);
      let theirs = luma(c.rgb);
      let shine = w * blur * exp(-abs(h.z - g.z) * 20.0) * exp(-abs(theirs - mine) / (hop.y * (theirs + mine) + 1e-4));
      let shade = w * exp(-abs(c.a - mid.a) * 3.0);
      sum += vec4f(c.rgb * shine, c.a * shade);
      total += vec2f(shine, shade);
    }
  }
  return vec4f(sum.rgb / total.x, sum.a / total.y);
}

// The value for a pixel of the drawn picture, from the traced pixels around it
// that lie on the same surface.
fn filled(at: vec4f, from_image: texture_2d<f32>, z: f32, seen: vec4f) -> vec4f {
  let px = vec2i(at.xy);
  let scale = i32(view.tune.x);
  if (scale == 1) { return textureLoad(from_image, px, 0); }
  let p = (vec2f(px) + 0.5 - view.size.zw) / view.size.xy;
  let h = view.back * vec4f(p.x * 2.0 - 1.0, 1.0 - p.y * 2.0, z, 1.0);
  let here = h.xyz / h.w;
  let deep = dot(here - view.eye.xyz, view.ahead.xyz);
  let size = vec2i(textureDimensions(guide));
  let corner = px / scale;
  let f = vec2f(px - corner * scale) / f32(scale);
  let sharp = mix(64.0, 8.0, smoothstep(0.05, 0.3, seen.w));
  var sum = vec4f(0);
  var total = 0.0;
  for (var i = 0; i < 4; i++) {
    let o = vec2i(i & 1, i >> 1u);
    let q = min(corner + o, size - 1);
    let g = textureLoad(guide, q, 0);
    if (g.w <= 0.0) { continue; }
    let share = select(1.0 - f, f, o == vec2i(1)) + 0.02;
    let off_plane = abs(dot(point(drawn(q), g.w) - here, seen.xyz));
    let w = share.x * share.y * (pow(max(dot(spread(g.xy), seen.xyz), 0.0), sharp) * exp(-off_plane / (0.005 * deep + 1e-4)) + 1e-5);
    sum += textureLoad(from_image, q, 0) * w;
    total += w;
  }
  return sum / max(total, 1e-9);
}
@fragment fn fs_fill_around(@builtin(position) at: vec4f) -> @location(0) vec4f {
  let z = textureLoad(depth, vec2i(at.xy), 0);
  if (z >= 1.0 || view.more.z < 0.5) { return vec4f(0, 0, 0, -1); }
  return vec4f(max(filled(at, fresh, z, textureLoad(normals, vec2i(at.xy), 0)).rgb, vec3f(0)), 1);
}
// `other` holds the indirect light, which is what a rough surface mirrors.
@fragment fn fs_fill_ahead(@builtin(position) at: vec4f) -> @location(0) vec4f {
  let z = textureLoad(depth, vec2i(at.xy), 0);
  if (z >= 1.0) { return vec4f(-1); }
  let seen = textureLoad(normals, vec2i(at.xy), 0);
  let c = filled(at, fresh, z, seen);
  var light = vec3f(-1);
  if (view.more.y > 0.5) {
    light = c.rgb;
    let dull = smoothstep(view.tune.z - 0.15, view.tune.z - 0.01, seen.w);
    if (dull > 0.0) {
      var all = sky_light(seen.xyz, false);
      if (view.more.z > 0.5) { all = filled(at, other, z, seen).rgb; }
      light = mix(light, all, dull);
    }
    light = max(light, vec3f(0));
  }
  return vec4f(light, select(-1.0, clamp(c.a, 0.0, 1.0), view.more.x > 0.5));
}
