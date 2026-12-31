#!/usr/bin/env python3
"""Build a native tagged SDK with the exact compiler pin; never publish."""
import argparse
import os
from pathlib import Path
import platform
import subprocess as sp
import sys

from stage import ROOT, parser, stage, version
from draco import NAMES as DRACO_NAMES
from notices import first_party, llvm_notices, overview, rust_notices, rust_std_notices
from windows_runtime import find


def call(args, **kw): sp.run(args,check=True,**kw)


def build(v, output, scratch):
    arch = platform.machine().lower()
    target = {('linux','x86_64'):'linux-x64',('darwin','arm64'):'macos-arm64',
              ('win32','amd64'):'windows-x64'}[(sys.platform,arch)]
    win = sys.platform=='win32'
    src = ROOT/'.toolchain/carrot'
    scratch.mkdir(parents=True,exist_ok=False)
    env = dict(os.environ,CARGO_INCREMENTAL='0',CARROT_INCREMENTAL='0')
    if sys.platform=='darwin':
        prefix=sp.check_output(['brew','--prefix','openssl@3'],text=True).strip()
        env['LIBRARY_PATH']=prefix+'/lib'+os.pathsep+env.get('LIBRARY_PATH','')
    # Upstream's release link: no standalone user needs a developer LLVM SDK.
    if not win: env['CARROT_STATIC_LLVM']='1'
    call(['cargo','build','--release','--locked','-p','carrot_driver','-p','carrot_draco_provider'],cwd=src,env=env)
    ext = '.exe' if win else ''
    compiler=src/'target/release'/('carrot'+ext)
    if not win:
        info=sp.check_output(['otool','-L',compiler] if sys.platform=='darwin' else ['readelf','-d',compiler],text=True)
        if 'libLLVM' in info: raise SystemExit('release compiler still links a developer LLVM library')
    env.update(CARROT_BIN=str(compiler),CARROT_PACKAGES=str(src/'packages'))
    env['PATH']=str(compiler.parent)+os.pathsep+env['PATH']
    jolt=scratch/'physics';call([sys.executable,ROOT/'packages/physics/verify.py','--build-dir',jolt,'--build-only'],env=env)
    libs=jolt/'stage/lib'
    for k in ('LIB','LIBRARY_PATH'):
        env[k]=str(libs)+(os.pathsep+env[k] if env.get(k) else '')
    gpu=sp.check_output([sys.executable,src/'packages/gpu/tools/provider.py',scratch/'wgpu'],text=True,env=env).strip()
    reader=sp.check_output([sys.executable,ROOT/'scripts/fetch_accesskit.py',scratch/'accesskit'],text=True,env=env).strip()
    app=scratch/('studio'+ext);cli=scratch/('cli'+ext);launcher=scratch/('launcher'+ext)
    for project,exe in [('editor/desktop',app),('cli',cli),('packaging/studio/launcher.ct',launcher)]:
        cmd=[compiler,'build',project,'--release','--offline','-o',exe]
        if project.endswith('.ct') is False: cmd.append('--locked')
        call(cmd,cwd=ROOT,env=env)
    args=['--engine',str(ROOT),'--version',v,'--platform',target,'--output',str(output),
          '--carrot-source',str(src),'--studio',str(app),'--cli',str(cli),'--launcher',str(launcher),
          '--compiler',str(compiler),'--graphics',gpu,'--reader',reader,'--physics',str(libs),'--seed-libraries',
          '--draco',str(compiler.parent/DRACO_NAMES[target])]
    if win and env.get('SPROUT_DXC_REDIST_DIR'):
        args += ['--dxc-redist', str(Path(env['SPROUT_DXC_REDIST_DIR']).resolve())]
    if win: args+=['--llvm-dll',str(Path(env['LLVM_SYS_231_PREFIX'])/'bin/LLVM-C.dll'),'--runtime-dll',str(find())]
    stage(parser().parse_args(args), native_env=env)
    first_party(output,strict=True)
    rust_notices(output,src,target)
    rust_std_notices(output,src)
    llvm_notices(output,Path(env['LLVM_SYS_231_PREFIX']).resolve(),target)
    overview(output)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('version',type=version)
    p.add_argument('output',type=Path);p.add_argument('scratch',type=Path)
    a=p.parse_args();build(a.version,a.output.resolve(),a.scratch.resolve())
