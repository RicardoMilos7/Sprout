# `sprout_game_shader`

Reads a shader of a project: WGSL with `fn paint(at: Surface) -> Paint` and declarations by name
(`read_shader`). It gives the values, textures and buffers it asks for (`ShaderSource`), packs
values for the graphics card (`pack`), puts the engine's text around it (`module`), and turns what
a compiler says into a line of the file (`explain`). It draws nothing; `sprout_player` does.

See [the guide](../../docs/game-drawing.md) for how to write one.
