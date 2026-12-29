// Chooses the clusters of all standing meshes for one camera, and writes the
// numbers of their corners. `choose.ct` says the same for the processor.
//
// open -> start -> (turn -> walk) for each row of the tree -> turn -> pick, up
// to four times with a coarser wish each time while something did not fit,
// then close -> share -> write.
struct View {
    planes: array<vec4f, 6>,
    eye: vec3f, focal: f32,
    wished: f32, flat_view: u32, shadows: u32, objects: u32,
    groups_at: u32, clusters_at: u32, queue_most: u32, picked_most: u32,
    triangles_most: u32, nearest: f32, spare2: u32, spare3: u32,
};
struct Object {
    // Rows of the matrix into the world.
    rows: array<vec4f, 3>,
    // The most a length grows, the root's node, whether cones stay cones.
    scale: f32, root: u32, even: u32, spare: u32,
};
@group(0) @binding(0) var<uniform> view: View;
@group(0) @binding(1) var<storage, read> tree: array<vec4u>;
@group(0) @binding(2) var<storage, read> objects: array<Object>;
// For each page its place in the pool.
@group(0) @binding(3) var<storage, read> places: array<u32>;
// Pairs of an object and a node or cluster: two queues, then what was picked.
@group(0) @binding(4) var<storage, read_write> work: array<vec2u>;
@group(0) @binding(5) var<storage, read_write> counts: array<atomic<u32>>;
@group(0) @binding(6) var<storage, read_write> args: array<u32>;
@group(0) @binding(7) var<storage, read_write> draws: array<u32>;
@group(0) @binding(8) var<storage, read> pool: array<u32>;
@group(0) @binding(9) var<storage, read_write> indices: array<u32>;
// 0 accepted pixels, 1 whether all fits, 2 the length of the queue, 3 which
// half it is in, 4 tries, 5 the factor that is kept between frames, 6 picked,
// 7 triangles, 8 tries in this frame that did not fit.
@group(0) @binding(10) var<storage, read_write> state: array<u32>;

const NONE = 0xffffffffu;
const HIDDEN = 0.25;
const PAGE_WORDS = 32760u;
const PAGE_CORNERS = 2730u;
// Numbers in `counts`; then for each draw its triangles and where they go.
const NEXT = 0u;
const PICKED = 1u;
const TRIANGLES = 2u;
const GIVEN = 3u;
const FULL = 4u;
const DRAWS = 8u;
// Rows of `args`.
const START = 0u;
const WALK = 4u;
const PICK = 8u;
const WRITE = 12u;

fn ball_of(o: Object, b: vec4f) -> vec4f {
    let p = vec4f(b.xyz, 1.0);
    return vec4f(dot(o.rows[0], p), dot(o.rows[1], p), dot(o.rows[2], p), b.w * o.scale);
}
fn shows(ball: vec4f) -> bool {
    for (var i = 0u; i < 6u; i++) {
        if dot(view.planes[i].xyz, ball.xyz) + view.planes[i].w < -ball.w { return false; }
    }
    return true;
}
// What is out of sight only casts shadows, and may be coarser. A ball around
// others is in sight when they are, so this too only grows towards the roots.
fn pixels(ball: vec4f, away: f32) -> f32 {
    let size = away * view.focal * select(HIDDEN, 1.0, shows(ball));
    if view.flat_view == 1u { return size; }
    return size / max(distance(ball.xyz, view.eye) - ball.w, view.nearest);
}
fn accepted() -> f32 { return bitcast<f32>(state[0]); }
// Good enough to leave out what went into it, or not there.
fn enough(o: Object, group: u32) -> bool {
    let a = tree[view.groups_at + group * 2u];
    let b = tree[view.groups_at + group * 2u + 1u];
    if places[b.w] == NONE { return true; }
    return pixels(ball_of(o, bitcast<vec4f>(a)), bitcast<f32>(b.x) * o.scale) <= accepted();
}
fn row(at: u32, x: u32) {
    args[at] = x;
    args[at + 1u] = 1u;
    args[at + 2u] = 1u;
}

