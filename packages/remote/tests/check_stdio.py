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
        assert p.call(5, "scene.dispatch", dict(method="undo", params={}))["result"]["count"] == 0
        assert p.call(6, "asset.validate_path", dict(path="nested/../CON.txt"))["error"]["code"] == -32003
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
