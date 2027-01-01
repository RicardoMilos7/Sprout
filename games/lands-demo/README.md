# Borderlands

An island whose areas are painted in Studio, by a tool that the game adds to it. It is the
sample of [tools that a game adds](../../docs/editor-tools.md).

Open this folder in Studio, then **World → Tools of this game → Open Areas**:

- Choose an area, or make one, and click the map to paint its cells. Each click edits the
  data file of the area in `data/areas/` and is one step of Undo.
- Rename the chosen area in the line below the map.
- Turn on **Clicks in the 2D or 3D view go to the tool** and click either view to put
  the area's flag there, or to move it.
- Pick an area in the Data panel for the tool's own fields.

The map is `assets/map.png`. The tool is `studio/areas`, listed in `studio/tools.json`;
it is not part of the exported game.

Without a window:

```sh
sprout game tool games/lands-demo --tool areas --press paint --entered '{"x":10,"y":10}' --apply
```
