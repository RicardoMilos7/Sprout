# `sprout_data`

Reads the data files of a game, `data/**/*.data.json`: named entries of one type, each value with
the line it stands in. `Library.read` tells everything that is wrong with their form at once,
`DataDoc` changes a file for an editor, and `read_data` and `data_stamp` look at the folder. What a
value may be is up to who knows its type: `sprout_game` when a game runs, and
`GameCode.check_data` of `sprout_script_host` from the source alone.

See [the guide](../../docs/game-data.md) for how games use them.

## Bulk edits

`Library.find_key(&type_name, &entry_name)` performs indexed entry lookup
without duplicating existing strings. `DataDoc.set_many(field, &mut changes)`
walks the ordered entries once and consumes the matching keys. The caller
must check for unconsumed keys before publishing the edit. Studio groups
changes by file, keeps file and entry order, and reports a stale source
instead of losing an update. Validation reuses the already parsed library.

Run `carrot run packages/game_data --example bulk_edit --locked --release`.
The oracle compares serialized bytes for 10,000 rows over 20 documents
between per-entry scans and the indexed plan. Both paths include
serialization; parsing, disk, patch publication and rendering are excluded.
On native Linux x64 at Carrot `21d84931de7f`, the four paired samples reported
236.86 ms versus 11.82 ms at their upper median. This is a pipeline
microbenchmark, not the reference-PC Studio latency gate.