@compute @workgroup_size(1)
fn open() {
    let tried = state[4];
    if tried == 0u {
        var ease = bitcast<f32>(state[5]);
        if !(ease >= 1.0) { ease = 1.0; }
        state[5] = bitcast<u32>(ease);
        // Asked for the finest, it gives in only when that did not fit.
        let first = select(select(view.wished, 0.5 * ease, ease > 1.0), view.wished * ease, view.wished > 0.0);
        state[0] = bitcast<u32>(first);
        state[1] = 0u;
        state[8] = 0u;
    } else if state[1] == 0u {
        if atomicLoad(&counts[FULL]) == 0u && atomicLoad(&counts[TRIANGLES]) <= view.triangles_most {
            state[1] = 1u;
        } else {
            // The next frames start with this at once.
            let ease = bitcast<f32>(state[5]) * 2.0;
            state[5] = bitcast<u32>(ease);
            state[8] += 1u;
            // The last try takes the roots alone, which always fit.
            state[0] = bitcast<u32>(select(max(view.wished, 0.5) * ease, 1e20, tried >= 3u));
        }
    }
    state[4] = tried + 1u;
    let go = state[1] == 0u;
    if go {
        for (var i = 0u; i < DRAWS; i++) { atomicStore(&counts[i], 0u); }
        state[3] = 1u;
    }
    row(START, select(0u, (view.objects + 31u) / 32u, go));
}
@compute @workgroup_size(32)
fn start(@builtin(global_invocation_id) id: vec3u) {
    if id.x >= view.objects { return; }
    atomicStore(&counts[DRAWS + id.x * 4u], 0u);
    atomicStore(&counts[DRAWS + id.x * 4u + 2u], 0u);
    if objects[id.x].root == NONE { return; }
    let at = atomicAdd(&counts[NEXT], 1u);
    if at < view.queue_most { work[at] = vec2u(id.x, objects[id.x].root); } else { atomicStore(&counts[FULL], 1u); }
}
// What was written becomes what is read.
@compute @workgroup_size(1)
fn turn() {
    let n = select(min(atomicLoad(&counts[NEXT]), view.queue_most), 0u, state[1] == 1u);
    state[2] = n;
    state[3] = 1u - state[3];
    atomicStore(&counts[NEXT], 0u);
    row(WALK, (n + 31u) / 32u);
    row(PICK, (n + 63u) / 64u);
}
fn push(o: u32, first: u32, count: u32) {
    let at = atomicAdd(&counts[NEXT], count);
    if at + count > view.queue_most {
        atomicStore(&counts[FULL], 1u);
        return;
    }
    let base = (1u - state[3]) * view.queue_most + at;
    for (var i = 0u; i < count; i++) { work[base + i] = vec2u(o, first + i); }
}
// A queue holds nodes, then groups (with the top bit), then clusters (with the
// one below it). Trees of different heights mix.
const GROUP = 0x80000000u;
const CLUSTER = 0x40000000u;
@compute @workgroup_size(32)
fn walk(@builtin(global_invocation_id) id: vec3u) {
    if id.x >= state[2] { return; }
    let e = work[state[3] * view.queue_most + id.x];
    let o = objects[e.x];
    if (e.y & CLUSTER) != 0u {
        push(e.x, e.y, 1u);
        return;
    }
    let is_group = (e.y & GROUP) != 0u;
    let at = select(e.y * 2u, view.groups_at + (e.y & 0x3fffffffu) * 2u, is_group);
    let b = tree[at + 1u];
    let ball = ball_of(o, bitcast<vec4f>(tree[at]));
    if pixels(ball, bitcast<f32>(b.x) * o.scale) <= accepted() { return; }
    if view.shadows == 0u && !shows(ball) { return; }
    if is_group {
        if places[b.w] != NONE { push(e.x, b.y | CLUSTER, b.z); }
    } else {
        // The first of its children says what they are.
        push(e.x, b.y, b.z);
    }
}
fn take(draw: u32, cluster: u32, triangles: u32) {
    let at = atomicAdd(&counts[PICKED], 1u);
    if at >= view.picked_most {
        atomicStore(&counts[FULL], 1u);
        return;
    }
    work[2u * view.queue_most + at] = vec2u(draw, cluster);
    atomicAdd(&counts[DRAWS + draw * 2u], triangles);
    atomicAdd(&counts[TRIANGLES], triangles);
}
@compute @workgroup_size(64)
fn pick(@builtin(global_invocation_id) id: vec3u) {
    if id.x >= state[2] { return; }
    let e = work[state[3] * view.queue_most + id.x];
    let cluster = e.y & 0x3fffffffu;
    let o = objects[e.x];
    let at = view.clusters_at + cluster * 3u;
    let c = tree[at + 2u];
    if c.x != NONE && !enough(o, c.x) { return; }
    let triangles = c.w >> 16u;
    if view.shadows == 1u { take(e.x * 2u + 1u, cluster, triangles); }
    let ball = ball_of(o, bitcast<vec4f>(tree[at]));
    if !shows(ball) { return; }
    let cone = bitcast<vec4f>(tree[at + 1u]);
    if o.even == 1u && view.flat_view == 0u && cone.w < 1.0 {
        let axis = vec3f(dot(o.rows[0].xyz, cone.xyz), dot(o.rows[1].xyz, cone.xyz), dot(o.rows[2].xyz, cone.xyz));
        let to = ball.xyz - view.eye;
        if dot(normalize(axis), to) >= cone.w * length(to) + ball.w { return; }
    }
    take(e.x * 2u, cluster, triangles);
}
@compute @workgroup_size(1)
fn close() {
    let n = min(atomicLoad(&counts[PICKED]), view.picked_most);
    state[6] = n;
    state[7] = atomicLoad(&counts[TRIANGLES]);
    row(WRITE, n);
    // With room to spare, slowly back to what was wished.
    if state[8] == 0u && n < view.picked_most / 5u * 4u && state[7] < view.triangles_most / 5u * 4u {
        state[5] = bitcast<u32>(max(bitcast<f32>(state[5]) * 0.97, 1.0));
    }
    state[4] = 0u;
}
@compute @workgroup_size(32)
fn share(@builtin(global_invocation_id) id: vec3u) {
    if id.x >= view.objects * 2u { return; }
    let n = atomicLoad(&counts[DRAWS + id.x * 2u]);
    let first = atomicAdd(&counts[GIVEN], n);
    atomicStore(&counts[DRAWS + id.x * 2u + 1u], first);
    draws[id.x * 5u] = n * 3u;
    draws[id.x * 5u + 1u] = 1u;
    draws[id.x * 5u + 2u] = first * 3u;
    draws[id.x * 5u + 3u] = 0u;
    draws[id.x * 5u + 4u] = 0u;
}
var<workgroup> to: u32;
@compute @workgroup_size(64)
fn write(@builtin(workgroup_id) id: vec3u, @builtin(local_invocation_index) lane: u32) {
    let e = work[2u * view.queue_most + id.x];
    let c = tree[view.clusters_at + e.y * 3u + 2u];
    let place = places[tree[view.groups_at + c.y * 2u + 1u].w];
    let count = c.w >> 16u;
    if lane == 0u { to = atomicAdd(&counts[DRAWS + e.x * 2u + 1u], count); }
    workgroupBarrier();
    let corner = place * PAGE_CORNERS + c.z;
    for (var t = lane; t < count; t += 64u) {
        let ids = pool[place * PAGE_WORDS + PAGE_WORDS - 1u - (c.w & 0xffffu) - t];
        let at = (to + t) * 3u;
        indices[at] = corner + (ids & 1023u);
        indices[at + 1u] = corner + ((ids >> 10u) & 1023u);
        indices[at + 2u] = corner + ((ids >> 20u) & 1023u);
    }
}
