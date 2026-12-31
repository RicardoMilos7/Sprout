#!/usr/bin/env python3
"""Build a native Debian package without sudo or maintainer scripts.

No Linux signature is implied; the separately signed SHA256SUMS authenticates
all three platform downloads once they pass the clean-install gates.
"""
import argparse
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile

from stage import version


def dependencies(payload):
    # Do not let an installer accept an old glibc that cannot load its
    # program. Derive the minimum from the actual shipped ELF version needs;
    # deferred libraries (Vulkan/X11) and the linker are explicit runtime deps.
    versions=[];sonames=set()
    native = [*(payload/'bin').iterdir(),*(payload/'programs').iterdir(),payload/'toolchain/bin/carrot',payload/'lib/libwgpu_native.so',payload/'lib/libaccesskit-0.24.0.so']
    draco = payload/'toolchain/lib/libcarrot_draco.so'
    if draco.is_file(): native.append(draco)
    for f in native:
        info=subprocess.check_output(['readelf','--version-info',f],text=True)
        versions += [tuple(map(int,v.split('.'))) for v in re.findall(r'Name: GLIBC_(\d+\.\d+(?:\.\d+)?)',info)]
        dyn=subprocess.check_output(['readelf','-d',f],text=True)
        sonames.update(re.findall(r'\(NEEDED\).*?\[([^\]]+)\]',dyn))
    if not versions: raise ValueError('no native glibc version requirements found')
    deps=['build-essential','libc6 (>= '+'.'.join(map(str,max(versions)))+')','libstdc++6','libssl-dev',
          'zlib1g','libzstd1','libx11-6','libvulkan1']
    for lib,pkg in [('libz3.so.4','libz3-4'),('libxml2.so.2','libxml2'),('libedit.so.2','libedit2'),
                    ('libffi.so.8','libffi8'),('libtinfo.so.6','libtinfo6')]:
        if lib in sonames: deps.append(pkg)
    return ', '.join(deps)


def make(payload, output_dir, unsigned=False):
    payload = payload.resolve()
    marker = json.loads((payload/'sprout-install.json').read_text())
    if marker.get('schema') != 1 or marker.get('platform') != 'linux-x64' or marker.get('product') != 'Sprout Studio':
        raise ValueError('not a Linux x64 Sprout Studio SDK')
    v = version(marker['version'])
    out = output_dir.resolve()/f'sprout-studio-{v}-linux-x64{"-unsigned" if unsigned else ""}.deb'
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists() or out.is_symlink(): raise FileExistsError(out)
    with tempfile.TemporaryDirectory(prefix='.sprout-deb-',dir=out.parent) as temp:
        t = Path(temp); root = t/'data'
        installed = root/'opt/sprout-studio'
        shutil.copytree(payload, installed)
        for name in ('sprout','sprout-studio'):
            if not (installed/'bin'/name).is_file(): raise ValueError(f'missing launcher: {name}')
            link = root/'usr/bin'/name; link.parent.mkdir(parents=True,exist_ok=True)
            link.symlink_to('../../opt/sprout-studio/bin/'+name)
        control = root/'DEBIAN'; control.mkdir()
        (control/'control').write_text(
            f'Package: sprout-studio\nVersion: {v.replace("-","~",1)}\nArchitecture: amd64\n'
            'Section: devel\nPriority: optional\nMaintainer: Sprout contributors\n'
            'Homepage: https://github.com/RicardoMilos7/Sprout\n'
            f'Depends: {dependencies(installed)}\n'
            'Recommends: mesa-vulkan-drivers\nDescription: Sprout Studio and its pinned Carrot game SDK\n'
            ' Build and edit Sprout games, including native game code, offline.\n',encoding='utf-8')
        desktop = root/'usr/share/applications/org.sprout.Studio.desktop'
        desktop.parent.mkdir(parents=True)
        desktop.write_text('[Desktop Entry]\nType=Application\nName=Sprout Studio\n'
                           'Comment=Build and edit Sprout games\nExec=/usr/bin/sprout-studio\n'
                           'Terminal=false\nCategories=Development;IDE;\n',encoding='utf-8')
        # Users' projects and preferences are never part of this package, and
        # there are no post-install/remove scripts that could touch either.
        env = dict(os.environ, DPKG_DEB_THREADS_MAX='2')
        subprocess.run(['dpkg-deb','--build','--root-owner-group','-Zxz','-z3',root,t/'candidate.deb'],
                       check=True,env=env)
        os.link(t/'candidate.deb',out)
    return out


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('payload',type=Path);p.add_argument('output_dir',type=Path)
    p.add_argument('--unsigned',action='store_true',help='name the package as a rehearsal, whose checksum nobody signs')
    a=p.parse_args();print(make(a.payload,a.output_dir,a.unsigned))
