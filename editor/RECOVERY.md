# Recovering scenes and unsaved code

The editor has a durable **autosave sidecar**, distinct from `scene.sprout.json`
and the dock layout. Open a project normally, edit it and continue working; an
owner-thread `FrozenScene` captures the submitted revision, then a background
worker encodes and persists it. The canonical authored scene changes only
when the user explicitly saves.

## Recovery on startup

A complete pending recovery displays its timestamp, exact editor revision,
and one of three states:

- `SameBase`: the saved scene has the exact fingerprint the autosave was based
  on, including an absent scene in a new starter project.
- `SavedSceneChanged`: another save or external edit changed the saved file.
  The unsaved scene can still be explicitly restored into a dirty editor,
  without replacing that file; the user should review the difference.
- `AlreadySaved`: the current saved file already contains the same snapshot.
  No restoration is necessary.

Restore is explicit. It opens the recovered scene as **dirty** with the
recorded revision and a fresh undo journal; undo history itself is not in the
scene snapshot. Recovery remains available if the editor crashes again before
a successful explicit save. Dismiss retires only the candidate presented to
the user, not a later replacement or the saved file. A stale selection or
changed base prompts another inspection. Undoing all the way back to the clean
saved revision also retires older autosaves belonging to this editing session;
a delayed clean event cannot discard newer dirty or foreign drafts.

## Public service API

`sprout_editor.ProjectRecovery` is cloneable and its small submission state is
shared between the owner and background workers. In a native app:

1. `ProjectRecovery.open(root)` and `inspect()` locate a candidate without
   creating or modifying files. Keep the service for the editor session.
2. After a dirty revision changes, debounce/coalesce submissions;
   `prepare_frozen(&model, timestamp_ms)` returns an owned optional
   `RecoveryWrite`. Send it to the worker, call `publish()` there, and inspect
   its `RecoveryReceipt` (`Published`, `Superseded`, or `AlreadySaved`).
3. For an explicit Restore, invoke `prepare_restore(&candidate)` on the
   worker. The `RecoveryRestore` payload is cloneable, but `.take()` can
   deliver its owned `EditorModel` only once. If a local dismissal or newer
   journal mutation intervened, the stale delivery returns `None`.
4. For an explicit Dismiss, pass the exact captured candidate to `dismiss`
   on a worker; on failure, leave the original journal available.
5. Capture a `save_mark(model.version())` alongside the ordinary frozen save
   request. After successfully publishing the authored file, compute
   `recovery_digest(saved_snapshot)` from the exact published bytes. Invoke
   `acknowledge_saved(mark, digest)` on a worker clone; a newer dirty autosave
   is preserved and rebased against the acknowledged saved bytes.
6. On dirty→clean (undo to a saved state), capture a mark and call
   `retire_clean(mark)` on a worker. It compares the exact saved baseline;
   no canonical write is needed, including a new project with no saved file.

`Busy` means a concurrent writer holds the advisory lock. Retry or coalesce
that operation in the background rather than abandoning unsaved work.
Other I/O, corruption, and changed-receipt errors should be shown to the user.
Normal opening does not delete a damaged sidecar; preserve it for inspection
or manual recovery.

## On-disk contract and limits

The fixed `.sprout-recovery.json` file is a versioned envelope with the session
UUID, monotonic submission counter (separate from undo-revisitable editor
revision), timestamp, baseline and snapshot SHA-256 digests, and an integrity
receipt covering metadata and payload. The strict decoder rejects unknown
fields, invalid IDs/counters, invalid UTF-8/scene schema, checksum mismatches
and oversized records. Scene payloads obey the shared command layer's byte
limit; the encoded envelope is bounded before reading as well as publishing.
The paired `.sprout-recovery.lock` is a short-lived cross-process advisory
lock. A retired record is a small atomic tombstone so previously queued
workers cannot recreate a deliberately dismissed or saved draft. Both local
state files are ignored by Git. Never remove the lock while a writer is
active, and do not treat recovery as a project version-control substitute.

Each publication is a temporary file in the project directory, content-synced,
closed, and atomically replaced through `tempfile.persist_closed`. A process
crash leaves an old or complete new record, never a partial envelope. Portable
Carrot does not expose a parent-directory fsync for this operation, so this
is not an additional power-loss guarantee beyond the filesystem's atomic
rename behavior. The regular-file/canonical-path guard rejects fixed paths
resolved elsewhere; this cooperative local-project protocol is not a sandbox
against hostile processes modifying filesystem names concurrently. No network
or telemetry is involved.

