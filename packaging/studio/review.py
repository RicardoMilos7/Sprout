#!/usr/bin/env python3
"""List what a Studio SDK distributes, for the owner's review. It decides nothing.

Every native file with its size, digest and the system libraries it asks for, and
every notice beside it. `notices/DISTRIBUTION.md` is written by a person who read this.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import shutil
import subprocess as sp

from notices import digest
from windows_runtime import imports

MAGIC=(b'MZ',b'\x7fELF',b'!<arch>\n',b'\xcf\xfa\xed\xfe',b'\xca\xfe\xba\xbe')


def natives(root):
    """By their first bytes, so that no name hides one."""
    found=[]
    for f in sorted(root.rglob('*')):
        if f.is_file() and not f.is_symlink():
            with f.open('rb') as file: head=file.read(8)
            if head.startswith(MAGIC): found.append(f)
    return found


def needs(binary,platform):
    if binary.suffix in ('.a','.lib'): return ['static library']
    if platform=='windows-x64': return imports(binary)
    tool,args,pattern={'linux-x64':('readelf',['-d'],r'\(NEEDED\).*?\[([^\]]+)\]'),
                       'macos-arm64':('otool',['-L'],r'^\s+(\S+) \(compatibility')}[platform]
    if not shutil.which(tool): return [f'not read: no {tool} here']
    out=sp.check_output([tool,*args,binary],text=True,errors='replace')
    return sorted(set(re.findall(pattern,out,re.M|re.I)),key=str.lower) or ['nothing']


def report(root):
    m=json.loads((root/'sprout-install.json').read_text(encoding='utf-8'));platform=m['platform']
    lines=[f'# Sprout Studio {m["version"]} for {platform}: what it distributes','',
           f'Sprout `{m["engineCommit"][:12]}`, Carrot {m["compilerVersion"]} `{m["compilerCommit"][:12]}`, LLVM {m["llvmVersion"]}.',
           '','## Native files','','| File | MB | SHA-256 | Asks the system for |','| --- | --- | --- | --- |']
    for f in natives(root):
        lines.append(f'| `{f.relative_to(root).as_posix()}` | {f.stat().st_size/1e6:.1f} | `{digest(f)[:16]}` | {", ".join(needs(f,platform))} |')
    lines+=['','## Notices of parts','','| Part | File |','| --- | --- |']
    for row in json.loads((root/'licenses/sources.json').read_text(encoding='utf-8')):
        lines.append(f'| {row["component"]} | `{row["file"]}` |')
    for name in ('llvm','rust','homebrew'):
        for f in sorted((root/'licenses'/name).rglob('*')):
            if f.is_file(): lines.append(f'| {name} | `{f.relative_to(root).as_posix()}` |')
    crates=defaultdict(set)
    for row in json.loads((root/'licenses/cargo.json').read_text(encoding='utf-8')):
        crates[row['licenseExpression'] or 'none stated'].add(f'{row["crate"]} {row["version"]}')
    lines+=['','## Rust crates in the compiler','','| License they state | Crates |','| --- | --- |']
    lines+=[f'| {k} | {", ".join(sorted(v))} |' for k,v in sorted(crates.items())]
    return '\n'.join(lines)+'\n'


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('root',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args()
    with a.output.open('x',encoding='utf-8',newline='\n') as f: f.write(report(a.root.resolve()))
    print(a.output)
