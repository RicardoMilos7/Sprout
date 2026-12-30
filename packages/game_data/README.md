# `sprout_data`

Reads the data files of a game, `data/**/*.data.json`: named entries of one type, each value with
the line it stands in. `Library.read` tells everything that is wrong with their form at once,
`DataDoc` changes a file for an editor, and `read_data` and `data_stamp` look at the folder. What a
value may be is up to who knows its type: `sprout_game` when a game runs, and
`GameCode.check_data` of `sprout_script_host` from the source alone.

See [the guide](../../docs/game-data.md) for how games use them.
