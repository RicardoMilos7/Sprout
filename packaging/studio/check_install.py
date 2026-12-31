#!/usr/bin/env python3
"""Clean-runner acceptance for an installed Studio SDK, not a source checkout.

Checks that installed compiler/engine suffice to build a new game and exercise
Studio's child crash + Play controls. --windows also presents real GPU frames.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from archives import PORTABLE_ENGINE, qualify, verify


def run(cmd,cwd,env):
    p=subprocess.run(cmd,cwd=cwd,env=env,capture_output=True,text=True,timeout=900)
    if p.returncode:
        raise RuntimeError(f'{Path(str(cmd[0])).name} {cmd[1:]} failed ({p.returncode}):\n{p.stdout[-2000:]}\n{p.stderr[-3000:]}')
    return p.stdout+'\n'+p.stderr


def verify_notices(root):
    from notices import TERMS, source_paths
    listed=(root/'licenses/README.md').read_text(encoding='utf-8')
    known=source_paths(root, strict=True)
    for key in known:
        name,terms=TERMS[key]
        if f'| {name} | {terms} |' not in listed: raise ValueError(f'licenses/README.md does not list {name}')
    for link in re.findall(r'\]\((?!https:)([^)]+)\)',listed):
        if not (root/'licenses'/link).is_file(): raise ValueError(f'licenses/README.md names a missing file: {link}')
    rows=json.loads((root/'licenses/sources.json').read_text())
    if not isinstance(rows,list) or len(rows)!=len(known) or {r.get('component') for r in rows}!=set(known):
        raise ValueError('incomplete original-notice manifest')
    for row in rows:
        key=row['component']; source=Path(known[key]); artifact=Path('licenses')/key/source.name
        if row.get('source')!=source.as_posix() or row.get('file')!=artifact.as_posix():
            raise ValueError(f'wrong installed notice path: {key}')
        original=(root/source).read_bytes()
        if not original or (root/artifact).read_bytes()!=original or hashlib.sha256(original).hexdigest()!=row.get('sha256'):
            raise ValueError(f'missing or changed installed notice: {key}')
    if not (root/'licenses/rust/COPYRIGHT-library.html').is_file() or not (root/'licenses/llvm').is_dir():
        raise ValueError('missing native toolchain notices')
    records=json.loads((root/'licenses/cargo.json').read_text())
    if not records: raise ValueError('no Cargo notices')
    for row in records:
        f=Path(row['file'])
        if f.is_absolute() or '..' in f.parts or not f.is_relative_to(Path('licenses/cargo')): raise ValueError('unexpected Cargo notice path')
        if hashlib.sha256((root/f).read_bytes()).hexdigest()!=row.get('sha256'): raise ValueError(f'changed {f}')


def check(root,windows=False,allow_dev_llvm=False,gpu=False,require_notices=False,require_archives=False):
    root=root.resolve()
    marker=json.loads((root/'sprout-install.json').read_text())
    if require_notices: verify_notices(root)
    from draco import NAMES, verify as verify_draco
    provider = root/'toolchain/lib'/NAMES[marker['platform']]
    if provider.exists(): verify_draco(provider)
    if require_archives and not marker.get('engineLibraryArchives'):
        raise ValueError('release installer did not include checked engine libraries')
    if marker.get('engineLibraryArchives'):
        verify(root, marker)
        # The same SDK root is used by new games and by export's notice
        # validator. A portable root without its pin/license breaks export.
        for what in ('toolchain/carrot.json', 'LICENSE'):
            if (root / PORTABLE_ENGINE / what).read_bytes() != (root / what).read_bytes():
                raise ValueError(f'portable engine is missing its original {what}')
    if marker.get('schema')!=1 or marker.get('installed') is not True: raise ValueError('not an installed SDK')
    ext='.exe' if os.name=='nt' else ''
    cli=root/'bin'/('sprout'+ext);studio=root/'bin'/('sprout-studio'+ext)
    env={k:v for k,v in os.environ.items() if not k.startswith(('CARROT_','SPROUT_','LLVM_SYS_'))
         and k.upper() not in ('LIB','LIBRARY_PATH','INCLUDE','LD_LIBRARY_PATH','DYLD_LIBRARY_PATH')}
    # Engineering builds can use local libLLVM; never used for clean-tag gates.
    if allow_dev_llvm and 'LD_LIBRARY_PATH' in os.environ: env['LD_LIBRARY_PATH']=os.environ['LD_LIBRARY_PATH']
    with tempfile.TemporaryDirectory(prefix='sprout-installed-',ignore_cleanup_errors=True) as t:
        temp=Path(t)
        env['CARROT_HOME']=str(temp/'compiler-cache')
        manifest=run([root/'toolchain/bin'/('carrot'+ext),'--version'],temp,env)
        if 'carrot '+marker['compilerVersion'] not in manifest.splitlines(): raise ValueError('wrong bundled compiler')
        got=re.search(r'^commit: ([a-f0-9]{12,40})$',manifest,re.M)
        if not got or not marker['compilerCommit'].startswith(got.group(1)): raise ValueError('wrong bundled compiler commit')
        print('Pinned compiler:',got.group(1),flush=True)
        created=run([cli,'game','new','sample','--json'],temp,env)
        if not any(json.loads(l).get('ready') is True for l in created.splitlines() if l.startswith('{')):
            raise ValueError('game creation did not complete')
        project=json.loads((temp/'sample/sprout.project.json').read_text(encoding='utf-8'))
        if (project.get('name'), project.get('version'), project.get('template')) != ('sample', marker['version'], 'mover'):
            raise ValueError(f'new game selected the wrong installed engine: {project}')
        if marker.get("engineLibraryArchives"):
            qualify(root, marker, temp / "sample", temp, env)
        played=run([cli,'game','run','sample','--frames','2','--json'],temp,env)
        endings=[json.loads(l)['end'] for l in played.splitlines() if l.startswith('{"end"')]
        if len(endings)!=1 or endings[0].get('frame')!=2 or len(endings[0].get('bodies',[]))<1:
            raise ValueError('no complete two-frame game receipt')
        if marker.get('engineLibraryArchives'):
            source_env = dict(env, CARROT_HOME=str(temp / 'source-play-home'),
                              CARROT_TARGET_DIR=str(temp / 'source-play-target'),
                              CARROT_NO_STD_ROUND='1', CARROT_NO_LIBRARY_CODE='1')
            source = run([cli, 'game', 'run', 'sample', '--frames', '2', '--json'], temp, source_env)
            if [json.loads(l)['end'] for l in source.splitlines() if l.startswith('{"end"')] != endings:
                raise ValueError('the precompiled installed game behaved differently from the source build')
        print('New game: compiled, loaded, and executed two frames',flush=True)
        receipts={'crash':'Four crashes of the game left Studio open, with its unsaved scene and code.',
                  'play':r'Studio played [1-9]\d* objects in process [1-9]\d*, paused, stepped one frame, resumed, restarted and stopped it; the edit scene is unchanged\.'}
        if windows: receipts.update(window=r'Native 2D, 3D and code window frames presented\.',
                                     game=r'The game window showed [1-9]\d* game frames at \d+ fps \([\d.]+ ms\) and closed\.')
        if gpu: receipts['gpu']=r'GPU oracle: 2D and 3D each rendered once, reused [1-9]\d* chrome-only frames, then redrew for direct camera navigation\.'
        receipts['crash']=re.escape(receipts['crash'])
        for name,expected in receipts.items():
            project=temp/name;shutil.copytree(root/'editor/demo',project)
            if name=='crash': (project/'note.ct').write_text('saved\n',encoding='utf-8')
            got=run([studio,'--project',project,'--'+name+'-smoke'],temp,env)
            if not any(re.fullmatch(expected,l.strip()) for l in got.splitlines()): raise ValueError(f'{name} receipt missing: {got[-1000:]}')
            if name=='gpu':
                for dimension in ('2D','3D'):
                    if not re.search(r'^GPU pixel oracle '+dimension+r': .*0 changed scene pixels across chrome-only edits; [1-9]\d* changed with camera\.$',got,re.M):
                        raise ValueError(f'{dimension} pixel oracle missing')
            print(name+': passed',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('root',type=Path);p.add_argument('--windows',action='store_true')
    p.add_argument('--allow-dev-llvm',action='store_true',help='local dev only: permit an externally built libLLVM')
    p.add_argument('--gpu',action='store_true',help='require native 2D/3D offscreen GPU pixel oracles')
    p.add_argument('--require-notices',action='store_true',help='check original provider/compiler notices after installation')
    p.add_argument('--require-archives',action='store_true',help='require installed compiler-matched engine archives')
    a=p.parse_args();check(a.root,a.windows,a.allow_dev_llvm,a.gpu,a.require_notices,a.require_archives)
