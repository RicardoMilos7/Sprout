// Finding what a ray hits with the graphics card's own hardware for rays. It
// offers what rays.wgsl does, and TraceScene picks one of them.
struct Tri { p: vec3f, n0: u32, u: vec3f, n1: u32, v: vec3f, n2: u32, uv: vec3u, tint: u32 }
// `root` is the first triangle here.
struct Place { x: vec4f, y: vec4f, z: vec4f, root: u32, paint: u32, number: u32, spare: u32 }
@group(0) @binding(1) var things: acceleration_structure;
@group(0) @binding(2) var<storage, read> tris: array<Tri>;
@group(0) @binding(3) var<storage, read> places: array<Place>;

struct Hit { t: f32, place: u32, tri: u32, at: vec2f }

// The nearest thing within `most`, or just whether there is `any`.
fn trace(o: vec3f, d: vec3f, most: f32, any: bool) -> Hit {
  let nothing = Hit(most, 0xffffffffu, 0u, vec2f(0));
  if (view.counts.x == 0u || !(most > 0.0)) { return nothing; }
  var search: ray_query;
  // 1: everything is opaque, 4: the first hit will do.
  rayQueryInitialize(&search, things, RayDesc(select(1u, 5u, any), 0xffu, 0.0, most, o, d));
  while (rayQueryProceed(&search)) {}
  let h = rayQueryGetCommittedIntersection(&search);
  if (h.kind == RAY_QUERY_INTERSECTION_NONE) { return nothing; }
  let place = h.instance_custom_data;
  return Hit(h.t, place, places[place].root + h.primitive_index, h.barycentrics);
}
fn missed(h: Hit) -> bool { return h.place == 0xffffffffu; }
