// Pictures, text, particles and glows of the 2D pane as free quads.
struct Corner { place: vec4f, tint: vec4f, more: vec4f }
@group(0) @binding(0) var<storage, read> corners: array<Corner>;
@group(0) @binding(1) var picture: texture_2d<f32>;
@group(0) @binding(2) var filtering: sampler;
struct Out {
  @builtin(position) position: vec4f,
  @location(0) uv: vec2f,
  @location(1) tint: vec4f,
  @location(2) glow: f32,
}
@vertex fn vs(@builtin(vertex_index) v: u32) -> Out {
  let c = corners[v];
  var o: Out;
  o.position = vec4f(c.place.xy, 0.0, 1.0);
  o.uv = c.place.zw;
  o.tint = c.tint;
  o.glow = c.more.x;
  return o;
}
@fragment fn fs(i: Out) -> @location(0) vec4f {
  let sampled = textureSampleLevel(picture, filtering, i.uv, 0.0);
  // A glow adds light and covers nothing: no alpha in the blended colour.
  let away = clamp(1.0 - length(i.uv * 2.0 - vec2f(1.0)), 0.0, 1.0);
  // Strong lights fill out instead of washing their own colour away.
  let reach = 1.0 - exp(-0.55 * i.tint.a * away * away * (3.0 - 2.0 * away));
  let light = vec4f(i.tint.rgb * reach, 0.0);
  let alpha = sampled.a * i.tint.a;
  let shown = vec4f(sampled.rgb * i.tint.rgb * alpha, alpha);
  return select(shown, light, i.glow > 0.5);
}
