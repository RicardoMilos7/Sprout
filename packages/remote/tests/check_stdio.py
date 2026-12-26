#!/usr/bin/env python3
"""Verify the actual Sprout CLI on private stdio: no EOF, no secret echo.

Usage: python3 packages/remote/tests/check_stdio.py /absolute/path/to/sprout
Uses a fresh ephemeral test credential and no project file mutation.
"""
import json
import os
from pathlib import Path
import queue
import secrets
import subprocess
import sys
import tempfile
import threading

BINARY = str(Path(sys.argv[1]).resolve())
TOKEN = secrets.token_hex(32)


class Peer:
    def __init__(self, path, *, mcp=False, wrong=False, limit=262144):
        env = dict(os.environ, SPROUT_REMOTE_TOKEN=TOKEN)
        env["SPROUT_REMOTE_CLIENT_TOKEN"] = "wrong" if wrong else TOKEN
        cmd = [BINARY, "remote", "--enable", "--project-root", str(path),
               "--max-request-bytes", str(limit)]
        if mcp:
            cmd += ["--mcp-stdio"]
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, env=env)
        self.lines = queue.Queue()
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()
        self.mcp = mcp

    def _read(self):
        for line in self.p.stdout:
            self.lines.put(line)
        self.lines.put(None)

    def send(self, body):
        self.p.stdin.write(json.dumps(body, separators=(",", ":")).encode() + b"\n")
        self.p.stdin.flush()

    def reply(self):
        line = self.lines.get(timeout=10)
        assert line is not None, "unexpected stdout EOF before response"
        assert TOKEN.encode() not in line, "credential disclosed in response"
        return json.loads(line)

    def call(self, n, method, params=None):
        params = dict(params or {})
        if not self.mcp:
            # Raw clients authenticate each request. MCP gets launch-only auth.
            params.setdefault("auth_token", TOKEN)
        self.send(dict(jsonrpc="2.0", id=n, method=method, params=params))
        result = self.reply()
        assert result["id"] == n, result
        return result

    def end(self, expected=0):
        self.p.stdin.close()
        assert self.p.wait(timeout=10) == expected
        err = self.p.stderr.read()
        assert TOKEN.encode() not in err, "credential disclosed in stderr"
        assert self.lines.get(timeout=10) is None, "unexpected extra stdout response"
        return err

    def kill(self):
        if self.p.poll() is None:
            self.p.kill()
            self.p.wait(timeout=10)


