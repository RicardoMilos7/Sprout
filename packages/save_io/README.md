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

Reads are bounded to 8 MiB, require a regular file, and never write. On writes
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
