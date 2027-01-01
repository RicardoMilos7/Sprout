# sprout_save_io

Native disk adapter for [Sprout player saves and settings](../game/#player-saves-are-not-reload-snapshots).
The portable ECS does not import files, environment variables, or this package.
Studio/CLI game-library hosts already provide this adapter. In a linked game:

```carrot
use sprout_game.App
use sprout_save_io.DiskSlots

fn app(): App {
    let mut app = App.new()
    app.slot_store("org.example.orchard", DiskSlots.new("org.example.orchard"))
    // Register the game's components/resources and their persistence rules here.
    app
}
```

Progress uses the OS **data** directory; settings use its **config** directory.
`appdirs` resolves XDG/HOME on Linux, Application Support on macOS, and
local/roaming AppData on Windows. The fixed area prefix prevents a slot named
`con` from becoming a Windows device path. No missing root falls back to the
current directory. Android/iOS applications must use `DiskSlots.in_folders(data,
config)` with absolute private paths supplied by their native host. A browser
doesn't have a native data folder; install a host-backed `SlotStore`.

Ordinary JSON slot and settings reads are bounded to 8 MiB, require a regular file, and never write.
The reader refuses final-component links and checks the size on the opened file, not just
a pathname that can be replaced during a read. On writes
the official `appdirs.save_atomic` exclusively creates a sibling temporary file,
syncs its contents, closes it and replaces the final file in one operation. An
interrupted writer before replacement cannot truncate the last complete slot;
abandoned siblings are never read as slots. Concurrent writers are last-complete-
write-wins, not merged. The POSIX adapter also syncs the containing directory
after a successful replacement and distinguishes a post-replace sync failure
from a failure before publication. Newly created folder ancestry, Windows power
loss, disk corruption, or hardware which ignores flushes have no broader guarantee.
Use app-owned folders, not paths controlled by other local users.

For web games, see the [browser SlotStore and fresh-instance test](../../spikes/save-web/).

## Campaign saves

Native player and script hosts use `DiskSlots` for file names, menu operations,
and verified loads. A save copies the kept values and the entity ids out of the
world when it is asked for, and one stage-owned background writer turns the
copies into the campaign, compresses it and publishes a complete file
atomically. A tick without a save pays nothing for saves. A value is copied
field by field; a type with a saved field that does not implement `Clone` is
written out as the save is asked for, which takes about a hundred times as long,
so give the types inside large kept components and resources `: Clone`. Unlike old JSON
saves, campaign limits are chosen by the game and hard-capped at 256 MiB of
uncompressed content and 1,000,000 live rows. Unchanged custom stores can
continue to read/write the plain text form. `SlotPack` also reads the original
8 MiB JSON format for migrations.

The slot catalog reads only the bounded `SPS2` prefix/index or the bounded
first-line index of a pretty JSON campaign, not its entity payload. It includes
the exact file size, publication timestamp, up to 16 game-supplied values and
an optional 64×64 RGBA8 thumbnail. Legacy files are listed with size and file
date; their complete payload is checked only when loading. A corrupted index
is listed with an error so a menu can distinguish damage from a missing save.
A valid index is not proof of an intact entire campaign. Transport checkpoints
with an unspecified publication date use the native file's date; if an atomic
replacement races a listing, the index, size and date are read from the same
opened predecessor or replacement. In-place changes detected during catalog
reading are flagged for refresh.

`commands.save_readable("debug")` explicitly requests human-readable JSON;
`commands.save_readable_with_notes("winter-debug", notes)` keeps the same
menu preview as the default compressed save. Both execute on the native
background worker. The byte limit includes the pretty text and metadata.
Readable JSON can be substantially larger than its compressed equivalent,
so it is opt-in. The original compact readable and legacy JSON formats also
load. Checksums cover the canonical campaign and menu index, not whitespace;
do not change saved values manually without recomputing the checksums.

Modded ordinary progress retains its existing `sprout-mods-v1` wrapper:
the catalog checks the bounded receipt line (maximum 32 KiB) and a bounded
legacy JSON prefix, without allocating or decoding the saved world. A catalog
row is not proof that the save's payload or mod contents are valid. The
running host checks the active mod identities, versions and content before
applying it. Native campaign archives retain the same receipts inside their
checksum-covered payload.

Renaming never replaces an existing slot. Windows, Linux/Android, and
macOS/iOS use their atomic no-replace operations; if a filesystem does not
support the primitive, the request fails and leaves the original and
destination intact. A check followed by a replacing rename or a link followed
by unlink is not an atomic substitute. A list/rename/delete/load request is
available to ordinary game systems using the typed slot menu replies.


The native executable exercises a real Stage, its background writer, a fresh
Stage load and every entity, parent, typed relationship, clock and random
state in the saved campaign:

```sh
carrot run packages/save_io --example campaign --release --locked --offline -j1 -- 300000
```

`submit_ns` is the request on the game's thread: copying and queuing.
`publish_ns` is elapsed through worker completion, not a held frame.
`reload_verify_ns` includes rebuilding the Stage and verifying all 300,000 rows.
[`busy_world`](examples/busy_world.ct) measures the ticks of a world in which
all 300,000 rows change in every tick:

```sh
carrot run packages/save_io --example busy_world --release --locked --offline -j1
```

On the [reference PC](../../docs/reference-hardware.md) (January 1, 2027, Carrot
`ad09f0d535b6`, a browser and a music player also running): the request to save
took **2.1 ms** with every row changed since the last one and 2.6 ms in
`campaign`; a tick took 1.26 ms with saves enabled and 1.27 ms without; the worst
tick while the file was written was **2.7 ms**; publication took 0.63 s and a
fresh load with the full check 1.2 s. The file is 3,880,236 bytes.

### Save-menu and readable-format gate

Run `carrot test packages/save_io --locked --offline -j1`. On native Linux
x86-64 at exact Carrot `21d84931de7f`, the complete suite passed **7/7**.
A real game Stage requested compact and readable background saves, then used
its own SlotMenu replies to inspect the publication date, actual size, title
values and chosen RGBA thumbnail. It renamed the readable slot, denied a
second request targeting the occupied name, restored it, deleted it and
loaded the original v1 JSON save. A 4 MiB deliberately invalid sparse body
still exposed its bounded readable index; the loader rejected the oversized
body and the catalog reported a damaged index. Two actual native moves racing
for one empty destination produced exactly one winner, retaining the losing
source and winning contents. These are native filesystem and Stage receipts,
not reference-PC latency, Android/iOS device, or power-loss certification.

At Carrot `46770beb526b`, a complete linked native test dispatcher was
built with `carrot test packages/save_io --list -j1`; all **11/11** test
blocks then passed individually on Linux x86-64 in empty temporary working
directories, without skipped or soft-failed tests. In addition to the earlier
campaign/menu cases, this includes a descriptor preview surviving an atomic
pathname move, bounded malformed legacy prefixes, a real mod folder's legacy
progress catalog, and actual `Commands.save_slot` / `load_slot` campaign
roundtrips with mounted content. Missing and changed mod contents left the
target Stage unchanged; restoring the exact physical mod bytes restored its
saved resource. The native tests do not establish device or power-loss
certification.
