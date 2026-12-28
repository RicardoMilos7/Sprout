#!/usr/bin/env python3
"""Clean-runner acceptance for an installed Studio SDK, not a source checkout.

Checks that installed compiler/engine suffice to build a new game and exercise
Studio's child crash + Play controls. --windows also presents real GPU frames.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


def run(cmd,cwd,env):
    p=subprocess.run(cmd,cwd=cwd,env=env,capture_output=True,text=True,timeout=900)
    if p.returncode:
        raise RuntimeError(f'{Path(str(cmd[0])).name} {cmd[1:]} failed ({p.returncode}):\n{p.stdout[-2000:]}\n{p.stderr[-3000:]}')
    return p.stdout+'\n'+p.stderr


def check(root,windows=False,allow_dev_llvm=False):
    root=root.resolve()
    marker=json.loads((root/'sprout-install.json').read_text())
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
        played=run([cli,'game','run','sample','--frames','2','--json'],temp,env)
        endings=[json.loads(l)['end'] for l in played.splitlines() if l.startswith('{"end"')]
        if len(endings)!=1 or endings[0].get('frame')!=2 or len(endings[0].get('bodies',[]))<1:
            raise ValueError('no complete two-frame game receipt')
        print('New game: compiled, loaded, and executed two frames',flush=True)
        receipts={'crash':'Four crashes of the game left Studio open, with its unsaved scene and code.',
                  'play':r'Studio played [1-9]\d* objects in process [1-9]\d*, paused, stepped one frame, resumed, restarted and stopped it; the edit scene is unchanged\.'}
        if windows: receipts.update(window=r'Native 2D, 3D and code window frames presented\.',
                                     game=r'The game window showed [1-9]\d* game frames at \d+ fps \([\d.]+ ms\) and closed\.')
        receipts['crash']=re.escape(receipts['crash'])
        for name,expected in receipts.items():
            project=temp/name;shutil.copytree(root/'editor/demo',project)
            got=run([studio,'--project',project,'--'+name+'-smoke'],temp,env)
            if not any(re.fullmatch(expected,l.strip()) for l in got.splitlines()): raise ValueError(f'{name} receipt missing: {got[-1000:]}')
            print(name+': passed',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('root',type=Path);p.add_argument('--windows',action='store_true')
    p.add_argument('--allow-dev-llvm',action='store_true',help='local dev only: permit an externally built libLLVM')
    a=p.parse_args();check(a.root,a.windows,a.allow_dev_llvm)
