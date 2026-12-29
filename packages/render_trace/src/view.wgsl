// The camera, the sky and small sums that every pass shares.
const PI = 3.14159265359;
const FAR = 1e30;
struct View {
  clip: mat4x4f,
  previous: mat4x4f,
  back: mat4x4f,
  eye: vec4f,
  // zenith and strength, horizon and glow of the sun, ground, direction to the sun.
  sky: array<vec4f, 4>,
  // places, lights, frame, most bounces
  counts: vec4u,
  // width and height of the picture, shift of the frame in its pixels
  size: vec4f,
  // each pass has its own meaning for these
  tune: vec4f,
  more: vec4f,
  // The way the camera looks, and where it was and looked a frame ago.
  ahead: vec4f,
  eye_before: vec4f,
  ahead_before: vec4f,
}
@group(0) @binding(0) var<uniform> view: View;

@vertex fn vs(@builtin(vertex_index) i: u32) -> @builtin(position) vec4f {
  return vec4f(array<vec2f, 3>(vec2f(-1, -1), vec2f(3, -1), vec2f(-1, 3))[i], 0, 1);
}

fn unfold(code: u32) -> vec3f {
  let e = unpack2x16snorm(code);
  var n = vec3f(e, 1.0 - abs(e.x) - abs(e.y));
  let t = max(-n.z, 0.0);
  n.x += select(t, -t, n.x >= 0.0);
  n.y += select(t, -t, n.y >= 0.0);
  return normalize(n);
}

fn sky_light(n: vec3f, sun: bool) -> vec3f {
  let blend = sqrt(clamp(abs(n.y), 0.0, 1.0));
  let sky = mix(view.sky[1].xyz, select(view.sky[2].xyz, view.sky[0].xyz, n.y >= 0.0), blend);
  var glow = 0.0;
  if (sun) {
    let d = max(dot(n, normalize(view.sky[3].xyz)), 0.0);
    if (d > 0.0) { glow = pow(d, 64.0) * view.sky[1].w; }
  }
  return max(sky * view.sky[0].w + vec3f(glow), vec3f(0));
}
