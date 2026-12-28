#!/usr/bin/env python3
"""Deterministic DAP *test* backend for the real carrot dap transport, not LLDB."""
import json
import sys


class Adapter:
    def __init__(self):
        self.sequence = 0
        self.source = ""
        self.line = 0

    def send(self, **msg):
        self.sequence += 1
        data = json.dumps(dict(seq=self.sequence, **msg), separators=(",", ":")).encode()
        sys.stdout.buffer.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
        sys.stdout.buffer.flush()

    def reply(self, request, **body):
        self.send(type="response", command=request["command"], request_seq=request["seq"], success=True, body=body)

    def serve(self):
        src = sys.stdin.buffer
        while raw := src.readline():
            key, _, length = raw.decode().strip().partition(":")
            if key.lower() != "content-length":
                raise ValueError(f"Bad header: {key}")
            assert src.readline().strip() == b""
            request = json.loads(src.read(int(length)))
            cmd, args = request["command"], request.get("arguments", {})
            if cmd == "initialize":
                self.reply(request, supportsConfigurationDoneRequest=True, __lldb={"opaque": [True]})
            elif cmd == "attach":
                assert isinstance(args.get("pid"), int) and args["pid"] > 0
                self.reply(request)
                self.send(type="event", event="initialized")
            elif cmd == "setBreakpoints":
                self.source = args["source"]["path"]
                self.line = args["breakpoints"][0]["line"]
                self.reply(request, breakpoints=[dict(verified=True, line=self.line, id=1)])
            elif cmd == "configurationDone":
                self.reply(request)
                self.send(type="event", event="stopped", body=dict(threadId=7, reason="breakpoint", allThreadsStopped=True))
            elif cmd == "stackTrace":
                assert args["threadId"] == 7
                self.reply(request, stackFrames=[dict(id=11, name="main", source=dict(path=self.source), line=self.line, column=1)])
            elif cmd == "scopes":
                assert args["frameId"] == 11
                self.reply(request, scopes=[dict(name="Locals", variablesReference=18, expensive=False)])
            elif cmd == "variables":
                assert args["variablesReference"] == 18
                self.reply(request, variables=[dict(name="sap", value="41", variablesReference=0, type="i32")])
            else:
                self.reply(request)
                if cmd == "disconnect":
                    return


if __name__ == "__main__":
    Adapter().serve()
