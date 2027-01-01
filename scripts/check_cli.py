"""Run actual installed-style Sprout CLI and scaffold a fresh consumer package."""
import argparse
import tomllib
import json
import os
from pathlib import Path
import subprocess
import sys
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
                                "reparent_entity", "set_position", "add_component",
                                "remove_component", "set_property", "set_visual",
                                "set_game_component", "set_resource", "set_system", "set_node", "undo", "redo"}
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
        # Registered components are discoverable from their concrete codec,
        # serialized as nested versioned records and address-checked by ID.
        assert json.loads(invoke("query", "components")) == ["sprout.Actor"]
        actor_schema = json.loads(invoke("query", "component-schema", "sprout.Actor"))
        assert actor_schema["version"] == 2
        type_id = actor_schema["id"]
        address = {"id": world, "component": "sprout.Actor", "type_id": type_id}
        actor = {"health": 100, "enabled": True, "label": "Fern", "tags": ["plant"]}
        add = ("add_component", json.dumps({"address": address, "value": actor}))
        edit = ("set_property", json.dumps({"address": address, "path": "/health", "value_json": "4294967295"}))
        with_actor = invoke("edit", *add, *edit, "undo", "{}", "redo", "{}", data=after)
        record = json.loads(with_actor)["components"][0]
        assert record["entity"] == world
        assert record["record"]["component"] == "sprout.Actor"
        assert record["record"]["version"] == 2
        assert record["record"]["value"]["health"] == 4294967295
        assert with_actor == invoke("query", "scene", data=with_actor)
        component_args = ("query", "component", world, "--component", "sprout.Actor", "--type-id", type_id)
        assert json.loads(invoke(*component_args, "--path", "/health", data=with_actor)) == 4294967295
        assert json.loads(invoke(*component_args, "--path", "/tags/0", data=with_actor)) == "plant"
        assert json.loads(invoke(*component_args, data=with_actor))["label"] == "Fern"
        for path in ["/version", "/tags/00", "/../file", "/tags/~2"]:
            err = json.loads(invoke(*component_args, "--path", path, data=with_actor, expected=1))
            assert err["code"].startswith("property_"), err
        bad = ("set_property", json.dumps({"address": address, "path": "/health", "value_json": "4294967296"}))
        assert json.loads(invoke("edit", *bad, data=with_actor, expected=1))["code"] == "component_value"
        assert json.loads(invoke("edit", "delete_entity", json.dumps({"id": world}),
                                 data=with_actor, expected=1))["code"] == "has_components"
        detached = invoke("edit", "remove_component", json.dumps(address), data=with_actor)
        assert json.loads(detached)["components"] == []
        # v1 world container and v1 actor alias migrate to canonical v2.
        legacy = json.dumps({"version": 1, "world": world, "entities": []}).encode()
        assert json.loads(invoke("query", "scene", data=legacy))["version"] == 2
        old_actor = json.loads(with_actor)
        old_actor["components"][0]["record"]["version"] = 1
        value = old_actor["components"][0]["record"]["value"]
        value["hp"] = value.pop("health")
        assert with_actor == invoke("query", "scene", data=json.dumps(old_actor).encode())
        value["health"] = 17
        assert json.loads(invoke("query", "scene", data=json.dumps(old_actor).encode(), expected=1))["code"] in {"component_value", "invalid_scene"}
        assert json.loads(invoke("edit", *pairs, "delete_entity",
                                 '{"id":"ffffffffffffffff"}', data=orig, expected=1))["code"] == "missing_entity"
        assert json.loads(invoke("edit", "rename_entity",
                                 '{"id":"0000000000000001","name":"x","path":"../outside"}',
                                 data=after, expected=1))["code"] == "invalid_params"
        assert json.loads(invoke("query", "scene", data=b" " * (128 * 1024 * 1024 + 1), expected=1))["code"] == "scene_limit"
        assert json.loads(invoke("edit", "undo", data=orig, expected=2))["code"] == "usage"
        assert json.loads(invoke("import", "test.asset", expected=2))["code"] == "usage"
        assert json.loads(invoke("export", "web", expected=2))["code"] == "usage"
        assert json.loads(invoke("export", "saturn", expected=3))["code"] == "unsupported"

        assert json.loads(invoke("export", "android", expected=2))["code"] == "usage"

        # Trusted local scaffolding accepts a name, not a path, and never
        # overwrites an existing project. Generated files run against Sprout.
        assert json.loads(invoke("create", world, "--project", "../outside",
                                 "--engine", str(ROOT), expected=1))["code"] == "invalid_project"
        before = set(cwd.iterdir())
        created = json.loads(invoke("create", world, "--project", "my_game", "--engine", str(ROOT)))
        project = json.loads((cwd / "my_game" / "sprout.project.json").read_text(encoding="utf-8"))
        assert project["name"] == "my_game" and project["template"] == "headless"
        assert project["version"] == tomllib.loads((ROOT / "packages/core/carrot.toml").read_text(encoding="utf-8"))["package"]["version"]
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
        # Actual persistent pipes, old credential-bearing argv rejection,
        # MCP handshake, live scene/level mutations and repeated replay.
        subprocess.run([sys.executable, ROOT / "packages/remote/tests/check_stdio.py", binary],
                       check=True, cwd=ROOT, env=env)
        subprocess.run([sys.executable, ROOT / "packages/remote/tests/check_loopback.py", binary],
                       check=True, cwd=ROOT, env=env)
        # The same level from the service as from Studio, and no write elsewhere.
        subprocess.run([sys.executable, ROOT / "packages/remote/tests/check_level_paths.py", binary],
                       check=True, cwd=ROOT, env=env)
        subprocess.run([sys.executable, ROOT / "cli/tests/check_import.py", binary],
                       check=True, cwd=ROOT, env=env)
        # Follow the guide that starts from an empty file.
        subprocess.run([sys.executable, ROOT / "scripts/check_guide_code.py", binary],
                       check=True, cwd=ROOT, env=env)
        # Edit a game while it runs, and swap them 1,000 times.
        subprocess.run([sys.executable, ROOT / "cli/tests/check_script.py", binary],
                       check=True, cwd=ROOT, env=env)
    print("Sprout CLI: schema, scene round-trip, batch replay, rejected inputs, scaffold, build/run/test and failure exit passed.")


if __name__ == "__main__":
    main()
