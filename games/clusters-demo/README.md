# Clusters, compared with the finest mesh

Draws 96 rocks of 519,168 triangles each, almost 50 million together, along three camera paths. The
graphics card chooses the detail of every part of every rock ([how](../../packages/clusters/README.md)), and
only the pages it needs are read from the disk. Each picture is compared with one that has every
triangle.

![The reference, clusters with 300 pages and with 64 pages, on the three paths](results/paths.png)

From left to right: the reference, 300 pages, 64 pages. From top to bottom: close, far, fast.

```sh
carrot run games/clusters-demo --release --locked                       # quality, 960x540
carrot run games/clusters-demo --release --locked -- --cost --size 1920x1080
carrot run games/clusters-demo --release --locked -- --pages 64 --accepted 2 --images pictures
carrot run games/clusters-demo --release --locked -- --check --side 28 --rocks 48 --size 160x90 --software
```

The first run builds the rock (6 s) and keeps it in `target/clusters-demo`; `--folder` takes another
place.

## The paths

Each has 120 frames, at 60 frames a second, and is the same every time.

- `close`: once around a rock, two hand's breadths from its surface.
- `far`: from between the rocks away to where a rock is some pixels high.
- `fast`: between the rocks at 30 metres a second, while looking around.

## Results

On a Radeon RX 7800 XT with Direct3D 12, with sun shadows in two cascades. A picture may be one
pixel off. At most 60,000 clusters and 6 million triangles can be chosen for a frame, for the picture and
the shadows together. When that is not enough, more pixels are accepted, 2.1 at most here.

| | dB, mean (worst) | Pixels off, most (median) | Holes | Triangles | GPU ms (95 %) | CPU ms | MB |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **close** | | | | | | | |
| every triangle | 40.3 (34.8) | 0.00 (0.00) | 0 | 22.5 M | 30.3 (36.3) | 0.2 | 71 |
| whole meshes of 5 sizes | 40.2 (34.6) | 0.00 (0.00) | 0 | 16.8 M | 28.4 (33.7) | 0.2 | 124 |
| clusters, 300 pages | 34.8 (25.0) | 0.91 (0.00) | 1 | 5.1 M | 3.3 (3.9) | 1.7 | 109 |
| clusters, 128 pages | 29.0 (23.1) | 1.73 (0.09) | 2 | 5.0 M | 3.7 (9.0) | 2.2 | 87 |
| clusters, 64 pages | 22.7 (20.4) | 2.74 (0.32) | 4 | 4.8 M | 3.6 (4.2) | 2.1 | 79 |
| **far** | | | | | | | |
| every triangle | 21.7 (17.0) | 0.00 (0.00) | 0 | 48.2 M | 36.3 (41.4) | 0.2 | 71 |
| whole meshes of 5 sizes | 22.0 (17.7) | 0.14 (0.02) | 0 | 12.2 M | 9.3 (26.2) | 0.2 | 124 |
| clusters, 300 pages | 20.0 (17.4) | 0.65 (0.07) | 2 | 3.5 M | 2.2 (3.0) | 1.3 | 109 |
| clusters, 128 pages | 20.1 (17.3) | 0.62 (0.06) | 2 | 3.5 M | 2.2 (3.4) | 1.3 | 87 |
| clusters, 64 pages | 20.0 (17.4) | 0.82 (0.07) | 2 | 3.6 M | 2.1 (3.4) | 1.2 | 79 |
| **fast** | | | | | | | |
| every triangle | 30.4 (24.8) | 0.00 (0.00) | 0 | 21.7 M | 30.0 (38.0) | 0.2 | 71 |
| whole meshes of 5 sizes | 30.2 (24.6) | 0.00 (0.00) | 0 | 12.5 M | 26.9 (32.5) | 0.2 | 124 |
| clusters, 300 pages | 25.9 (21.2) | 0.49 (0.06) | 0 | 4.1 M | 2.9 (3.3) | 1.5 | 109 |
| clusters, 128 pages | 23.4 (21.2) | 1.87 (0.12) | 0 | 3.9 M | 3.4 (4.2) | 2.0 | 87 |
| clusters, 64 pages | 21.7 (20.2) | 2.05 (0.30) | 2 | 3.9 M | 3.1 (3.9) | 1.9 | 79 |

- **dB** at 960×540, over 12 frames of a path, against the mean of 16 pictures of the finest mesh,
  each shifted by a part of a pixel. The finest mesh does not reach it either: most of its
  triangles are smaller than a pixel, and sparkle.
- **Pixels off**: how far 1,500 corners of the finest mesh are from what was drawn, on the
  nearest rock in three frames.
- **Holes**: pixels in those 12 frames that show the background between two that show rock, where the finest
  mesh shows rock all around. They are notches in outlines, not cracks: every surface is closed,
  as `--check` finds.
- **Triangles** in a frame, for the whole meshes and "every triangle" without the shadows, for clusters with
  them.
- **GPU ms** and **CPU ms** at 1920×1080, for the whole frame.
- **MB**: corners and indices on the card. For clusters 8, 16 or 37 MB are pages, 69 MB is room for
  the chosen indices, which more kinds of meshes would share.

What this says:

- Clusters with 300 pages take **2.2 to 3.3 ms** where every triangle takes 30 to 36 ms, and whole meshes of five sizes 9 to
  28 ms. These have to draw all of a rock in full when its near side needs it.
- They are not free of loss. On the `far` path they are 1.6 dB below the finest mesh, on the others 4 to
  6 dB: a surface that is right to a pixel still has other normals between its corners, and these rocks are
  nothing but fine relief. A normal map would bring that back. `--accepted 0.5` asks for more.
- With 64 pages, a fifth of the mesh, the near rock is visibly coarser, and still closed.
- The processor needs 1.2 to 2.2 ms to see which pages are wanted, for 96 rocks. That grows with their number.

All numbers are in [results/rx7800xt.json](results/rx7800xt.json).

## What `--check` looks at

On any card, also without one, as for every change of the engine:

- the card chooses exactly the clusters that the processor would, on all paths, with all pages and with a
  few;
- what stands for every rock is a closed surface, also with pages missing;
- the surface is within the accepted pixels;
- with too little room more pixels are accepted, and nothing is left out;
- with no error accepted, the picture is that of the finest mesh;
- a rock can move, be stretched and mirrored, and go;
- a page whose file was changed is refused, and coarser clusters close its place;
- whole meshes work where clusters cannot be chosen.

It was run with Direct3D 12 on the Radeon and on Windows' software driver, and with Vulkan on llvmpipe. Browsers
and phones were not tried: they draw whole meshes.
