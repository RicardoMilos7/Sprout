#!/usr/bin/env python3
"""Real GPU RGBA pixel oracle for the private image tool, no project writes.

Set the same CARROT_WGPU_LIBRARY / backend env used by the renderer oracle.
This test deliberately requires a real provider; a scene hash is not a pass.
"""
import base64
import binascii
import json
import os
from pathlib import Path
import queue
import secrets
import struct
import subprocess
import sys
import tempfile
import threading
import zlib

EXE = str(Path(sys.argv[1]).resolve())
TOKEN = secrets.token_hex(32)

def png_pixels(encoded):
    data = base64.b64decode(encoded, validate=True)
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    pos=8; chunks=[]
    while pos < len(data):
        n = struct.unpack_from(">I",data,pos)[0]
        kind = data[pos+4:pos+8]; payload = data[pos+8:pos+8+n]
        crc = struct.unpack_from(">I",data,pos+8+n)[0]
        assert binascii.crc32(kind+payload)&0xffffffff == crc
        pos+=n+12
        if kind == b"IHDR":
            w,h,depth,color,compression,filt,interlace=struct.unpack(">IIBBBBB",payload)
            assert (depth,color,compression,filt,interlace)==(8,6,0,0,0)
        elif kind == b"IDAT": chunks.append(payload)
        elif kind == b"IEND": break
    pix=zlib.decompress(b"".join(chunks)); assert len(pix)==h*(w*4+1)
    rows=[]; previous=bytearray(w*4)
    for y in range(h):
        f=pix[y*(w*4+1)]; row=bytearray(pix[y*(w*4+1)+1:(y+1)*(w*4+1)])
        for i in range(len(row)):
            a=row[i-4] if i>=4 else 0; b=previous[i]; c=previous[i-4] if i>=4 else 0
            if f==1: p=a
            elif f==2: p=b
            elif f==3: p=(a+b)//2
            elif f==4:
                t=a+b-c; pa,pb,pc=abs(t-a),abs(t-b),abs(t-c)
                p=a if pa<=pb and pa<=pc else b if pb<=pc else c
            else:
                assert f==0; p=0
            row[i]=(row[i]+p)&255
        rows.append(row); previous=row
    return w,h,b"".join(rows)

class Client:
    def __init__(self, path, mcp=False, extra_env=None):
        env=dict(os.environ,SPROUT_REMOTE_TOKEN=TOKEN,SPROUT_REMOTE_CLIENT_TOKEN=TOKEN)
        if extra_env: env.update(extra_env)
        self.mcp=mcp
        cmd=[EXE,"remote","--enable","--project-root",path]+(["--mcp-stdio"] if mcp else [])
        self.p=subprocess.Popen(cmd,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.q=queue.Queue(); self.seq=0
        threading.Thread(target=self.read,daemon=True).start()
        if mcp:
            self.req("initialize",dict(protocolVersion="2024-11-05",capabilities={},clientInfo={"name":"image-probe","version":"1"}))
            self.send({"jsonrpc":"2.0","method":"notifications/initialized"})
    def read(self):
        for line in self.p.stdout: self.q.put(line)
        self.q.put(None)
    def send(self,value):
        self.p.stdin.write(json.dumps(value).encode()+b"\n"); self.p.stdin.flush()
    def req(self,method,params):
        self.seq+=1
        self.send(dict(jsonrpc="2.0",id=self.seq,method=method,params=params))
        line=self.q.get(timeout=30)
        assert line is not None, "GPU preview process ended before its response"
        assert TOKEN.encode() not in line
        data=json.loads(line); assert data["id"]==self.seq
        return data
    def tool(self,name,params=None):
        params=dict(params or {})
        if self.mcp:
            return self.req("tools/call",dict(name=name,arguments=params))
        params["auth_token"]=TOKEN
        return self.req(name,params)
    def close(self):
        self.p.stdin.close(); assert self.p.wait(timeout=10)==0
        assert TOKEN.encode() not in self.p.stderr.read()
        assert self.q.get(timeout=10) is None
    def kill(self):
        if self.p.poll() is None: self.p.kill(); self.p.wait()

def verify(encoded,center):
    w,h,raw=png_pixels(encoded)
    assert (w,h)==(32,24)
    fg=(120,221,186,255); bg=(18,32,42,255)
    for y in range(h):
        for x in range(w):
            expect=fg if (center-3<=x<center+3 and 5<=y<11) or (x<3 and y<3) else bg
            offset=(y*w+x)*4
            assert tuple(raw[offset:offset+4])==expect, (x,y,tuple(raw[offset:offset+4]),expect)

def scene(c):
    for id,x,y in [(1,10,8),(2,0,0)]:
        result=c.tool("scene.dispatch",dict(method="create_entity",params=dict(id=f"{id:016x}",name="Marker",parent=None,position=dict(x=x,y=y,z=0))))
        assert "result" in result,result

with tempfile.TemporaryDirectory() as path:
    c=Client(path)
    try:
        scene(c)
        before=c.tool("scene.preview_image",dict(width=32,height=24))
        assert "result" in before,before
        shot=before["result"]; assert shot["drawn"]==2 and shot["entity_count"]==2 and shot["kind"]=="authored_2d_gpu_preview"
        verify(shot["png_base64"],10)
        print("actual GPU adapter:",shot["adapter"],"software:",shot["software"])
        assert "result" in c.tool("preview.start")
        assert "result" in c.tool("preview.input",dict(x=1,y=0))
        assert "result" in c.tool("preview.step",dict(count=60))
        moved=c.tool("scene.preview_image",dict(width=32,height=24,source="preview"))
        verify(moved["result"]["png_base64"],12)
        restored=c.tool("scene.preview_image",dict(width=32,height=24,source="edit"))
        assert restored["result"]["png_base64"]==shot["png_base64"]
        assert c.tool("scene.preview_image",dict(width=257,height=24))["error"]["data"]["code"]=="preview_image_bounds"
        c.close()
    finally: c.kill()
    c=Client(path,mcp=True)
    try:
        scene(c)
        image=c.tool("scene.preview_image",dict(width=32,height=24))["result"]
        assert not image["isError"] and image["content"][0]["mimeType"]=="image/png"
        verify(image["content"][0]["data"],10)
        c.close()
    finally: c.kill()
    c=Client(path,extra_env={"CARROT_WGPU_LIBRARY":str(Path(path)/"missing-wgpu-provider")})
    try:
        unavailable=c.tool("scene.preview_image",dict(width=32,height=24))
        assert unavailable["error"]["data"]["code"]=="gpu_unavailable", unavailable
        assert c.tool("scene.snapshot")["result"]["entity_count"]==0
        c.close()
    finally: c.kill()
    assert not list(Path(path).iterdir())
print("3072 exact RGBA pixels across raw, simulated, restored and MCP frames; unavailable provider explicit")
