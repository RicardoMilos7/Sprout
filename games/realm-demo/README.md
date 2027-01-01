# Ledger of the Realm

10,000 provinces with twelve columns, 240 realms that serve each other, and a new day each
second. Open this folder in Sprout Studio and press **Play**.

- **Provinces** is one table: click a title to sort, Shift and click to sort by several columns,
  search, make a column wider at its edge, and hide some under **Columns**. Select with a click,
  Shift and Ctrl, and the line above says what they have together. **Recruit** changes a row.
- **Who rules whom** is a tree. Choose a realm, and the list beside it has its provinces.
- **Chronicle** has 5,000 deeds as text with icons, colours and links, in five languages. A link
  looks up its province. The names of the guests are full of markup signs, and stay as they are.
  On Windows, Japanese commas and full stops sit too high for now (carrot#2350).
- The note at the lower right is [a file](screens/notice.screen.json), and
  [text.markup.json](screens/text.markup.json) names the icons and styles.
- **Tooltips** explain names, realms, gold, the titles of columns and the links of the chronicle.
  Wait until the edge is blue, or press T, and go on to the words inside. **Who rules whom** has
  the settings for them.
- **Armies** (R) is a window. Drag regiments between the camp and the army, one or several; a ninth is
  refused. Drag a province from the ledger to its page **Orders**. Right click a province or a
  regiment for its menu, and **Disband** asks first. The window is where you left it the next time.
- **Keys** (K) changes the keys, and says when one does two things.
- Every day changes 400 provinces. The selection and the place in the table stay.

```sh
carrot test games/realm-demo
carrot run games/realm-demo --example day_speed --release
carrot run packages/player --example text_speed --release
```

[realm.ct](src/realm.ct) has the tables, [chronicle.ct](src/chronicle.ct) the texts, [advice.ct](src/advice.ct) the tooltips, and
[council.ct](src/council.ct) the windows, menus and keys. See [the guide](../../docs/game-screens.md#tables-lists-and-trees).

## Live-reload restore benchmark (#195)

```sh
carrot run games/realm-demo --example reload_boundary --release --offline -j1
```

This executes the actual Realm stage, advances 22 frames to materialize
its 10,000 provinces, and sends a 7,792,338-byte Restore request to a
fresh guest through the game's C boundary. Every restored Save reply
must exactly match the original 7,792,326 bytes. The first restore in each
process is a warm-up (its parity is still asserted).

On Linux x86-64 Release, compiler `46770beb526b` (LLVM 23.1.9), two
alternating ABBA groups of the frozen before/after executables gave 16
measured restores per variant. The compatible-record single-pass parser
reduced the median from **168.159 ms to 141.941 ms (15.6%)**. The
[raw trials](benchmarks/reload-boundary-linux.json) include every measured
sample, baseline revision, integrated candidate patch, and conditions.
Reproduce by applying that patch to the baseline revision, building both
with the same pin and profile, then running the two example binaries in
`ABBA ABBA` order (the example reports four measurements per execution).
These are in-process, shared-cloud guest restore measurements, without
dynamic library loading, a compiler invocation, or rendering; they do not
establish the full edit-to-first-frame latency or reference-PC goal.

The native type-change/default migration regressions and subsequent
projection/parallel-row optimizations have separate focused checks; until
those are run, their source checks are not a native acceptance receipt:

```sh
carrot test packages/game --filter 'resource migration' --filter 'reload borrows reordered fields' --filter 'bulk save component projection preserves inspector part order' --filter 'parallel row publication resolves live archetypes' --offline -j1
carrot run packages/game --example ordinary_resources --release --offline -j1
carrot run packages/game --example field_lookup --release --offline -j1
carrot run packages/game --example save_projection --release --offline -j1
```
