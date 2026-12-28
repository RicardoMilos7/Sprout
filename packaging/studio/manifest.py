#!/usr/bin/env python3
"""Write/verify the exact three installer SHA-256 receipts, not an arbitrary glob."""
import argparse
import hashlib
from pathlib import Path
import re
from stage import version


def names(v):
    version(v)
    return [f'sprout-studio-{v}-{suffix}' for suffix in ('linux-x64.deb','macos-arm64.dmg','windows-x64.exe')]


def digest_file(p):
    if not p.is_file() or p.is_symlink() or p.stat().st_size==0: raise ValueError(f'not a nonempty native artifact: {p.name}')
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()


def content(root,v):
    return ''.join(f'{digest_file(root/f)}  {f}\n' for f in names(v)).encode('ascii')


def check(root,v):
    if (root/'SHA256SUMS').read_bytes()!=content(root,v): raise ValueError('missing, extra, malformed or mismatched checksums')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['write','check']);p.add_argument('version',type=version)
    p.add_argument('directory',type=Path);a=p.parse_args()
    if a.action=='write':
        data=content(a.directory,a.version)
        with (a.directory/'SHA256SUMS').open('xb') as f: f.write(data)
    check(a.directory,a.version)
