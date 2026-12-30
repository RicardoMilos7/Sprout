# A game's interface: as data, or drawn in its library

A game is a library that is swapped while it runs. Its interface can cross to the
host in two ways:

- **data**: the game makes a tree of plain values, only changes cross, and the host
  has the Radish tree.
- **drawn**: Radish runs in the game's library, and its draw list and the tree for
  screen readers cross.

```sh
carrot test spikes/game-screens
carrot build spikes/game-screens --release -o screens && ./screens
python spikes/game-screens/reload.py
```

One screen of 2,001 elements, 200 rows of ten, in a scroll area of 1280 × 720. Ryzen 7
5800X3D with Windows 11, release build, 2026-12-30. Microseconds a frame, median and 95 %:

| Way | Rows changed | Game | Host | Bytes |
| --- | --- | --- | --- | --- |
| data | 0 | 98 (108) | 0 (1) | 2 |
| drawn | 0 | 0 (0) | 0 (0) | 0 |
| data | 1 | 105 (140) | 1702 (2215) | 27 |
| drawn | 1 | 3468 (3895) | 0 (0) | 68,043 |
| data | 20 | 124 (155) | 7224 (8330) | 539 |
| drawn | 20 | 8716 (9632) | 0 (0) | 68,043 |
| data | 200 | 262 (316) | 7802 (8778) | 5,779 |
| drawn | 200 | 9655 (10501) | 0 (0) | 68,043 |

Opening the screen sends 128,514 bytes once as data. `data` makes the whole view
again in every frame and compares it, which is why it costs 98 µs when nothing
changed. `drawn` is told which rows changed. The time to draw the list is the same
for both and not in the table; nor are the pictures of letters, which `drawn` would
have to send as well.

| Library of a tiny game (debug) | First build | After an edit | Size |
| --- | --- | --- | --- |
| data | 5.3 s | 4.0 s | 11.0 MB |
| drawn | 7.6 s | 6.2 s | 15.5 MB |

After a reload the host still has the scroll position in `data`, because its tree
stays; the second test shows it. In `drawn` the tree goes with the library, and
focus, scroll positions and typed text would have to be saved and put back.

The choice and what follows from it: [docs/game-screens.md](../../docs/game-screens.md).
