"""Collect original notices from the exact files/sources used in a Studio SDK.

An inventory is evidence of included bytes, not a grant of rights. Release
assembly also requires the owner's reviewed distribution record for the
compiler and third-party native binaries; never assign an inferred license.
"""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess as sp
from draco import NAMES as DRACO_NAMES

NATIVE={'carrot':'toolchain/LICENSE',
        'jolt-mit':'packages/physics/licenses/Jolt-MIT.txt',
        'wgpu-mit':'toolchain/packages/gpu/native/LICENSE.MIT',
        'wgpu-apache':'toolchain/packages/gpu/native/LICENSE.APACHE',
        'webgpu-c':'toolchain/packages/gpu/native/LICENSE.webgpu',
        'accesskit-c':'toolchain/packages/radish/native/LICENSE.accesskit',
        'accesskit-chromium':'packages/export/src/licenses/AccessKit-chromium.txt',
        'carrot-sans':'toolchain/packages/fonts/LICENSE-INTER.txt',
        'carrot-mono':'toolchain/packages/fonts/LICENSE-DEJAVU.txt',
        'unicode-data':'toolchain/packages/unicode/LICENSE-UNICODE.txt'}
# What the text of each notice above says: (what it is, license).
TERMS={'sprout-engine':('Sprout: engine, Studio, command line and templates','MIT'),
       'carrot':('Carrot: compiler, standard library and packages','MIT'),
       'jolt-mit':('Jolt Physics','MIT'),
       'wgpu-mit':('wgpu-native, either of two licenses','MIT'),
       'wgpu-apache':('wgpu-native, either of two licenses','Apache-2.0'),
       'webgpu-c':('WebGPU C declarations','BSD-3-Clause'),
       'accesskit-c':('AccessKit: screen readers','MIT'),
       'accesskit-chromium':('AccessKit: parts from Chromium','BSD-3-Clause'),
       'carrot-sans':('Inter, the font Carrot Sans','OFL-1.1'),
       'carrot-mono':('DejaVu, the font Carrot Mono','Bitstream-Vera'),
       'unicode-data':('Unicode tables','Unicode-3.0')}
DRACO_NOTICES={'draco-license':'toolchain/lib/LICENSE-DRACO','draco-notice':'toolchain/lib/NOTICE-DRACO.md'}
TERMS.update({'draco-license':('draco-core native geometry decoder','Apache-2.0'),
              'draco-notice':('Carrot Draco bridge and original dependency notice','MIT / Apache-2.0')})
DXC_NOTICES={'dxc-ms':'LICENSE-MS.txt','dxc-llvm':'LICENSE-LLVM.txt','dxc-mit':'LICENSE-MIT.txt'}
TERMS.update({'dxc-ms':('Microsoft DirectX Shader Compiler and validator, official binaries','Microsoft binary distribution terms'),
              'dxc-llvm':('DirectX Shader Compiler LLVM components','UIUC'),
              'dxc-mit':('DirectX Shader Compiler MIT components','MIT')})
TRIPLES={'linux-x64':'x86_64-unknown-linux-gnu','macos-arm64':'aarch64-apple-darwin','windows-x64':'x86_64-pc-windows-msvc'}


