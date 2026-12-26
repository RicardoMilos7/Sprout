#!/usr/bin/env python3
"""Actual explicit one-client native loopback listener probe."""
import json
import os
from pathlib import Path
import queue
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time

EXE = str(Path(sys.argv[1]).resolve())
TOKEN = secrets.token_hex(32)
ENV = dict(os.environ, SPROUT_REMOTE_TOKEN=TOKEN)

def start(root, host="127.0.0.1", limit=262144):
    p = subprocess.Popen([EXE, "remote", "--enable", "--listen", "--host", host,
                          "--port", "0", "--project-root", root, "--max-request-bytes", str(limit)],
                         env=ENV, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    q = queue.Queue()
    thread = threading.Thread(target=lambda: q.put(p.stderr.readline()), daemon=True)
    thread.start()
    try:
        msg = q.get(timeout=10)
        assert TOKEN.encode() not in msg and b"listening on " in msg, msg
        addr = msg.decode().strip().split("listening on ", 1)[1]
        host_addr, port = addr.rsplit(":",1)
        assert host_addr in {"127.0.0.1", "[::1]"}, addr
        return p, (host_addr.strip("[]"), int(port))
    except BaseException:
        p.kill()
        p.wait()
        raise

def finish(p, expected):
    assert p.wait(timeout=10) == expected
    assert p.stdout.read() == b""
    stderr = p.stderr.read()
    assert TOKEN.encode() not in stderr
    return stderr

def session(root, host):
    p, addr = start(root,host)
    try:
        with socket.create_connection(addr,timeout=5) as conn:
            conn.settimeout(10)
            with conn.makefile("rwb") as stream:
                def call(id, method, params):
                    stream.write(json.dumps({"jsonrpc":"2.0","id":id,"method":method,"params":params}).encode()+b"\n")
                    stream.flush()
                    response = stream.readline()
                    assert TOKEN.encode() not in response
                    data = json.loads(response)
                    assert data["id"] == id
                    return data
                assert call(1,"scene.snapshot",{})["error"]["code"] == -32001
                create = {"method":"create_entity","params":{"id":"0000000000000001","name":"Root","parent":None,"position":{"x":0,"y":0,"z":0}}}
                assert call(2,"scene.dispatch",dict(create,auth_token="bad"))["error"]["code"] == -32001
                assert call(3,"scene.snapshot",{"auth_token":TOKEN})["result"]["entity_count"] == 0
                assert call(4,"scene.dispatch",dict(create,auth_token=TOKEN))["result"]["count"] == 1
                assert call(5,"scene.snapshot",{})["error"]["code"] == -32001
                assert call(6,"tools/list",{"auth_token":TOKEN})["error"]["data"]["code"] == "tcp_mcp_disabled"
                assert call(7,"scene.snapshot",{"auth_token":TOKEN})["result"]["entity_count"] == 1
                # Listening socket closes as soon as the only client connects.
                try:
                    other = socket.create_connection(addr,timeout=1)
                except OSError:
                    pass
                else:
                    other.close()
                    raise AssertionError("listener still accepts new peers")
        finish(p,0)
    finally:
        if p.poll() is None: p.kill(); p.wait()

with tempfile.TemporaryDirectory() as root:
    for wildcard in ["0.0.0.0","::","example.com"]:
        p = subprocess.run([EXE,"remote","--enable","--listen","--host",wildcard,"--project-root",root],
                           env=ENV,capture_output=True,timeout=10)
        assert p.returncode != 0 and b"non_loopback_host" in p.stderr and TOKEN.encode() not in p.stderr
    session(root,"127.0.0.1")
    session(root,"localhost")
    if socket.has_ipv6:
        try:
            with socket.socket(socket.AF_INET6) as probe: probe.bind(("::1",0))
        except OSError:
            print("IPv6 loopback unavailable on this host; not verified")
        else:
            session(root,"::1")
    p,addr = start(root,limit=128)
    try:
        with socket.create_connection(addr,timeout=5) as conn:
            conn.sendall(b"x"*129+b"\n")
        assert b"request_too_large" in finish(p,1)
    finally:
        if p.poll() is None: p.kill(); p.wait()
    p,addr = start(root)
    try:
        with socket.create_connection(addr,timeout=5):
            then = time.monotonic()
            assert p.wait(timeout=25) == 1
            assert 10 < time.monotonic()-then < 24
        assert b"read_error" in p.stderr.read()
    finally:
        if p.poll() is None: p.kill(); p.wait()
    assert not list(Path(root).iterdir())
print("native loopback raw RPC, per-call auth, one peer, wildcard denial, oversize and idle timeout passed")
