// Turned and scaled pictures whose texels stay sharp.
struct Sprite { place: vec4f, turn: vec4f, part: vec4f, tint: vec4f }
@group(0) @binding(0) var<storage, read> sprites: array<Sprite>;
@group(0) @binding(1) var picture: texture_2d<f32>;
struct Out {
  @builtin(position) position: vec4f,
  @location(0) @interpolate(linear) at: vec2f,
  @location(1) @interpolate(flat) which: u32,
}
fn corner(v: u32, which: u32, grow: f32) -> Out {
  let s = sprites[which];
  let unit = array<vec2f, 6>(vec2f(-.5, -.5), vec2f(.5, -.5), vec2f(.5, .5), vec2f(-.5, -.5), vec2f(.5, .5), vec2f(-.5, .5))[v];
  let at = unit * (s.place.zw + vec2f(2.0 * grow));
  let there = s.place.xy + vec2f(at.x * s.turn.x - at.y * s.turn.y, at.x * s.turn.y + at.y * s.turn.x);
  var o: Out;
  // turn.zw is one over the size of the target.
  o.position = vec4f(there.x * s.turn.z * 2.0 - 1.0, 1.0 - there.y * s.turn.w * 2.0, 0.0, 1.0);
  o.at = at;
  o.which = which;
  return o;
}
@vertex fn vs(@builtin(vertex_index) v: u32, @builtin(instance_index) i: u32) -> Out { return corner(v, i, 0.0); }
// One more pixel around, for those that are covered in part.
@vertex fn vs_wide(@builtin(vertex_index) v: u32, @builtin(instance_index) i: u32) -> Out { return corner(v, i, 1.0); }

fn texel(s: Sprite, spot: vec2i) -> vec4f {
  let c = textureLoad(picture, clamp(spot, vec2i(s.part.xy), vec2i(s.part.zw) - vec2i(1)), 0) * s.tint;
  return vec4f(c.rgb * c.a, c.a);
}
fn spot_of(s: Sprite, at: vec2f) -> vec2f {
  return s.part.xy + (at / s.place.zw + vec2f(0.5)) * (s.part.zw - s.part.xy);
}
@fragment fn fs(i: Out) -> @location(0) vec4f {
  let s = sprites[i.which];
  return texel(s, vec2i(floor(spot_of(s, i.at))));
}
// Alpha chooses samples here and nothing is blended: whole colours.
@fragment fn fs_cover(i: Out) -> @location(0) vec4f {
  let s = sprites[i.which];
  let c = texel(s, vec2i(floor(spot_of(s, i.at))));
  return vec4f(c.rgb / max(c.a, 1.0 / 255.0), c.a);
}
// The part of a pixel that the picture covers, times the mean of the texels in
// it. Exact where the picture is not turned.
@fragment fn fs_exact(i: Out) -> @location(0) vec4f {
  let s = sprites[i.which];
  // How much of the picture's own axes one pixel spans.
  let wide = abs(s.turn.x) + abs(s.turn.y);
  let half = s.place.zw * 0.5;
  let low = max(i.at - vec2f(wide * 0.5), -half);
  let high = min(i.at + vec2f(wide * 0.5), half);
  let seen = max(high - low, vec2f(0.0)) / wide;
  if (seen.x * seen.y <= 0.0) { discard; }
  let a = spot_of(s, low);
  let b = spot_of(s, high);
  // A picture shrunk to less than an eighth is only sampled.
  let first = floor(a);
  let step = max(vec2f(1.0), ceil((b - first) / 8.0));
  var sum = vec4f(0.0);
  var weight = 0.0;
  for (var y = first.y; y < b.y; y += step.y) {
    let h = min(y + step.y, b.y) - max(y, a.y);
    for (var x = first.x; x < b.x; x += step.x) {
      let w = (min(x + step.x, b.x) - max(x, a.x)) * h;
      sum += texel(s, vec2i(vec2f(x, y) + floor(step * 0.5))) * w;
      weight += w;
    }
  }
  return sum / max(weight, 1e-9) * seen.x * seen.y;
}