def test(path):
    create = dict(method="create_entity", params=dict(
        id="0000000000000001", name="Fern", parent=None,
        position=dict(x=1, y=2, z=0)))
    # Test requests and notifications on a living process, not a batch reader.
    p = Peer(path)
    try:
        assert p.call(1, "scene.snapshot", {"auth_token": "invalid"})["error"]["code"] == -32001
        p.send(dict(jsonrpc="2.0", method="scene.dispatch", params=dict(create, auth_token=TOKEN)))
        assert p.call(2, "scene.snapshot")["result"]["entity_count"] == 0
        assert p.call(3, "scene.dispatch", create)["result"]["count"] == 1
        assert p.call(3, "scene.dispatch", dict(method="undo", params={}))["error"]["data"]["code"] == "duplicate_id"
        assert p.call(4, "scene.snapshot")["result"]["entity_count"] == 1
        p.send({"jsonrpc":"2.0","id":4.0,"method":"scene.dispatch","params":{"auth_token":TOKEN,"method":"undo","params":{}}})
        assert p.reply()["error"]["data"]["code"] == "invalid_id"

        snapshot = p.call(8, "scene.snapshot")["result"]["snapshot"]
        assert p.call(9, "scene.runtime_snapshot")["result"]["snapshot"] == snapshot
        wrong = json.loads(snapshot)
        wrong["world"] = "0000000000000002"
        assert p.call(10, "scene.load", {"snapshot": json.dumps(wrong)})["error"]["data"]["code"] == "world_mismatch"
        assert p.call(11, "scene.snapshot")["result"]["snapshot"] == snapshot
        assert p.call(5, "scene.dispatch", dict(method="undo", params={}))["result"]["count"] == 0
        assert p.call(12, "scene.load", {"snapshot": snapshot})["result"]["entity_count"] == 1
        assert p.call(13, "scene.snapshot")["result"]["snapshot"] == snapshot
        assert p.call(14, "scene.schema", {"method": "create_entity"})["result"]["inputSchema"]["type"] == "object"
        assert p.call(6, "asset.validate_path", dict(path="nested/../CON.txt"))["error"]["code"] == -32003
        assert p.call(15, "asset.validate_path", dict(path="COM¹.txt"))["error"]["code"] == -32003
        assert p.call(7, "asset.validate_path", dict(path="花/ré.png"))["result"]["path"].endswith("/花/ré.png")
        p.end()
    finally:
        p.kill()

    p = Peer(path, mcp=True)
    try:
        assert p.call("early", "tools/list")["error"]["data"]["code"] == "mcp_lifecycle"
        init = p.call("init", "initialize", dict(protocolVersion="2024-11-05",
                                                 capabilities={}, clientInfo={"name":"sprout-probe","version":"1"}))
        assert init["result"]["protocolVersion"] == "2024-11-05"
        p.send(dict(jsonrpc="2.0", method="notifications/initialized"))
        names = {tool["name"] for tool in p.call("list", "tools/list")["result"]["tools"]}
        assert {"scene.snapshot", "scene.dispatch", "schema.describe"} <= names
        result = p.call("create", "tools/call", dict(name="scene.dispatch", arguments=create))["result"]
        assert not result["isError"] and json.loads(result["content"][0]["text"])["count"] == 1
        def tool(n, name, args=None):
            response = p.call(n, "tools/call", {"name": name, "arguments": args or {}})
            assert "result" in response, response
            inner = response["result"]
            assert not inner["isError"], inner
            return json.loads(inner["content"][0]["text"])
        # The remote sample preview uses the same real ECS step kernel as
        # the editor child; authoring remains unchanged across a full run.
        authoring = tool("preview-before", "scene.snapshot")["snapshot"]
        initial = tool("preview-start", "preview.start")
        assert initial["mode"] == "Playing" and initial["frame"] == 0 and initial["entity_count"] == 1, initial
        assert {"preview.start","preview.status","preview.input","preview.step","preview.control","preview.snapshot","preview.stop"} <= names
        tool("preview-pause", "preview.control", {"action":"pause"})
        tool("preview-move", "preview.input", {"x":1,"y":-0.5})
        advanced = tool("preview-step", "preview.step", {"count":60})
        assert advanced["status"]["frame"] == 60 and advanced["step_elapsed_ns"] >= 0
        pos = advanced["status"]["position"]
        assert abs(pos["x"] - 3) < 1e-4 and abs(pos["y"] - 1) < 1e-4, pos
        live_scene = json.loads(tool("preview-live", "preview.snapshot")["snapshot"])
        assert abs(live_scene["entities"][0]["position"]["x"] - 3) < 1e-4
        bad = p.call("preview-invalid","tools/call",{"name":"preview.input","arguments":{"x":2,"y":0}})
        assert bad["result"]["isError"]
        assert tool("preview-still", "preview.status") == advanced["status"]
        tool("preview-resume", "preview.control", {"action":"resume"})
        assert tool("preview-more", "preview.step", {"count":2})["status"]["frame"] == 62
        bad_step = p.call("preview-invalid-step","tools/call",{"name":"preview.step","arguments":{"count":241}})
        assert bad_step["result"]["isError"]
        profile = tool("preview-profile", "preview.profiler")
        assert profile["step_calls"] == 2 and profile["stepped_frames"] == 62
        assert profile["rejected_commands"] == 1 and profile["total_step_ns"] >= profile["last_step_ns"]
        logs = tool("preview-logs", "preview.logs")
        assert logs["events"][-1]["frame_after"] == 62 and logs["failures"][-1]["code"] == "State"
        recorded = tool("preview-receipt", "preview.receipt")["receipt"]
        archive = json.loads(recorded)
        assert not archive["dropped_events"] and archive["final_frame"] == 62
        assert "step_elapsed_ns" not in recorded and "total_step_ns" not in recorded
        live_recorded = tool("preview-recorded-snapshot","preview.snapshot")["snapshot"]
        forged = json.loads(recorded)
        forged["events"][2]["frame_after"] += 1
        fail = p.call("preview-forged","tools/call",{"name":"preview.replay","arguments":{"receipt":json.dumps(forged)}})
        assert fail["result"]["isError"]
        assert tool("preview-replay-failure-intact","preview.snapshot")["snapshot"] == live_recorded
        replayed = tool("preview-replay","preview.replay",{"receipt":recorded})
        assert replayed["frame"] == 62
        assert tool("preview-replay-snapshot","preview.snapshot")["snapshot"] == live_recorded
        assert tool("preview-replay-receipt","preview.receipt")["receipt"] == recorded

        assert tool("preview-stop", "preview.stop")["mode"] == "Stopped"
        stopped_receipt = json.loads(tool("preview-archived","preview.receipt")["receipt"])
        assert stopped_receipt["final_mode"] == "Stopped" and stopped_receipt["events"][-1]["action"] == "Stop"
        assert tool("preview-stopped-profile","preview.profiler")["stepped_frames"] == 62
        assert tool("preview-after", "scene.snapshot")["snapshot"] == authoring
        restarted = tool("preview-restart", "preview.start")
        assert restarted["frame"] == 0 and restarted["position"] == initial["position"]
        tool("preview-stop-again", "preview.stop")

        # A real reflected level starts empty, defines a tile, paints cells,
        # rejects a malformed edit atomically, and round-trips the journal.
        assert {"level.new", "level.dispatch", "level.schema", "level.snapshot",
                "scene.runtime_snapshot", "editor3d.demo_replay"} <= names
        assert tool("level-schema", "level.schema", {"method": "brush"})["inputSchema"]["type"] == "object"
        config = dict(width=8, height=8, seed=7, grid={"kind": "Rect", "width": 16, "height": 16},
                      atlas={"width": 64, "height": 64, "tile_w": 16, "tile_h": 16, "margin": 0, "gap": 0})
        assert tool("level-new", "level.new", config)["layers"] == 1
        tile = dict(id=1, terrain=0, frames=[2], frame_ticks=1, variations=[],
                    rules=[], pivot={"x":0,"y":0}, collision=[])
        assert tool("level-tile", "level.dispatch", {"method": "define_tile", "params": tile})["changed"] == 1
        before = tool("level-before", "level.snapshot")["snapshot"]
        brush = {"method": "brush", "params": {"layer": 1, "cells":[{"x":0,"y":1},{"x":1,"y":1}], "tile":1, "radius":0}}
        changed = tool("level-brush", "level.dispatch", brush)
        assert changed["changed"] == 2, changed
        painted = tool("level-painted", "level.snapshot")["snapshot"]
        assert painted != before
        # Invalid edit is rejected without touching data or undo history.
        brush["params"]["cells"] = [{"x":-1,"y":0}]
        response = p.call("level-invalid", "tools/call", {"name":"level.dispatch", "arguments":brush})
        assert response["result"]["isError"] and json.loads(response["result"]["content"][0]["text"])["code"] == "level_error", response
        assert tool("level-still", "level.snapshot")["snapshot"] == painted
        assert tool("level-undo", "level.dispatch", {"method":"undo","params":{}})["changed"] == 1
        assert tool("level-restored", "level.snapshot")["snapshot"] == before
        assert tool("level-redo", "level.dispatch", {"method":"redo","params":{}})["changed"] == 1
        assert tool("level-reloaded", "level.load", {"snapshot": painted})["undo_count"] == 0
        assert tool("level-roundtrip", "level.snapshot")["snapshot"] == painted
        # Real 3D authoring: schema, exact u64 IDs, PBR, transformations,
        # terrain, history, atomic rejection and canonical reload.
        assert {"editor3d.new","editor3d.load","editor3d.snapshot","editor3d.schema","editor3d.dispatch"} <= names
        schema = tool("3d-schema", "editor3d.schema", {"method":"spawn"})["inputSchema"]
        assert schema["type"] == "object" and schema["properties"]["kind"]["enum"] == ["Box","Ramp","Cylinder","Stairs"], schema
        assert tool("3d-create", "editor3d.new")["object_count"] == 0
        baseline = tool("3d-empty", "editor3d.snapshot")["snapshot"]
        material = dict(base_color=[0.6,0.2,0.1,1], metallic=0.25, roughness=0.5,
                        emissive=[0,0,0], alpha_cutoff=0.5, alpha_mode="Opaque", double_sided=False)
        object_id = "fffffffffffffff0"
        spawn = dict(id=object_id,name="Ramp",kind="Ramp",position=[1,2,3],half_extents=[1,1,2],
                     yaw_deg=15,material=material,is_solid=True)
        assert tool("3d-spawn","editor3d.dispatch",{"method":"spawn","params":spawn})["object_count"] == 1
        spawned = tool("3d-spawned","editor3d.snapshot")["snapshot"]
        assert json.loads(spawned)["objects"][0]["id"] == int(object_id,16)
        invalid = dict(id=object_id,position=[4,5,6],half_extents=[0,1,2],yaw_deg=1)
        response = p.call("3d-invalid","tools/call",{"name":"editor3d.dispatch","arguments":{"method":"transform","params":invalid}})
        assert response["result"]["isError"] and json.loads(response["result"]["content"][0]["text"])["code"] == "editor3d_error"
        assert tool("3d-intact","editor3d.snapshot")["snapshot"] == spawned
        transform = dict(invalid,half_extents=[2,2,3])
        tool("3d-transform","editor3d.dispatch",{"method":"transform","params":transform})
        tool("3d-material","editor3d.dispatch",{"method":"material","params":{"id":object_id,"material":dict(material,roughness=0.7)}})
        brush = dict(brush="Raise",center_x=0,center_z=0,radius=4,strength=2,target_height=0)
        tool("3d-brush","editor3d.dispatch",{"method":"terrain_brush","params":brush})
        tool("3d-view","editor3d.dispatch",{"method":"debug_view","params":{"mode":"Colliders"}})
        edited = tool("3d-edited","editor3d.snapshot")["snapshot"]
        doc = json.loads(edited)
        assert doc["objects"][0]["position"] == [4,5,6]
        assert max(doc["terrain"]["heights"]) == 2 and doc["debug_view"] == "Colliders"
        assert tool("3d-undo","editor3d.dispatch",{"method":"undo","params":{}})["debug_view"] == "Lit"
        assert tool("3d-redo","editor3d.dispatch",{"method":"redo","params":{}})["debug_view"] == "Colliders"
        assert tool("3d-restored","editor3d.snapshot")["snapshot"] == edited
        # Malformed load checks terrain size *before* upstream allocation.
        bad_load = json.loads(edited)
        bad_load["terrain"]["width"] = 2**64-1
        response = p.call("3d-load-bad","tools/call",{"name":"editor3d.load","arguments":{"snapshot":json.dumps(bad_load)}})
        assert response["result"]["isError"] and json.loads(response["result"]["content"][0]["text"])["code"] == "editor3d_error"
        assert tool("3d-after-bad","editor3d.snapshot")["snapshot"] == edited
        assert tool("3d-load","editor3d.load",{"snapshot":edited})["undo_count"] == 0
        assert tool("3d-roundtrip","editor3d.snapshot")["snapshot"] == edited
        assert tool("3d-delete","editor3d.dispatch",{"method":"delete","params":{"id":object_id}})["object_count"] == 0
        assert tool("3d-delete-undo","editor3d.dispatch",{"method":"undo","params":{}})["object_count"] == 1

        # Built-in 3D demo actually computes controller physics and culling.
        replay_a = tool("replay-a", "editor3d.demo_replay")
        replay_b = tool("replay-b", "editor3d.demo_replay")
        assert replay_a == replay_b, (replay_a, replay_b)
        assert replay_a["total_ticks"] > 0 and replay_a["max_visible_draws"] > 0
        print("3D headless replay", replay_a)

        p.end()
    finally:
        p.kill()

    p = Peer(path, mcp=True, wrong=True)
    try:
        assert b"authentication failed" in p.end(2)
    finally:
        p.kill()

    p = Peer(path, limit=128)
    try:
        p.p.stdin.write(b"x" * 129 + b"\n")
        p.p.stdin.flush()
        assert b"request_too_large" in p.end(1)
    finally:
        p.kill()

    p = Peer(path)
    try:
        p.p.stdin.write(b'{"jsonrpc":"2.0","id":9}')
        p.p.stdin.flush()
        assert b"incomplete_frame" in p.end(1)
    finally:
        p.kill()


with tempfile.TemporaryDirectory() as path:
    sentinel = Path(path) / "untouched.txt"
    sentinel.write_text("unchanged", encoding="utf-8")
    test(path)
    assert sentinel.read_text(encoding="utf-8") == "unchanged"
    assert list(Path(path).iterdir()) == [sentinel]
print("interactive raw RPC, MCP lifecycle, auth, bounds, paths and EOF verified")
