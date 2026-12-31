# DirectX shader compiler and shader-cache qualification (#185)

Windows releases can optionally carry a matching, application-local DXC
compiler and validator, rather than relying on a player's developer SDK.
Sprout's desktop device setup checks **both** `dxcompiler.dll` and `dxil.dll`
beside the running executable and sets the provider's absolute
`CARROT_DXC_PATH` before creating an instance. An explicit `WGPU_DXC_PATH` or
`CARROT_DXC_PATH` override wins. No current-directory search, global PATH
modification, registry change or installer download is performed by a game.
If the pair is not present the pinned Carrot provider retains its normal
DXC/FXC discovery and fallback.

## Publisher-reviewed packaging

The package pin is [DXC v1.8.2505.1](https://github.com/microsoft/DirectXShaderCompiler/releases/tag/v1.8.2505.1),
whose official GitHub release digest is SHA-256
`9ad895a6b039e3a8f8c22a1009f866800b840a74b50db9218d13319e215ea8a4`
for the 26,505,604-byte Windows archive. The pin contains separate x64/arm64
hashes and sizes for the compiler and validator and all three notices. The
preparation tool extracts only those five files, refusing mismatches,
partial directories and wrong architectures. No DLL is executed. Do not
check the downloaded binaries into this source repository.

**Binary distribution terms are distinct from Sprout's MIT license.**
The official archive has `LICENSE-MS.txt`, `LICENSE-LLVM.txt` and
`LICENSE-MIT.txt`. The Microsoft binary terms limit distribution to code
permitted for redistribution and place further conditions on publishers,
distributors and end users; carrying notices alone is not a clearance.
A publisher must review those terms and establish that the specific files
may be redistributed with its application, including appropriate downstream
terms, before explicitly opting in. Do not copy arbitrary Windows SDK DLLs.
Nothing here accepts the binary terms or authorizes redistribution on the
publisher's behalf. Studio's optional installer displays the original
Microsoft terms; the game ZIP includes all three notices, and its publisher
is responsible for the applicable end-user agreement. Unattended installs
or unsigned rehearsals do not establish end-user assent.

After that review, prepare a directory on the build machine. The tool can
also consume an already downloaded archive with `--archive FILE.zip`:

```powershell
python packaging/studio/dxc.py dxc-ready --arch x64
carrot run packages/export --example check_dxc --locked --release -- dxc-ready x64
```

For a reviewed Windows export, explicitly opt in for that build:

```powershell
$env:SPROUT_DXC_REDIST_DIR = (Resolve-Path dxc-ready).Path
sprout export desktop --project-root games/atlas-demo --output atlas-dxc.zip --json
python packaging/studio/dxc.py atlas-dxc.zip --verify-game --arch x64
Remove-Item Env:SPROUT_DXC_REDIST_DIR
```

Without that variable, exporters do not redistribute DXC even if installed
or found in any developer SDK. A bad opt-in directory produces an actionable
`export_dxc` error, not a silently incomplete ZIP. The archive has both DLLs
beside the game EXE and all three original notices under `licenses/DXC-*`,
with exact verified content also recorded in `sprout-export.json`.
Mac/Linux/browser/mobile exports are unaffected. A native ARM64 Windows
export can opt into an arm64-prepared package; the official Studio installer
currently targets Windows x64 only.

For a Studio SDK candidate, the reviewed build publisher may pass the same
explicit directory through `SPROUT_DXC_REDIST_DIR` to
`packaging/studio/build.py`, or `--dxc-redist` to `stage.py` when staging
individual build products. The verified pair and all three notices enter
`programs/` and the notice inventory includes the original bytes. The
normal protected release build, signing and redistribution review still
apply. No automatic download/redistribution in release CI is enabled by
this change.

## Clean Windows qualification (not performed on this Linux host)

1. On a PC with no developer tools, confirm neither override nor an existing
   DXC on PATH or the Windows SDK is selecting a compiler for you. Use the same
   real Dx12 GPU/driver, resolution, settings and build for both lanes. Copy
   the exported app locally; maintain an otherwise identical app without its
   two DXC DLLs as the baseline. Verify shader quality and output in both.
2. In Studio, from independent process starts, run
   `sprout-studio.exe --project games/atlas-demo --profile-3d-startup`.
   Record the `FIRST_3D_ADAPTER` and timing output. Compare the fenced first 3D
   result and existing warm return-to-tab metric, not just worker-launch time.
3. For exported Atlas, from independent starts run its actual executable
   with `--frames 2 --picture atlas.png`. The test path prints a
   `START_PICTURE` receipt including completed first-render elapsed time,
   actual backend, adapter/software status, device ray-query feature, and
   actual main-view traversal (`2d`, `raster`, `shader-bvh`, `ray-query`) with
   placed ray instances. If the initial picture is 2D and a 3D view is
   subsequently shown, it prints the first actual 3D picture too. The clock
   includes game open and device creation and fences first submission, not
   display scanout. Use an authored 3D scene with traced light enabled and
   eligible geometry to prove `ray-query`, nonzero `ray_places`, a hardware
   Dx12 adapter and correct pictured output; feature support alone is not
   proof that the game used traced hardware light. Repeat each lane at least
   five times with paired starts and preserve exact driver/build/settings.

Native pipeline persistence is **not** claimed. The exact Carrot pin has
only a `WGPUNativeFeature_PipelineCache` binding (Vulkan support, DX12/Metal
unimplemented), no safe cache import/export/descriptor API or provider cache
implementation. Cached shader source is not equivalent to compiled native
pipelines. The missing API, actual DX12 cache backend and compatibility
invalidation/benchmark requirements are tracked in
[Carrot #2289](https://github.com/RicardoMilos7/carrot/issues/2289).

## Validation obtained so far

On Linux x64, the real official archive matched the published SHA-256. The
preparation tool and a native isolated Carrot harness using the exporter's
actual validator verified both complete architectures, totaling 19,347,371
bytes (x64) and 24,395,227 bytes (arm64), notices included. The two DLLs of
each architecture's static PE import tables reference standard Windows
system/UCRT modules, not a developer Visual C++ private runtime DLL.
Python synthetic tests exercise exact member extraction, tamper/refusal,
wrong architecture, missing notices, export ZIP member checks and notice
inventory; Carrot native tests cover pin parsing, modified or missing
files, and snapshot bytes surviving changes after validation. Windows
runtime/installer, clean PC hardware DX12, comparative first-picture
numbers and native disk cache remain unqualified. Source checks are not a
claim about Windows execution.
