#!/usr/bin/env python3
"""Prepare a pinned Microsoft DXC binary pair and its original notices.

This only retrieves/verifies files; never executes them or agrees to terms.
The publisher must establish redistribution rights before including the pair
in a game or SDK. An explicit stage/export option is required, not the mere
presence of a developer SDK or installed compiler.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import platform
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[2]
PIN = ROOT / 'packages/export/src/dxc-pin.json'


def native_arch():
    return {'amd64': 'x64', 'x86_64': 'x64', 'aarch64': 'arm64', 'arm64': 'arm64'}[platform.machine().lower()]


def entries(pin, arch):
    if arch not in ('x64', 'arm64'):
        raise ValueError(f'Unsupported DXC architecture: {arch}')
    return [*pin[arch], *pin['notices']]


def checked(data, row, label):
    if len(data) != row['bytes'] or hashlib.sha256(data).hexdigest() != row['sha256']:
        raise ValueError(f'DXC pinned size/checksum mismatch: {label}')
    return data


def verified(folder, pin, arch):
    """Return exact reviewed input bytes, never SDK search/PATH discovery."""
    out = []
    for row in entries(pin, arch):
        path = folder / row['name']
        if path.is_symlink() or not path.is_file() or path.stat().st_size != row['bytes']:
            raise ValueError(f'DXC pair or original notice missing/changed: {path}')
        with path.open('rb') as f:
            data = checked(f.read(row['bytes'] + 1), row, path)
        out.append((row, data))
    return out


def fetch(folder, archive=None, pin=None, arch=None):
    pin = pin or json.loads(PIN.read_text(encoding='utf-8'))
    arch = arch or native_arch()
    folder = Path(folder).absolute()
    wanted = entries(pin, arch)
    if folder.exists() or folder.is_symlink():
        if folder.is_symlink():
            raise ValueError('Refusing to overwrite/follow existing DXC output symlink')
        verified(folder, pin, arch)
        return folder
    if archive:
        with Path(archive).open('rb') as f:
            data = f.read(pin['bytes'] + 1)
    else:
        with urllib.request.urlopen(pin['url'], timeout=90) as answer:
            data = answer.read(pin['bytes'] + 1)
    checked(data, pin, pin['url'])
    folder.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder.parent, prefix='.dxc-') as scratch:
        staged = Path(scratch) / 'verified'
        staged.mkdir()
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for row in wanted:
                info = z.getinfo(row['member'])
                if info.file_size != row['bytes'] or info.is_dir():
                    raise ValueError(f'DXC member has the wrong size: {info.filename}')
                (staged / row['name']).write_bytes(checked(z.read(info), row, info.filename))
        verified(staged, pin, arch)
        if folder.exists() or folder.is_symlink():
            raise FileExistsError(folder)
        staged.rename(folder)
    return folder


def check_game(package, pin, arch):
    """Verify the archive paths exactly as used by the desktop exporter."""
    with zipfile.ZipFile(package) as z:
        names = z.namelist()
        for row in entries(pin, arch):
            name = 'licenses/DXC-' + row['name'] if row['notice'] else row['name']
            if names.count(name) != 1 or z.getinfo(name).file_size != row['bytes']:
                raise ValueError(f'Game is missing one exact DXC file: {name}')
            checked(z.read(name), row, name)
    return len(entries(pin, arch))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('--archive', type=Path, help='official archive already downloaded')
    p.add_argument('--arch', choices=('x64', 'arm64'))
    p.add_argument('--verify-game', action='store_true', help='verify the DXC files in an exported ZIP instead of preparing a directory')
    a = p.parse_args()
    if a.verify_game:
        if a.archive:
            p.error('--archive cannot be used with --verify-game')
        rows = check_game(a.folder, json.loads(PIN.read_text(encoding='utf-8')), a.arch or native_arch())
        print(f'Verified {rows} pinned DXC files in {a.folder}')
    else:
        print(fetch(a.folder, a.archive, arch=a.arch))
