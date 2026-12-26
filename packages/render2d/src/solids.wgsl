// Retained, premultiplied RGBA rectangular instances. Separate streams mean
// changing only a tint does not rewrite a rectangle or reproject a camera.
@group(0) @binding(0) var<storage, read> bounds: array<vec4f>;
@group(0) @binding(1) var<storage, read> colors: array<u32>;
struct Out { @builtin(position) position: vec4f, @location(0) tint: vec4f }
@vertex fn vs(@builtin(vertex_index) v: u32, @builtin(instance_index) i: u32) -> Out {
  let corners = array<vec2f,6>(vec2f(0,0),vec2f(1,0),vec2f(0,1),vec2f(0,1),vec2f(1,0),vec2f(1,1));
  let r = bounds[i]; let c = colors[i]; let a = f32(c & 255u)/255.0;
  var o: Out; o.position=vec4f(r.xy + corners[v]*r.zw,0.0,1.0);
  o.tint=vec4f(vec3f(f32(c>>24u),f32((c>>16u)&255u),f32((c>>8u)&255u))*a/255.0,a); return o;
}
@fragment fn fs(i:Out)->@location(0) vec4f { return i.tint; }
