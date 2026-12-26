#!/usr/bin/env python3
"""Actual preview-child wire regression with subprocess pipes."""
import json
from pathlib import Path
import subprocess
import sys
import queue
import threading

exe = str(Path(sys.argv[1]).resolve())
base = dict(seq=0, op="load", scene='{"version":1,"world":"0000000000000001","entities":[]}', frames=0, x=0, y=0)

def start():
    return subprocess.Popen([exe,"--sprout-preview-child"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

def line(value):
    return json.dumps(value, separators=(",",":")).encode() + b"\n"

def expect_failure(payload, complete=True):
    p = start()
    try:
        p.stdin.write(payload + (b"\n" if complete else b""))
        p.stdin.close()
        assert p.wait(timeout=10) != 0
        assert p.stdout.read() == b""
    finally:
        if p.poll() is None: p.kill()

expect_failure(b'{"seq":0}', complete=False)
expect_failure(line(dict(base, seq=1)).rstrip())
expect_failure(line(dict(base, scene="{}")).rstrip())
# Invalid UTF-8 cannot become lossy valid JSON.
expect_failure(b'{"seq":0,"op":"l\xffad"}')
# Reject duplicate keys before decoding.
expect_failure(line(base).rstrip()[:-1] + b',"seq":0}')

# Load succeeds before EOF; a replayed sequence cannot tick state.
p = start()
try:
    p.stdin.write(line(base))
    p.stdin.flush()
    results = queue.Queue()
    thread = threading.Thread(target=lambda: results.put(p.stdout.readline()), daemon=True)
    thread.start()
    reply = json.loads(results.get(timeout=10))
    assert reply["seq"] == 0 and reply["entity_count"] == 0 and reply["frame"] == 0
    p.stdin.write(line(dict(seq=0, op="tick", scene=None, frames=60, x=0, y=0)))
    p.stdin.flush()
    assert p.wait(timeout=10) != 0
    assert p.stdout.read() == b""
finally:
    if p.poll() is None: p.kill()
print("preview child strict UTF-8, malformed/duplicate/replayed messages and real EOF rejection verified")
