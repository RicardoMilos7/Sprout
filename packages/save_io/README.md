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

Ordinary JSON slot and settings reads are bounded to 8 MiB, require a regular file, and never write. On writes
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
and verified loads. One stage-owned background writer keeps the immutable
page snapshot, compresses pages independently and publishes a complete file
atomically. The frame retains only immutable page references; a dirty page is
copied before a previously submitted save can see any change. Unlike old JSON
saves, campaign limits are chosen by the game and hard-capped at 256 MiB of
uncompressed content and 1,000,000 live rows. Unchanged custom stores can
continue to read/write the plain text form. `SlotPack` also reads the original
8 MiB JSON format for migrations.

The slot catalog reads only the bounded `SPS2` prefix and index, not entity
pages. It includes file size, timestamp, game-supplied values and an optional
small RGBA8 thumbnail. Legacy files are listed with size and file date. Renaming never
replaces an existing slot. Where no-replace atomic rename is unavailable, the
adapter uses link-and-unlink. A stop in that fallback can keep both complete
names. An invalid header
is listed with an error so the user can distinguish damage from a missing save.

The native executable exercises a real Stage, its background writer, a fresh
Stage load and every entity, parent, typed relationship, clock and random
state in the saved campaign:

```sh
carrot run packages/save_io --example campaign --release --locked --offline -j1 -- 300000
```

Reported `dirty_submit_ns` includes refreshing the changed page and queuing a
write. `publish_ns` is elapsed through worker completion, not a held frame.
`reload_verify_ns` includes rebuilding the Stage and verifying all 300,000 rows.
Measure on your own reference PC before claiming a frame-budget guarantee.

On Linux x86-64, a Release run pinned to Carrot `21d84931de7f` verified a
3,880,236-byte archive with trace digest `2076524115594857955`. The slowest of
nine clean freezes was **14.742 µs**, dirty-page refresh and enqueue took
**868.777 µs**, worker publication completed after **717.869 ms**, and a fresh
load with the full oracle took **2.308 s**. These measurements do not certify
16 ms on other hardware or on frames that replace every campaign page.
