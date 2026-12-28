# World-scale camera sweep

The unchanged `select_lod` entrypoint now computes projection and threshold
constants once per call, rather than evaluating tan(FOV/2) for multiple levels.
For a render loop, prepare `LodView.new(&config)` **once per camera** and call
`camera.select(&chain, distance, previous_level)` for each candidate. Give
each object its own prior level. Rebuild the view after changing viewport,
FOV or tier. Neither interface owns meshes or renders pixels.

A pinned Release Linux x86-64 comparison (Carrot 9a1bbdf13357 / LLVM 23.1.9)
ran the same deterministic, 65,536-object near/far sweep at varying FOVs.
All three paths matched every level, optional successor, projected-error bit
and fade bit: 4,784,128 selections, 414,865 active-level changes, 794,745
partial fades, digest `16739842574780021115` per process. Ground-truth path:
the pre-change selector at f9074e5; the historical adapter does not replace
any quantitative math.

| Selection time per 65,536 objects (ms) | p50 | p99 | p99.9 | Worst | Above 16.667 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Historical direct | 4.899 | 19.766 | 49.317 | 72.402 | 13 / 1,170 |
| Updated direct | 0.943 | 3.619 | 18.123 | 22.542 | 2 / 1,170 |
| One prepared view per camera | 0.894 | 3.221 | 31.438 | 43.026 | 5 / 1,170 |

Both new paths had lower process medians in **18/18** rounds. The
prepared/original paired median ratio was 0.217 (78.3% less), direct/original
0.240 (76.0% less). This shared host showed long outliers, including a worse
p99.9 for prepared versus updated direct. No tail-latency guarantee. Linux
reported the same maximum process RSS (14,942,208 B including launch and
buffers) for all three: **no memory saving claimed**. A separate native
allocation test proved zero requests across each 8,192-selection interval.
Never compare these CPU-only figures to an end-to-end rendering budget, a
GPU benchmark, or another machine.

[Raw times, per-process peak RSS, source/binary identity](linux-lod-sweep.json).
Eight warmup sweeps and 65 measured sweeps per fresh process; 18 rounds,
six permutations of the three configurations, pinned to one logical CPU.
The timed interval includes writing selections into a reused output buffer.
Digest and input construction are outside it.

```sh
tmp=$(mktemp -d)
base=f9074e5c1512d7066452d804f35d78b34549dcc8
git worktree add --detach "$tmp/old" "$base"
fixture=packages/streaming/bench/lod_sweep
mkdir -p "$tmp/old/$fixture/src"
cp "$fixture"/carrot.toml "$fixture"/carrot.lock "$tmp/old/$fixture/"
cp "$fixture"/src/main.ct "$tmp/old/$fixture/src/"
cp "$fixture"/historical_adapter.ct "$tmp/old/$fixture/src/adapter.ct"
carrot build "$tmp/old/$fixture" --release --locked -j1 -o "$tmp/original"
carrot build "$fixture" --release --locked -j1 -o "$tmp/after"
python3 packages/streaming/bench/compare_lod.py --before "$tmp/original" --after "$tmp/after" \
  --before-rev "$base" --after-rev "$(git rev-parse HEAD)" --cpu 8 --rounds 18 --out "$tmp/result.json"
```

Set `--cpu` to an available logical CPU on your own host. This does not cover
GPU dither/crossfade, generating meshes or impostors, HLOD trees, animation,
physics, AI, audio, mobile thermal limits or full cell-crossing frame time.
