# Plugins

Packages that a game uses by depending on them. Studio offers them in the World panel under
**Add plugin**. How they work and how to write one is in the
[game guide](../game/README.md#plugins).

| Package | What it brings |
| --- | --- |
| [`sprout_health`](health) | `Health`, the events `Hit` and `Fallen`, and `Rules` for the time without harm after a hit |
| [`sprout_pickups`](pickups) | `Pickup`, `Collector`, the event `Collected`, `Bag` and `Rules`; uses `sprout_health` to heal |
