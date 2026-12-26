# `sprout_shader_graph`

Authorable shader/material node graphs with deterministic WGSL fragment codegen
and undoable animation blend-tree / state-machine graph editing for Sprout
(ENGINE.md §§8.1, 9; issue #48).

## Modules

- **`material_graph`**: Typed DAG (`PortType`, `ShaderNodeKind`, `ShaderGraph`),
  strict cycle and port-type validation, canonical deterministic JSON
  (`to_json` / `from_json`), deterministic topological WGSL generation
  (`compile_wgsl`), and atomic undoable editing (`ShaderGraphCommand`,
  `ShaderGraphEditor`).
- **`anim_graph`**: Authorable animation states, transitions, blend weights, and
  scalar curves (`AnimGraph`, `AnimGraphCommand`, `AnimGraphEditor`) with linear
  curve sampling, canonical JSON round-trips, and atomic undo/redo restoring
  byte-for-byte identical JSON.

## Guarantees

- Zero `unsafe` code.
- Only stdlib + official `json` (no external dependencies in `carrot.toml`).
- Deterministic canonical ordering for git-friendly diffs and reproducible WGSL.
- Atomic command execution: rejected edits leave both graph and history intact.
