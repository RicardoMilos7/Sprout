"""Run actual installed-style Sprout CLI and scaffold a fresh consumer package."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from toolchain import ROOT, compiler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler")
    parser.add_argument("--release", action="store_true")
    args = parser.parse_args()
    exe, receipt = compiler(args.compiler)
    env = dict(os.environ, PATH=str(Path(exe).parent) + os.pathsep + os.environ.get("PATH", ""),
               CARROT_NO_VERDICT_CACHE="1")
    print(receipt)
    with tempfile.TemporaryDirectory(prefix="sprout-cli-") as tmp:
        cwd = Path(tmp)
        binary = cwd / ("sprout.exe" if os.name == "nt" else "sprout")
        subprocess.run(
            [exe, "build", "cli", "--locked", "-o", str(binary)]
            + (["--release"] if args.release else []),
            cwd=ROOT, env=env, check=True,
        )

        def invoke(*argv, data=None, expected=0, directory=cwd, machine=True):
            result = subprocess.run(
                [str(binary), *argv, *(["--json"] if machine else [])],
                input=data, capture_output=True, cwd=directory, env=env, timeout=180,
            )
            if result.returncode != expected:
                raise AssertionError((argv, result.returncode, result.stdout, result.stderr))
            return result.stdout

        world = "0000000000000001"
        assert b"create" in invoke("--help", machine=False)
        methods = json.loads(invoke("query", "commands"))
        assert set(methods) == {"create_entity", "delete_entity", "rename_entity",
                                "reparent_entity", "set_position", "undo", "redo"}
        for method in methods:
            schema = json.loads(invoke("query", "schema", method))
            assert schema["shape"]["kind"] == "record", schema
        orig = invoke("create", world)
        assert json.loads(orig)["entities"] == []
        assert orig == invoke("query", "scene", data=orig)
        entity = {"id": world, "name": '根 "fern"', "parent": None,
                  "position": {"x": 1.5, "y": -3, "z": 0}}
        pairs = ("create_entity", json.dumps(entity), "rename_entity",
                 json.dumps({"id": world, "name": "Fern"}), "undo", "{}", "redo", "{}")
        after = invoke("edit", *pairs, data=orig)
        assert after == invoke("edit", *pairs, data=orig)
        assert json.loads(after)["entities"][0]["name"] == "Fern"
        assert after == invoke("query", "scene", data=after)
        assert json.loads(invoke("edit", *pairs, "delete_entity",
                                 '{"id":"ffffffffffffffff"}', data=orig, expected=1))["code"] == "missing_entity"
        assert json.loads(invoke("edit", "rename_entity",
                                 '{"id":"0000000000000001","name":"x","path":"../outside"}',
                                 data=after, expected=1))["code"] == "invalid_params"
        assert json.loads(invoke("query", "scene", data=b" " * (8388608 + 1), expected=1))["code"] == "scene_limit"
        assert json.loads(invoke("edit", "undo", data=orig, expected=2))["code"] == "usage"
        for command, argument in [("import", "test.asset"), ("export", "web")]:
            assert json.loads(invoke(command, argument, expected=3))["code"] == "unsupported"

        # Trusted local scaffolding accepts a name, not a path, and never
        # overwrites an existing project. Generated files run against Sprout.
        assert json.loads(invoke("create", world, "--project", "../outside",
                                 "--engine", str(ROOT), expected=1))["code"] == "invalid_project"
        before = set(cwd.iterdir())
        created = json.loads(invoke("create", world, "--project", "my_game", "--engine", str(ROOT)))
        assert created["ready"] and created["project"] == "my_game"
        game = cwd / "my_game"
        files = {p.name for p in game.iterdir()}
        assert {"carrot.toml", "scene.json", "src"} <= files
        assert set(cwd.iterdir()) == before | {game}
        scene_file = game / "scene.json"
        assert json.loads(scene_file.read_bytes())["entities"] == []
        assert json.loads(invoke("create", world, "--project", "my_game",
                                 "--engine", str(ROOT), expected=1))["code"] == "scaffold_io"
        assert json.loads(scene_file.read_bytes())["entities"] == []
        assert json.loads(invoke("build", directory=game))["success"]
        assert b"Sprout: 2 fixed steps" in invoke("run", directory=game, machine=False)
        assert json.loads(invoke("test", directory=game))["success"]
        (game / "src" / "main.ct").write_text("deliberate compiler error\n", encoding="utf-8")
        assert not json.loads(invoke("build", directory=game, expected=1))["success"]
        assert not (cwd / "outside").exists()
    print("Sprout CLI: schema, scene round-trip, batch replay, rejected inputs, scaffold, build/run/test and failure exit passed.")


if __name__ == "__main__":
    main()