## Verification

```sh
carrot check editor --tests --locked
carrot lint editor --deny-warnings
carrot test editor --locked
carrot test editor --locked --release
```

The tests exercise actual project directories and files, worker-thread frozen
serialization and restoration, restart, reversed autosave callbacks, undo,
old save acknowledgment alongside a newer edit, conflict and explicit
retirement, file lock contention, oversized and checksum-damaged files, and
POSIX permission denial. They never write the user's actual project.

## Unsaved code files

After **750 ms without another edit in that file**, the Code editor hands a
snapshot of the current text to a background worker. It writes one recovery
record per project-relative file under `.sprout-code-recovery/`, next to
the scene sidecar. Typing in a different tab does not cancel its timer.
The editor doesn't modify the source file to make a recovery copy. Last
keystrokes that haven't reached the worker at the time of a crash can be lost.

1. Reopen the same project. Choose **Review code drafts** in the status bar
   (or open the Code workspace) to list the recovered files.
2. Select a filename. The `−` lines show the current file on disk, the `+`
   lines show the draft. Use **Previous** and **Next** to page through the
   difference. Studio warns if the source changed externally or was deleted.
3. Choose **Restore into tab** to put that draft in the editor without
   modifying the disk file. A missing file stays missing until you Save.
   **Discard copy** drops only the selected journal record; other files
   and their drafts are untouched.
4. Save to publish your restored text. A successful explicit save or a
   deliberate close without saving retires that tab’s recovery copy.
   Closing just the separate Code *window* docks it again: the tabs and their
   recovery remain live. You can also leave unopened candidates for later.

Each record contains a versioned JSON header (relative path and baseline/draft
SHA-256 digests), one newline, and the draft’s original UTF-8 bytes. The
filename is derived from the relative path. The file limit is 4,000,000 bytes,
the same as an editor tab. No git operation, network service, or LSP is
required. Do not copy drafts between projects. Corrupt records are reported
and left untouched for manual recovery; Studio will not adopt an absolute
path, traversal, or symlinked destination. Competing editors compare exact
record receipts rather than silently overwriting one another.

Normal recovery reads and writes go through a background worker. Each
publication syncs the contents of a same-directory temporary file before
atomically replacing the journal record. As with scene recovery above,
the API has no parent-directory fsync: this is crash recovery, not a
power-loss or backup guarantee.

To run the native journal and Studio restart tests on a disposable project:

```sh
carrot test editor/desktop --locked --filter 'code draft'
```

**#128 verification (Linux x86-64, Carrot 9a1bbdf1):** the journal and
CodeDesk model were run natively with actual temporary project files.
The 34-test scoped suite passed with verdict reuse disabled. It included
idle delivery at the specified 750 ms, restart with external edits,
receipt and path rejection, UTF-8/CRLF and empty lines, explicit save,
and a delayed worker delivered after discard. The complete desktop package
source/type check passed with tests enabled. The full Radish driver test
is in `code_ui_tests.ct`; its local full-desktop native link exceeded
the shared runner's memory. This receipt does not claim that driver
test, physical desktop interaction, Windows or macOS execution.

## Unsaved tile levels

Each open tile level gets one durable draft after **1.5 seconds without an
edit**, keyed by its project-relative name under `.sprout-level-drafts/`. The
draft stores the canonical `LevelData` and the exact saved-file digest (or no
file for a never-saved level); it never writes or renames the level itself.
Opening that file asks **Recover edits** or **Use saved file**. Recovering
creates a dirty document with a fresh undo history and leaves the saved file
untouched until Save. A draft is ignored when the saved base changed or the
file disappeared, so an external save or delete is never overwritten by
recovery.

A successful save retires only its own matching draft; undo back to the saved
revision or a deliberate discard retires it too and supersedes older queued
worker writes. Other open levels keep their independent dirty state, undo
history and drafts. Choosing **Discard and close** removes recovery copies for
open code and level documents before the window closes; the scene journal
keeps its own explicit Keep/Restore behavior. As with scene drafts, the last
1.5 seconds before a crash can be missing, and no power-loss guarantee is
claimed.

```sh
carrot check editor --tests --locked
carrot test editor --locked --filter 'clean undo retires'
carrot test editor/desktop --locked --filter 'two dirty level tabs'
```
