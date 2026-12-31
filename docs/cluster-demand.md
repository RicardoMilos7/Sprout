# Cluster page selection (#183)

The streamer now builds immutable envelopes of the fine pages' groups in
the cluster tree once. The always-resident root pages do not compete for
streaming capacity. Each frame seeds the exact priority table using the
object with the largest conservative projected error, then prunes another
object or subtree if its highest possible error cannot beat that seed's
lowest competing page priority. Exact old node/group visibility predicates
and prioritization are retained for candidates. Bounds ignore the hidden
discount, pad floating-point transforms and near-side cancellation, and
fall back to the original traversal for unsupported scale bounds. The
existing dependency propagation and resident page budget remain unchanged.

```sh
carrot test packages/clusters --locked --release -j1 -v \
  "page demand skipping" "moving camera page-demand cost" --include-ignored
```

Pinned compiler 21d84931de7f/LLVM 23.1.9, Linux x86_64, exact native Release.
The equivalence test compared every competing page priority bit-for-bit
across 26 moving views, 130 varied/nonuniformly scaled objects, six error
budgets (including finest) and a deliberately invalid scale bound.
The 1,000-object prototype uses 12,096 triangles and seven disk pages per
mesh, 1080p camera, 31 measured moving frames after four warm-up frames:
original page aggregation median 0.422 ms / max 0.442 ms; pruned median
0.089 ms / max 0.104 ms (78.8% lower median). Every frame produced identical
competing priorities (checksum 228921850948). Strict cluster lint and source
check passed. These are CPU priority selection only, not disk/GPU uploads,
and not the 519k-triangle default rock demo or the specified reference PC.
The larger default rock, visual LOD transitions, import-time normal-map
relief, and the Studio cluster authoring path still need qualification/work.
