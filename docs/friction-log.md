# Carrot friction log

Record each forced clone, workaround, unexpected `unsafe`, poor diagnostic or performance gap, with the compiler pin and a reproducible example. Distinguish intended language behavior from defects; file confirmed defects upstream rather than patching the compiler here.

- **Mobile GPU packaging/presentation:** at `831b822`, pinned-provider commands for the three mobile targets fail before any application builds. See [carrot#2116](https://github.com/RicardoMilos7/carrot/issues/2116), including exact reproductions. Browser work can continue without changing Carrot.
