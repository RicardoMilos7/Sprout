# Carrot friction log

Record each forced clone, workaround, unexpected `unsafe`, poor diagnostic or performance gap, with the compiler pin and a reproducible example. Distinguish intended language behavior from defects; file confirmed defects upstream rather than patching the compiler here.

- **Mobile GPU packaging/presentation:** at `831b822`, pinned-provider commands for the three mobile targets fail before any application builds. See [carrot#2116](https://github.com/RicardoMilos7/carrot/issues/2116), including exact reproductions. Browser work can continue without changing Carrot.

- **Browser native-ish interop:** WB2/WB6 deliberately reject foreign C objects on `wasm32-browser`; [carrot#2117](https://github.com/RicardoMilos7/carrot/issues/2117) requests a restricted compatible Wasm ABI. No host dynamic libraries or undefined imports should be admitted.
- **Module-level atomics:** Carrot globals are process-lifetime by spec GL5; static `AtomicI32.new` cells are not dropped during a dynamic image unload. A real reload experiment saw ~156 KiB gradual growth over 1,000 cycles; switch script state to an explicitly owned POD ABI allocation with lifetime under the host and rerun. This is friction, not a confirmed compiler defect.
