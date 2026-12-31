// Finding what a ray hits, on any card. rays_card.wgsl does the same with hardware
// for rays; TraceScene picks one of them.
struct Node { lo: vec3f, first: u32, hi: vec3f, count: u32 }
struct Tri { p: vec3f, n0: u32, u: vec3f, n1: u32, v: vec3f, n2: u32, uv: vec3u, tint: u32, alpha: vec3f, number: u32 }
struct Place { x: vec4f, y: vec4f, z: vec4f, root: u32, paint: u32, number: u32, spare: u32 }
@group(0) @binding(1) var<storage, read> nodes: array<Node>;
@group(0) @binding(2) var<storage, read> tris: array<Tri>;
@group(0) @binding(3) var<storage, read> places: array<Place>;

// Distance to a box, or FAR when it is missed or beyond `most`.
fn box_at(n: Node, o: vec3f, inv: vec3f, most: f32) -> f32 {
  let a = (n.lo - o) * inv;
  let b = (n.hi - o) * inv;
  let near = min(a, b);
  let far = max(a, b);
  let t0 = max(max(near.x, near.y), max(near.z, 0.0));
  let t1 = min(min(far.x, far.y), min(far.z, most));
  return select(FAR, t0, t0 <= t1 * 1.00000024);
}
struct Hit { t: f32, place: u32, tri: u32, at: vec2f }
fn safe_inverse(d: vec3f) -> vec3f {
  return 1.0 / select(d, vec3f(1e-20), abs(d) < vec3f(1e-20));
}

fn hit_shape(place: u32, o0: vec3f, d0: vec3f, any: bool, blend: bool, chance_seed: u32, best: ptr<function, Hit>) {
  let p = places[place];
  // The length of the direction is not made one, so distances stay those of the world.
  let o = vec3f(dot(p.x, vec4f(o0, 1)), dot(p.y, vec4f(o0, 1)), dot(p.z, vec4f(o0, 1)));
  let d = vec3f(dot(p.x.xyz, d0), dot(p.y.xyz, d0), dot(p.z.xyz, d0));
  let inv = safe_inverse(d);
  var stack: array<u32, 34>;
  var top = 0u;
  var at = p.root;
  loop {
    let n = nodes[at];
    if (n.count > 0u) {
      for (var i = n.first; i < n.first + n.count; i++) {
        let u = tris[i].u;
        let v = tris[i].v;
        let q = cross(d, v);
        let det = dot(u, q);
        if (det == 0.0) { continue; }
        let s = o - tris[i].p;
        let x = dot(s, q) / det;
        let r = cross(s, u);
        let y = dot(d, r) / det;
        let t = dot(v, r) / det;
        if (x >= 0.0 && y >= 0.0 && x + y <= 1.0 && t > 0.0 && t < (*best).t) {
          if view.sky[2].w>0.5 && !covered(place,i,vec2f(x,y),blend,chance_seed){continue;}
          *best = Hit(t, place, i, vec2f(x, y));
          if (any) { return; }
        }
      }
    } else {
      let l = at + 1u;
      let r = n.first;
      let tl = box_at(nodes[l], o, inv, (*best).t);
      let tr = box_at(nodes[r], o, inv, (*best).t);
      if (tl < FAR || tr < FAR) {
        if (tl < FAR && tr < FAR) {
          let left_first = tl <= tr;
          stack[top] = select(l, r, left_first);
          top++;
          at = select(r, l, left_first);
        } else {
          at = select(r, l, tl < FAR);
        }
        continue;
      }
    }
    if (top == 0u) { return; }
    top--;
    at = stack[top];
  }
}
// The nearest thing within `most`, or just whether there is `any`.
fn trace_mode(o: vec3f, d: vec3f, most: f32, any: bool, blend: bool, chance_seed: u32) -> Hit {
  var best = Hit(most, 0xffffffffu, 0u, vec2f(0));
  if (view.counts.x == 0u) { return best; }
  let inv = safe_inverse(d);
  var stack: array<u32, 34>;
  var top = 0u;
  var at = 0u;
  if (box_at(nodes[0], o, inv, most) == FAR) { return best; }
  loop {
    let n = nodes[at];
    if (n.count > 0u) {
      for (var i = n.first; i < n.first + n.count; i++) {
        hit_shape(i, o, d, any, blend, chance_seed, &best);
        if (any && best.place != 0xffffffffu) { return best; }
      }
    } else {
      let l = at + 1u;
      let r = n.first;
      let tl = box_at(nodes[l], o, inv, best.t);
      let tr = box_at(nodes[r], o, inv, best.t);
      if (tl < FAR || tr < FAR) {
        if (tl < FAR && tr < FAR) {
          let left_first = tl <= tr;
          stack[top] = select(l, r, left_first);
          top++;
          at = select(r, l, left_first);
        } else {
          at = select(r, l, tl < FAR);
        }
        continue;
      }
    }
    if (top == 0u) { break; }
    top--;
    at = stack[top];
  }
  return best;
}
// Binary visibility queries continue to ignore blended surfaces. Light paths
// may instead sample their alpha independently per canonical triangle.
fn trace(o: vec3f, d: vec3f, most: f32, any: bool) -> Hit {
  return trace_mode(o,d,most,any,false,0u);
}
fn trace_sampled(o: vec3f, d: vec3f, most: f32, chance_seed: u32) -> Hit {
  return trace_mode(o,d,most,false,true,chance_seed);
}
fn missed(h: Hit) -> bool { return h.place == 0xffffffffu; }
