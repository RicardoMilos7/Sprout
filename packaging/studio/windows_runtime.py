"""The part of the Visual C++ runtime that a new Windows does not have."""
import os
from pathlib import Path
import struct

NAME='vcruntime140.dll'
# Beside the programs, the graphics and accessibility libraries, and the compiler.
PLACES=('programs','lib','toolchain/bin')
EXTRA=('vcruntime','msvcp','concrt','vcomp','msvcr')


def imports(path):
    """The libraries that a 64-bit Windows program or library loads with itself."""
    data=path.read_bytes()
    pe=struct.unpack_from('<I',data,0x3c)[0]
    if data[:2]!=b'MZ' or data[pe:pe+4]!=b'PE\0\0': raise ValueError(f'not a Windows binary: {path}')
    count,size=struct.unpack_from('<H',data,pe+6)[0],struct.unpack_from('<H',data,pe+20)[0]
    head=pe+24
    if struct.unpack_from('<H',data,head)[0]!=0x20b: raise ValueError(f'not a 64-bit binary: {path}')
    sections=[struct.unpack_from('<IIII',data,head+size+40*i+8) for i in range(count)]

    def at(rva):
        for virtual,start,raw,offset in sections:
            if start<=rva<start+max(virtual,raw): return offset+rva-start
        raise ValueError(f'bad address in {path}')

    table=struct.unpack_from('<I',data,head+112+8)[0]
    names=[]
    if table:
        row=at(table)
        while (name:=struct.unpack_from('<I',data,row+12)[0]):
            begin=at(name);names.append(data[begin:data.index(b'\0',begin)].decode('ascii'));row+=20
    return sorted(set(names),key=str.lower)


def find():
    """Microsoft's copy to pass on, never the one that this computer uses."""
    if (at:=os.environ.get('VCToolsRedistDir')): kits=[Path(at)]
    else:
        kits=[]
        for name in ('ProgramFiles','ProgramFiles(x86)'):
            if (at:=os.environ.get(name)): kits+=Path(at).glob('Microsoft Visual Studio/2*/*/VC/Redist/MSVC/1*')
    # By number: 14.100 is newer than 14.44.
    number=lambda kit: [int(n) for n in kit.name.split('.') if n.isdigit()]
    for kit in sorted(kits,key=number,reverse=True):
        for f in sorted(kit.glob('x64/*.CRT/'+NAME)): return f
    raise ValueError(f'{NAME} to pass on was not found; install the Visual C++ build tools')


def check(root):
    """A package may not lean on a runtime that only a developer's computer has."""
    for f in sorted(root.rglob('*')):
        if f.suffix.lower() not in ('.exe','.dll') or not f.is_file(): continue
        beside={x.name.lower() for x in f.parent.iterdir()}
        for name in imports(f):
            if name.lower().startswith(EXTRA) and name.lower() not in beside:
                raise ValueError(f'{f.relative_to(root).as_posix()} needs {name}, which a new Windows does not have')
