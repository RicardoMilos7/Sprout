# Pea Steps

An original side-view platformer. The authored course is an ordinary, bounded
tile map: `P` spawns the player, `#` becomes solid static ledges, `C` is a seed,
`G` is the exit, `.` is air. Collect both seeds and reach the flag. Coordinates
in the file run downward; the runtime uses metres with +Y up. Adjacent solid
tiles in a row become one physics shape to prevent phantom catches at seams.

The course [source](src/art/pea-steps.course) and [credit/ID sidecar](src/art/pea-steps.course.sproutmeta)
are embedded and loaded through `sprout_assets`. No downloaded art, font or audio is needed.

The initial checkpoint checks the map, not a playable or physics-backed window.