def digest(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()


def required(p):
    if not p.is_file() or p.is_symlink() or not p.stat().st_size:
        raise ValueError(f'not a nonempty regular notice: {p}')
    return p


def files(directory):
    """Include license bundles, credit/notice supplements and explicit texts."""
    if not directory.is_dir(): return []
    accepted=[]
    for f in sorted(directory.iterdir()):
        if not re.match(r'^(LICEN[SC]ES?|COPYING|COPYRIGHT|NOTICES?|AUTHORS|UNLICENSE|COPYLEFT)(?:[._ -]|$)',f.name,re.I): continue
        if f.is_file() and not f.is_symlink(): accepted.append(f)
        elif f.is_dir() and not f.is_symlink(): accepted.extend(x for x in sorted(f.rglob('*')) if x.is_file() and not x.is_symlink())
    return accepted


def copy_notice(source,dest):
    required(source);dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():
        if digest(dest)!=digest(source): raise ValueError(f'conflicting notice at {dest}')
    else: shutil.copyfile(source,dest)


def source_paths(root, strict=False):
    existing=[('sprout-engine','LICENSE')] if strict or (root/'LICENSE').exists() else []
    dxc = root/'programs'
    extra = []
    if (dxc/'dxcompiler.dll').exists() or (dxc/'dxil.dll').exists():
        for dll in ('dxcompiler.dll', 'dxil.dll'):
            required(dxc/dll)
        extra = [(key, 'programs/'+name) for key, name in DXC_NOTICES.items()]
    codec = root/'toolchain/lib'
    providers = [codec/name for name in DRACO_NAMES.values() if (codec/name).exists()]
    if providers:
        if len(providers) != 1: raise ValueError('mixed native Draco target providers')
        required(providers[0])
        extra.extend(DRACO_NOTICES.items())
    return dict([*existing,*NATIVE.items(),*extra])


def first_party(root,strict=False):
    inventory=[]
    for key,path in source_paths(root,strict).items():
        source=required(root/path);dest=root/'licenses'/key/source.name
        copy_notice(source,dest)
        inventory.append({'component':key,'source':path,'file':dest.relative_to(root).as_posix(),'sha256':digest(dest)})
    index=root/'licenses'/'sources.json'
    index.write_text(json.dumps(inventory,indent=2)+'\n',encoding='utf-8')
    return inventory


def inherited_notice(p,packages):
    # Some published workspace member crates omit the repository-level license
    # (notably inkwell_internals). Accept a parent crate's actual bytes ONLY
    # when the locked Cargo archives identify the very same Git tree,
    # repository, license expression and actual ancestor path in that tree.
    def vcs(info):
        f=Path(info['manifest_path']).parent/'.cargo_vcs_info.json'
        if not f.is_file(): return None
        row=json.loads(f.read_text()); sha=row.get('git',{}).get('sha1','')
        if not re.fullmatch('[a-f0-9]{40}',sha): return None
        return sha,Path(row['path_in_vcs'])
    a=vcs(p)
    if a is None or not p.get('repository') or not p.get('license'): return []
    choices=[]
    for parent in packages:
        if parent['id']==p['id'] or not parent['source'] or parent.get('repository')!=p['repository'] or parent.get('license')!=p['license']: continue
        b=vcs(parent)
        if b is None or b[0]!=a[0] or a[1]==b[1] or not a[1].is_relative_to(b[1]): continue
        directory=Path(parent['manifest_path']).parent
        original=files(directory)
        if original: choices.append((len(b[1].parts),directory,original))
    if not choices: return []
    _,directory,original=max(choices,key=lambda x:x[0])
    return [(f,Path('upstream-workspace')/f.relative_to(directory)) for f in original]


def rust_notices(root,carrot,platform):
    """Only direct/transitive normal runtime edges of the actual driver target;
    do not accidentally interpret a proc-macro's SPDX ID as an actual notice."""
    triple=TRIPLES[platform]
    # The graphics library is built from the same workspace.
    providers=['-p','carrot_driver','-p','carrot_gpu_provider']
    if (root/'toolchain/lib'/DRACO_NAMES[platform]).is_file():
        providers.extend(['-p','carrot_draco_provider'])
    listing=sp.check_output(['cargo','tree','--locked','--offline','--target',triple,*providers,
                             '--edges','normal','--prefix','none','--format','{p}'],cwd=carrot,text=True)
    selected={tuple(m.groups()) for line in listing.splitlines() if
              (m:=re.match(r'^([A-Za-z0-9_-]+) v([^ ]+)(?: |$)',line))}
    meta=json.loads(sp.check_output(['cargo','metadata','--locked','--offline','--format-version','1','--filter-platform',triple],cwd=carrot))
    records=[]
    for p in meta['packages']:
        key=(p['name'],p['version'])
        if key not in selected or not p['source']: continue
        src=Path(p['manifest_path']).resolve().parent
        sources=files(src)
        if p.get('license_file'):
            f=(src/p['license_file']).resolve()
            if not f.is_relative_to(src): raise ValueError(f'crate notice escapes its package: {key}')
            sources.append(required(f))
        extra=root/'packaging/studio/notices/crates'/'-'.join(key)
        originals=[(f,f.relative_to(src)) for f in sorted(set(sources))]
        if not originals: originals=inherited_notice(p,meta['packages'])
        originals.extend((f,Path('supplement')/f.relative_to(extra)) for f in files(extra))
        if not originals: raise ValueError(f'no notice for bundled Cargo dependency {key}')
        for f,relative in originals:
            dest=root/'licenses/cargo'/'-'.join(key)/relative
            copy_notice(f,dest)
            records.append({'crate':key[0],'version':key[1],'licenseExpression':p.get('license'),
                            'file':dest.relative_to(root).as_posix(),'sha256':digest(dest)})
    if not records: raise ValueError('empty compiler dependency notice graph')
    (root/'licenses/cargo.json').write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8')
    return records


def rust_std_notices(root,carrot):
    # The Rust standard library is linked into carrot; Cargo's graph does
    # not list it. Keep the actual compiler distribution's copyright bill.
    sysroot=Path(sp.check_output(['rustc','--print','sysroot'],cwd=carrot,text=True).strip())
    docs=sysroot/'share/doc/rust'
    inventory=required(docs/'COPYRIGHT-library.html')
    copy_notice(inventory,root/'licenses/rust/COPYRIGHT-library.html')
    listed=sorted((docs/'licenses').glob('*.txt'))
    if not listed: raise ValueError('Rust standard library original license texts missing')
    for f in listed: copy_notice(f,root/'licenses/rust/licenses'/f.name)


def llvm_notices(root,prefix,platform):
    approved=root/'packaging/studio/notices/llvm'/platform
    sources=[*files(prefix),*files(prefix/'share/doc/llvm'),*files(approved)]
    if platform=='linux-x64':
        # apt.llvm.org packages contain the exact Debian distribution's
        # multi-component copyright inventory in the installed prefix.
        for name in ['llvm-23','libllvm23','libllvm23.1','libpolly-23-dev']:
            f=prefix.parent.parent/'share/doc'/name/'copyright'
            if f.is_file():
                sources.append(f)
                # The Debian inventory includes LLVM's exceptions, and names
                # shared complete license texts separately under /usr/share.
                for name in re.findall(r'/usr/share/common-licenses/([A-Za-z0-9._+-]+)',f.read_text()):
                    sources.append(required(Path('/usr/share/common-licenses')/name))
    if not sources: raise ValueError('exact LLVM distribution notices missing; supply the reviewed per-platform supplemental notices')
    for f in sorted(set(sources)):
        # Different release components sometimes use the same filename.
        dest=root/'licenses/llvm'/(digest(f)[:12]+'-'+f.name)
        copy_notice(f,dest)


def overview(root):
    """licenses/README.md: every part of this package, its license and its text."""
    base=root/'licenses'
    link=lambda f: f'[{f.name}]({f.relative_to(base).as_posix()})'
    texts=lambda d: ', '.join(link(f) for f in sorted(d.rglob('*')) if f.is_file())
    lines=['# Licenses in this package','','Sprout is under the MIT License. It brings the work of others, under these terms.','',
           '| Part | License | Text |','| --- | --- | --- |']
    for row in json.loads((base/'sources.json').read_text(encoding='utf-8')):
        name,terms=TERMS[row['component']]
        lines.append(f'| {name} | {terms} | {link(root/row["file"])} |')
    if (base/'llvm').is_dir():
        lines.append(f'| LLVM, in the compiler | Apache-2.0 WITH LLVM-exception, and what its files name | {texts(base/"llvm")} |')
    if (base/'rust').is_dir():
        lines.append(f'| Rust standard library, in the compiler | MIT OR Apache-2.0, and what its list names | {link(base/"rust/COPYRIGHT-library.html")} |')
    for keg in sorted((base/'homebrew').glob('*')):
        lines.append(f'| {keg.name} | See its text | {texts(keg)} |')
    if (root/'lib/vcruntime140.dll').is_file():
        lines.append('| Visual C++ runtime, `vcruntime140.dll` | Microsoft Visual Studio terms | [Microsoft](https://learn.microsoft.com/visualstudio/releases/2022/redistribution) |')
    if (base/'cargo.json').is_file():
        crates={}
        for row in json.loads((base/'cargo.json').read_text(encoding='utf-8')):
            key=(row['crate'],row['version'],row['licenseExpression'] or 'See its text')
            crates.setdefault(key,[]).append(link(root/row['file']))
        lines+=['','## Rust crates in the compiler and the graphics library','','| Crate | License | Text |','| --- | --- | --- |']
        lines+=[f'| {n} {v} | {terms} | {", ".join(found)} |' for (n,v,terms),found in sorted(crates.items())]
    lines+=['','Sample pictures, sounds and models are listed in [docs/third-party-notices.md](../docs/third-party-notices.md).','']
    (base/'README.md').write_text('\n'.join(lines),encoding='utf-8',newline='\n')


def homebrew_notices(source,brew,root):
    """Every copied Homebrew dylib identifies its real Cellar keg. Preserve
    notices even when two versions of the same formula are installed."""
    if not source.is_relative_to(brew/'Cellar'): return
    parts=source.relative_to(brew/'Cellar').parts
    if len(parts)<3: raise ValueError(f'not a Homebrew keg: {source}')
    formula,version=parts[:2];keg=brew/'Cellar'/formula/version
    supplement=root/'packaging/studio/notices/homebrew'/(formula+'-'+version)
    sources=[*files(keg),*files(keg/'share/doc'/formula),*files(supplement)]
    if not sources: raise ValueError(f'missing notices for shipped Homebrew {formula} {version}')
    for f in sorted(set(sources)):
        dest=root/'licenses/homebrew'/(formula+'-'+version)/(digest(f)[:12]+'-'+f.name)
        copy_notice(f,dest)
