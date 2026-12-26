"""Generate two original CC0-1.0 GLBs. No downloads or external textures."""
import json, struct, zlib
from pathlib import Path
out=Path(__file__).parent
def chunk(tag,b):
    return struct.pack('>I',len(b))+tag+b+struct.pack('>I',zlib.crc32(tag+b)&0xffffffff)
def png():
    # 2x2 RGBA; red/green above blue/transparent, original fixture.
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',2,2,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(bytes([0,255,0,0,255,0,255,0,255,0,0,0,255,255,0,0,0,0])))+chunk(b'IEND',b'')
for rich in (False,True):
    streams=[struct.pack('<9f',0,0,0,1,0,0,0,1,0)]
    if rich: streams.extend([struct.pack('<9f',0,1,0,0,1,0,0,1,0),struct.pack('<6f',0,0,1,0,0,1),png()])
    views=[];buf=b''
    for data in streams:
        views.append({'buffer':0,'byteOffset':len(buf),'byteLength':len(data)})
        buf+=data;buf+=bytes(-len(buf)%4)
    attrs={'POSITION':0}
    acc=[{'bufferView':0,'componentType':5126,'count':3,'type':'VEC3','min':[0,0,0],'max':[1,1,0]}]
    material={'pbrMetallicRoughness':{'baseColorFactor':[1,1,1,1],'roughnessFactor':0.7,'metallicFactor':0.1}}
    doc={'asset':{'version':'2.0'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'mesh':0}],
         'meshes':[{'primitives':[{'attributes':attrs,'material':0}]}],'materials':[material],
         'buffers':[{'byteLength':len(buf)}],'bufferViews':views,'accessors':acc}
    if rich:
        attrs.update({'NORMAL':1,'TEXCOORD_0':2})
        for i,k in ((1,'VEC3'),(2,'VEC2')):acc.append({'bufferView':i,'componentType':5126,'count':3,'type':k})
        material['pbrMetallicRoughness']['baseColorTexture']={'index':0}
        doc['images']=[{'bufferView':3,'mimeType':'image/png'}];doc['textures']=[{'source':0,'sampler':0}]
        doc['samplers']=[{'magFilter':9728,'minFilter':9728,'wrapS':33071,'wrapT':33071}]
    js=json.dumps(doc,separators=(',',':')).encode();js+=b' '*(-len(js)%4)
    b=struct.pack('<4sII',b'glTF',2,28+len(buf)+len(js))+struct.pack('<I4s',len(js),b'JSON')+js+struct.pack('<I4s',len(buf),b'BIN\0')+buf
    (out/('rich.glb' if rich else 'plain.glb')).write_bytes(b);print(rich,len(b))
