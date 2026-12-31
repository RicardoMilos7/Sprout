#!/usr/bin/env python3
"""Build a signed, notarized macOS disk image. Only --unsigned, for rehearsals, signs ad hoc."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess as sp
import tempfile

from stage import version
from archives import finalize
from notices import homebrew_notices, overview


def run(cmd): sp.run(cmd,check=True)
def read(cmd): return sp.check_output(cmd,text=True).strip()
def system(name): return name.startswith(('/usr/lib/','/System/Library/'))


def dependencies(binary):
    lines=read(['otool','-L',binary]).splitlines()[1:]
    return [s.strip().split(' (compatibility version',1)[0] for s in lines]


def resolve_import(ref,origin,executable,rpaths):
    """Use dyld's explicit origin/loader search; never Apple's fallback cwd."""
    def expand(v):
        if v=='@loader_path': return origin.parent
        if v.startswith('@loader_path/'): return origin.parent/v.removeprefix('@loader_path/')
        if v=='@executable_path': return executable.parent
        if v.startswith('@executable_path/'): return executable.parent/v.removeprefix('@executable_path/')
        if v.startswith('/'): return Path(v)
        return None
    if ref.startswith('@rpath/'):
        possibles={p.resolve() for base in rpaths if (p:=base/ref.removeprefix('@rpath/')).is_file()}
        if len(possibles)!=1: raise ValueError(f'cannot uniquely resolve {ref} of {origin}: {possibles}')
        return possibles.pop()
    p=expand(ref)
    if p is None: raise ValueError(f'unknown reference {ref} in {origin}')
    return p.resolve()


def link_closure(binaries,lib):
    """Replace build-machine absolute dependencies before signing. The original
    loader position and its parent's rpaths follow each copied library, so a
    nested Homebrew @loader_path resolves BEFORE it is moved into the app."""
    brew=Path(read(['brew','--prefix'])).resolve()
    selected={}; queue=[(b,b,b,()) for b in binaries]; done=set()
    for binary,origin,exe,parent_rpaths in queue:
        if binary in done: continue
        done.add(binary)
        ids=read(['otool','-D',origin]).splitlines()[1:] if binary.suffix=='.dylib' else []
        rpaths=list(parent_rpaths)
        for r in re.findall(r'cmd LC_RPATH\s+cmdsize \d+\s+path (.+?) \(offset',read(['otool','-l',origin])):
            if r.startswith(('/','@loader_path','@executable_path')):
                rpaths.append(resolve_import(r,origin,exe,()))
        for ref in dependencies(origin):
            if system(ref) or ref in ids: continue
            source=resolve_import(ref,origin,exe,rpaths)
            if not (source.is_relative_to(brew) or source.is_relative_to(lib)) or not source.is_file():
                raise ValueError(f'unapproved build-machine library {source}')
            homebrew_notices(source,brew,lib.parent)
            name=Path(ref).name; dest=lib/name
            if name in selected and selected[name]!=source: raise ValueError(f'conflicting {name}')
            if name not in selected:
                if dest.exists() and dest.resolve()!=source and hashlib.sha256(dest.read_bytes()).digest()!=hashlib.sha256(source.read_bytes()).digest():
                    raise ValueError(f'different libraries named {name}')
                if not dest.exists(): shutil.copy2(source,dest);dest.chmod(0o755)
                queue.append((dest,source,exe,tuple(rpaths)));selected[name]=source
            new='@loader_path/'+os.path.relpath(dest,binary.parent)
            if new!=ref: run(['install_name_tool','-change',ref,new,binary])
        if ids: run(['install_name_tool','-id','@rpath/'+binary.name,binary])
    for binary in done:
        for ref in dependencies(binary):
            if system(ref) or (binary.suffix=='.dylib' and ref=='@rpath/'+binary.name): continue
            if not ref.startswith('@loader_path/') or not (binary.parent/ref[len('@loader_path/'):]).resolve().is_file():
                raise ValueError(f'unrelocatable final binary {binary}: {ref}')
    return sorted(done)


def prepare(payload):
    # Do this on the build runner while exact Homebrew dependency bytes exist.
    binaries=[*payload.joinpath('bin').iterdir(), *payload.joinpath('programs').iterdir(),
              payload/'toolchain/bin/carrot', payload/'lib/libwgpu_native.dylib',payload/'lib/libaccesskit-0.24.0.dylib']
    draco = payload/'toolchain/lib/libcarrot_draco.dylib'
    if draco.is_file(): binaries.append(draco)
    link_closure(binaries, payload/'lib')
    overview(payload)  # with what Homebrew has just added
    # This launcher is later copied to Contents/MacOS without an SDK lib/
    # sibling: require all of its own imports to be Apple system libraries.
    if not all(system(r) for r in dependencies(payload/'bin/sprout-studio')):
        raise ValueError('bundle launcher unexpectedly needs non-system libraries')


def make(payload,out_dir,unsigned=False):
    marker=json.loads((payload/'sprout-install.json').read_text())
    if marker.get('platform')!='macos-arm64': raise ValueError('not an Apple Silicon SDK')
    v=version(marker['version']);identity=os.environ.get('SPROUT_MAC_IDENTITY','')
    # A specific configured Developer ID identity, never "-" (ad-hoc), which
    # Apple Silicon needs to run anything at all and only a rehearsal uses.
    if unsigned: identity='-'
    elif not re.fullmatch(r'[A-Fa-f0-9]{40}',identity): raise ValueError('a Developer ID Application certificate fingerprint is required')
    if not unsigned and not any(identity.upper() in line.upper() and 'Developer ID Application:' in line
               for line in read(['security','find-identity','-v','-p','codesigning']).splitlines()):
        raise ValueError('configured Developer ID Application identity is unavailable')
    profile=os.environ.get('SPROUT_NOTARY_PROFILE','')
    if not profile and not unsigned: raise ValueError('a configured notarytool keychain profile is required')
    out_dir.mkdir(parents=True,exist_ok=True)
    artifact=out_dir/f'sprout-studio-{v}-macos-arm64{"-unsigned" if unsigned else ""}.dmg'
    if artifact.exists() or artifact.is_symlink(): raise FileExistsError(artifact)
    with tempfile.TemporaryDirectory(dir=out_dir,prefix='.sprout-mac-') as name:
        work=Path(name);image=work/'image';app=image/'Sprout Studio.app';contents=app/'Contents'
        root=contents/'Resources/engine';shutil.copytree(payload,root)
        exe=contents/'MacOS/SproutStudio';exe.parent.mkdir(parents=True);shutil.copy2(root/'bin/sprout-studio',exe)
        (contents/'Info.plist').write_bytes(plistlib.dumps({'CFBundlePackageType':'APPL','CFBundleIdentifier':'org.sprout.Studio',
          'CFBundleName':'Sprout Studio','CFBundleExecutable':'SproutStudio','CFBundleVersion':v.split('-')[0],
          'CFBundleShortVersionString':v.split('-')[0],'NSHighResolutionCapable':True,'LSMinimumSystemVersion':'13.0'}))
        # Live game source compiles to user-owned, unsigned dylibs. Only the two
        # processes that deliberately load local game code get this entitlement.
        ent=work/'game-plugin.plist';ent.write_bytes(plistlib.dumps({'com.apple.security.cs.disable-library-validation':True}))
        natives=[*root.joinpath('bin').iterdir(),*root.joinpath('programs').iterdir(),
                 root/'toolchain/bin/carrot',root/'lib/libwgpu_native.dylib',root/'lib/libaccesskit-0.24.0.dylib',exe]
        # The hardened runtime loads only libraries of the same publisher, and ad hoc has none.
        sign=['codesign','--force','--sign',identity]
        if not unsigned: sign+=['--timestamp','--options','runtime']
        draco = root/'toolchain/lib/libcarrot_draco.dylib'
        if draco.is_file(): natives.append(draco)
        closed=link_closure(natives,root/'lib')
        # The newest actual deployment minimum across editor/compiler/providers
        # governs this bundle, not a guessed macOS version.
        minima=[]
        for binary in closed:
            info=read(['xcrun','vtool','-show-build',binary])
            found=re.findall(r'^\s*minos (\d+(?:\.\d+){1,2})\s*$',info,re.M)
            if not found: raise ValueError(f'no macOS deployment minimum in {binary}')
            minima.extend(tuple(map(int,v.split('.'))) for v in found)
        plist=contents/'Info.plist';data=plistlib.loads(plist.read_bytes())
        data['LSMinimumSystemVersion']='.'.join(map(str,max(minima)));plist.write_bytes(plistlib.dumps(data))
        for binary in closed:
            extra=['--entitlements',ent] if binary.parent==root/'programs' else []
            run([*sign,*extra,binary]);run(['codesign','--verify','--strict',binary])
        finalize(root)
        run([*sign,app]);run(['codesign','--verify','--deep','--strict',app])
        (image/'Applications').symlink_to('/Applications',target_is_directory=True)
        dmg=work/'candidate.dmg'
        run(['hdiutil','create','-quiet','-format','UDZO','-fs','HFS+','-volname','Sprout Studio','-srcfolder',image,dmg])
        if not unsigned:
            run([*sign,dmg])
            result=json.loads(read(['xcrun','notarytool','submit',dmg,'--keychain-profile',profile,'--wait','--timeout','45m','--output-format','json']))
            if result.get('status')!='Accepted': raise ValueError(f'notarization was not accepted: {result.get("status")}')
            run(['xcrun','stapler','staple',dmg]);run(['xcrun','stapler','validate',dmg])
            run(['codesign','--verify','--strict',dmg])
        os.link(dmg,artifact)
    return artifact


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('payload',type=Path);p.add_argument('out',nargs='?',type=Path);p.add_argument('--prepare',action='store_true')
    p.add_argument('--unsigned',action='store_true',help='a rehearsal image that no release step accepts')
    a=p.parse_args()
    if a.prepare: prepare(a.payload.resolve())
    elif a.out: print(make(a.payload.resolve(),a.out.resolve(),a.unsigned))
    else: p.error('supply an output directory or --prepare')
