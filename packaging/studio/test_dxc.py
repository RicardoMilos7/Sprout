"""No DXC execution or license acceptance: exact archive members and notices."""
import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path

import dxc
from notices import NATIVE, first_party, DXC_NOTICES


def row(member, value, notice=False):
    return {'member': member, 'name': member.rsplit('/',1)[-1],
            'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest(),
            'notice': notice}


class DxcTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.archive = self.home/'release.zip'
        self.files = {f'bin/{chip}/{name}': f'{chip}/{name}'.encode()
                      for chip in ('x64', 'arm64') for name in ('dxcompiler.dll', 'dxil.dll')}
        self.files.update({name: name.encode() for name in DXC_NOTICES.values()})
        with zipfile.ZipFile(self.archive, 'w') as archive:
            for name, value in self.files.items():
                archive.writestr(name, value)
            archive.writestr('../outside', b'excluded')
            archive.writestr('bin/x64/dxc.exe', b'excluded')
        self.pin = {**row('release.zip', self.archive.read_bytes()), 'url': 'unused',
                    **{chip: [row(name,value) for name,value in self.files.items() if name.startswith(f'bin/{chip}/')]
                       for chip in ('x64', 'arm64')},
                    'notices': [row(n,self.files[n],True) for n in DXC_NOTICES.values()]}

    def fetch(self, chip='x64'):
        return dxc.fetch(self.home/'ready', self.archive, self.pin, chip)

    def test_exact_matching_pair_and_notices_only(self):
        folder = self.fetch()
        self.assertEqual(len(list(folder.iterdir())), 5)
        self.assertEqual((folder/'dxcompiler.dll').read_bytes(), self.files['bin/x64/dxcompiler.dll'])
        self.assertFalse((self.home/'outside').exists())
        self.archive.unlink()
        self.assertEqual(folder,self.fetch())
        with self.assertRaises(ValueError):
            self.fetch('arm64')

    def test_archive_tamper_leaves_no_output(self):
        self.archive.write_bytes(self.archive.read_bytes()+b'changed')
        with self.assertRaises(ValueError):
            self.fetch()
        self.assertFalse((self.home/'ready').exists())

    def test_missing_notice_and_mismatched_validators_fail(self):
        folder = self.fetch('arm64')
        path = folder/'dxil.dll'
        original = path.read_bytes()
        path.write_bytes(b'X'*len(original))
        with self.assertRaises(ValueError):
            self.fetch('arm64')
        path.write_bytes(original)
        (folder/'LICENSE-MS.txt').unlink()
        with self.assertRaises(ValueError):
            self.fetch('arm64')

    def test_game_zip_must_contain_the_pair_and_all_exact_notices(self):
        game = self.home/'game.zip'
        files = dxc.verified(self.fetch(),self.pin,'x64')
        with zipfile.ZipFile(game,'w') as archive:
            for row, value in files:
                name = 'licenses/DXC-'+row['name'] if row['notice'] else row['name']
                archive.writestr(name,value)
        self.assertEqual(dxc.check_game(game,self.pin,'x64'),5)
        with self.assertRaises(ValueError):
            dxc.check_game(game,self.pin,'arm64')
        with zipfile.ZipFile(game,'w') as archive:
            for row,value in files[:-1]:
                name = 'licenses/DXC-'+row['name'] if row['notice'] else row['name']
                archive.writestr(name,value)
        with self.assertRaises(ValueError):
            dxc.check_game(game,self.pin,'x64')

    def test_studio_notice_inventory_is_all_or_nothing(self):
        out = self.home/'sdk'
        for path in ('LICENSE', *NATIVE.values()):
            target = out/path
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(b'original')
        programs = out/'programs'
        programs.mkdir()
        rows = first_party(out,strict=True)
        self.assertFalse(any(row['component'].startswith('dxc-') for row in rows))
        for row, value in dxc.verified(self.fetch(),self.pin,'x64'):
            (programs/row['name']).write_bytes(value)
        rows = first_party(out,strict=True)
        for row in rows:
            if row['component'] in DXC_NOTICES:
                self.assertEqual((out/row['file']).read_bytes(),self.files[DXC_NOTICES[row['component']]])
        self.assertEqual(3,sum(row['component'] in DXC_NOTICES for row in rows))
        (programs/'dxil.dll').unlink()
        with self.assertRaises(ValueError):
            first_party(out,strict=True)


if __name__ == '__main__':
    unittest.main()
