# sprout_window

A desktop host shared by games and renderer clients, independent of Radish and the editor. It owns one GPU device and a separate OS window, presentation surface and retained render target per `window.WindowId`. Window IDs belong to one event loop, not other desktop hosts or saved scenes.

## Render a frame

```carrot
use gpu.{Device, GpuError, Texture}
use sprout_window.{DesktopWindows, FrameOutcome}
use window.{WindowConfig, WindowEvent}

fn teal(device: &mut Device, target: &Texture): Result<(), GpuError> {
    let pass = device.command_encoder()?.begin_render(target, 0x265445ff)?
    device.queue()?.submit(pass.end()?.finish()?)
}

fn main(): Result<()> {
    let mut windows = DesktopWindows.open()?
    let id = windows.create(WindowConfig.new("Sprout", 800.0, 480.0))?
    while windows.exists(id) {
        for event in windows.poll()?.iter() {
            if event.window_id == id && event.event == WindowEvent.CloseRequested {
                windows.close(id)?
            }
        }
        if windows.exists(id) {
            let frame = windows.draw(id, teal)?
            if frame == FrameOutcome.NeedsRecovery {
                windows.recover(id)?
            }
            let _ = windows.wait(16)
        }
    }
    Result.Ok(())
}
```

The device can time its work and follow rays with hardware where the card offers that; `usual_device()` opens the same one without a window. Build device resources once with `windows.device()`. The draw callback receives a short-lived borrow of the shared device and that window's correct-sized color target. It submits its own GPU work; the host then presents without CPU readback. `poll()` returns original `window.TargetedEvent`s so input routing retains window ID, event order and signed coordinates.

**Size and state.** `resize` requests a physical pixel size; `metrics` reports what the OS actually granted. When the OS reports a window hidden/minimized or its drawable has zero size, the host suspends it once rather than allocating a 1×1 surface. Wayland cannot report every externally minimized state; honor the presenter’s occluded/timeout outcomes too. Wayland waits for its first configure/redraw. A timeout or occlusion is a frame outcome, not a spin loop. `wait(ms)` clamps to 0–250 ms; callers choose their own scheduler. `request_minimize` and `request_restore` ask the window manager; acceptance is not guaranteed (in particular, Wayland restore is normally a compositor action).

**Pace and native calls.** `set_display_sync(id, false)` presents without waiting for the display, where the surface supports it, and returns whether the request was met. `native()` lends the event loop for what the host does not wrap: title, icon, cursor, fullscreen, always on top.

**Loss and shutdown.** The Carrot presenter retries an outdated/lost swapchain once. If it reports an error, the host surfaces the error, marks that window lost, and reports `NeedsRecovery` on subsequent draws. A caller may explicitly retry `recover(id)` or close the window; there are no unbounded retries. Recovery drops the *old* target and surface before creating a replacement for the same OS handle. A failed recovery remains retryable. Device-wide failure is not misreported as a repaired window; the application can tear down/reopen the entire desktop host. Closing a window drops its GPU handles first and never tears down sibling windows or their device.

## Native smoke and test evidence

The [two-window verifier](../../games/window-demo/src/main.ct) physically creates and presents two windows, asks for a real resize, hides/restores one while the other presents, explicitly recreates its surface, closes it and presents the survivor again. Each event wait has an eight-second deadline; the process prints `PASS` only after all steps. Explicit recovery exercises the actual recreation path, not physical GPU removal.

1. Use the repository’s pinned Carrot checkout/toolchain. Build its graphics library, which needs Cargo:
   ```sh
   export CARROT_WGPU_LIBRARY="$(python3 "$CARROT_SRC/packages/gpu/tools/provider.py" "$HOME/.cache/sprout-wgpu")"
   ```
   In PowerShell: `$env:CARROT_WGPU_LIBRARY = python "$env:CARROT_SRC/packages/gpu/tools/provider.py" "$env:LOCALAPPDATA/Sprout/wgpu"`.
2. Run `carrot test packages/window --lib --locked` and `carrot build games/window-demo --locked --release -o window-demo` from the workspace. On a real desktop, run one of `./window-demo x11`, `./window-demo wayland`, `./window-demo cocoa` (Apple Silicon), or `.\window-demo.exe win32`. Manual additional checks: use the window manager’s **minimize** action, restore, drag between DPI scales, and close either window.
3. For an automated Linux display smoke, use Xvfb with a private Xauthority and local Vulkan provider (e.g. Mesa lavapipe): `timeout 90s xvfb-run -a -s '-screen 0 1280x720x24 -nolisten tcp' ./window-demo x11`. The existing viewport CI job runs this command. A software GPU / virtual display does **not** establish monitor frame rate.

| Target | Observed on the pinned checkout |
|---|---|
| Linux x86-64 | Complete native Debug/Release executable linked. Lifecycle and explicit headless-rejection tests run. Starting without DISPLAY returned nonzero with the X11 error, as required. The local sandbox blocked Xvfb's Unix listeners even on the approved retry; live presentation and minimization require CI or a real session. |
| Windows x64 and ARM64 | Application type-checks and emits COFF objects. No Windows SDK/link or Win32 session on this Linux host. Run the native smoke separately. |
| Apple Silicon macOS | Application type-checks and emits an ARM64 Mach-O object. No macOS SDK, AppKit session or Metal device here. Intel macOS is not an engine target. |

Do not treat an object file, a timeout, a present counter from another program, or a headless target as a real native pass.
