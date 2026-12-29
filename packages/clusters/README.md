# sprout_clusters

Meshes with more triangles than a card can draw or hold, for scenes that `sprout_render3d`
draws. The graphics card chooses, for every part of every mesh, the coarsest version that nobody
can tell from the finest.

## Design note

Swapping whole meshes pops, and a long wall is either too fine at its far end or too coarse at
its near one. So a mesh is cut into clusters, and each cluster is chosen for itself.

**Building** happens once, on the processor, and its result is kept in files.

1. Split the mesh into clusters of at most 128 triangles that lie together.
2. Put up to eight neighbouring clusters into a group. Simplify the group as one piece to half its
   triangles, without touching the corners it shares with other groups. Split the result
   into clusters again.
3. Repeat with the new clusters until nothing gets simpler. The last ones are the roots.

Simplifying moves an edge's end onto its other end, so every corner left is one of the original
ones, with its normal and its place in the picture. After each group the distance between the old and
the new surface is measured, both ways. Where a lost corner's normal or colour differs from what is there now, a
part of the triangle's size counts as well, or a painted plane would become two triangles. The error of a
group is the largest of these plus the largest error of what went into it, so errors only grow towards the
roots.

**Choosing.** The error of a group, seen from the camera, is its error divided by the distance to
a sphere around it. The sphere holds the spheres of all groups below, so this grows towards the
roots as well. A cluster is drawn when the group it was put into looks too coarse, and the group it
was made from does not. All clusters of a group see the same two numbers, so they are swapped
together. Their shared corners were locked, so no gap can open, without looking at neighbours.

**On the graphics card**, compute shaders walk a tree over all groups, one level at a time. A branch
is left when even its worst group is fine enough, or when it is out of sight. Clusters that
are out of sight or turned away are dropped. What remains is written as a list of indices into
ordinary vertices, and drawn with one indirect call for each thing. The renderer draws it like any
other mesh, with its materials, lights, shadows and motion. Mesh shaders are not needed, and Carrot's
`gpu` has none.

**Streaming.** The clusters of whole groups lie in pages of 128 kB. A fixed number of pages is on
the card. The tree and the spheres (48 bytes for a cluster) always are. The processor walks the same
tree to see which pages are needed, and asks `sprout_asset_stream` for them, the worst missing error
first. A group whose page is missing counts as fine enough, so its coarser version is drawn. This
stays free of gaps as long as a page is only there together with those of the coarser groups
above it: they are loaded before it and dropped after it. Pages with the roots always stay.

**Limits for a frame** are fixed: clusters and triangles that can be chosen, pages on the card, pages
that arrive in a frame. When a scene needs more, the accepted error goes up, not the time: the card tries
again at once with twice the error, up to four times, and the last try takes the roots, which always fit. Later
frames start from there and come back slowly. What is out of sight only casts shadows, and may be four times
more off.

**Without it.** A card without indirect first instances or storage buffers, a browser or a phone draws
ordinary meshes: the builder also gives whole versions of the mesh, cut from the same tree at fixed
errors, as a chain for `MeshLod`. They pop where clusters do not, and use the renderer everywhere.

**Not chosen**

- *Mesh shaders:* not in WebGPU, and not needed for clusters of this size.
- *Drawing small triangles in a compute shader:* it needs 64-bit atomics for depth and picture, and
  gives up the renderer's materials.
- *New corners from the simplifier* (where the error would be least): normals, colours and places in
  the picture would have to be invented at every seam.
- *Asking the card which pages it missed:* reading back waits a frame or two, or stalls. The tree is
  small enough to be walked twice.

**What must hold**, and is checked in [`games/clusters-demo`](../../games/clusters-demo/README.md): the
same picture as the finest mesh within the accepted error along paths close by, far away and
fast; no hole where the finest mesh has none, also while pages come and go; measured triangles,
memory and times under several budgets; the same choice on the card as on the processor.

## Use

Build once, for instance when a game's content is made:

```carrot
let soup = Soup.new(corners, indices).unwrap()   // twelve numbers for each corner
let tree = build(&soup).unwrap()
save(&tree, "content/rock")?
```

`corners` has the renderer's layout: place, u, normal, v, colour. Then in the game:

```carrot
renderer.enable_cuts(&device)?                   // needs indirect_first_instance
let mut field = ClusterField.new(&device, ClusterLimits.default())?
let mut stream = ClusterStream.new()?
let rock = stream.add(&mut field, Shared.new(load("content/rock")?))?
let (id, mesh) = field.place(rock, world, one_sided: true)?
let mesh = renderer.add_mesh(mesh)?              // one mesh for each place

// In each frame, before shadows and picture:
let sight = Sight.new(&camera, height, accepted: 1.0).unwrap()
stream.update(&mut field, &sight, standing)?     // never waits for the disk
field.choose(&device, &sight)?
```

Then `mesh` goes into a `DrawInstance` with the same `world`, like any other. Where
`ClusterField.supported` says no, `ClusterTree.whole` cuts ordinary meshes for `MeshLod`.

- One material for each mesh. Blended materials and `prepare_gpu` do not take these meshes.
- They cannot be bent by joints: clusters are chosen from fixed spheres.
- `ForwardRenderer.update_local_shadows` keeps the shadows of a lamp until something moves, so they keep the
  detail of that moment.
- Builds 519,168 triangles in 6 s on one core of a Ryzen 7 5800X3D.
- Compared with the finest mesh in [`games/clusters-demo`](../../games/clusters-demo/README.md).
