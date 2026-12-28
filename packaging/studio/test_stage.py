import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import stage


class StageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.src = self.root / 'repo'; self.src.mkdir()
        self.out = self.root / 'out'; self.out.mkdir()
        self.git('init', '-q')

    def git(self, *args):
        return subprocess.check_output(['git', '-C', self.src, '-c', 'user.name=local', '-c', 'user.email=test@invalid', *args])

    def test_extract_committed_blobs_only(self):
        packages = self.src / 'packages'; packages.mkdir()
        (packages / 'fixture.ct').write_bytes(b'committed\x00bytes\n')
        self.git('add','packages'); self.git('commit','-qm','snapshot')
        (packages / 'fixture.ct').write_text('local edit')
        (packages / 'secret.txt').write_text('not tracked')
        stage.tracked(self.src, self.out, ['packages'], strip='packages')
        self.assertEqual(list(self.out.iterdir()), [self.out / 'fixture.ct'])
        self.assertEqual((self.out / 'fixture.ct').read_bytes(), b'committed\x00bytes\n')

    def test_pinned_committed_snapshot_does_not_move_with_branch(self):
        source=self.src/'README.md'
        source.write_text('snapshot')
        self.git('add','README.md'); self.git('commit','-qm','first')
        original=self.git('rev-parse','HEAD^{commit}').decode().strip()
        source.write_text('newer')
        self.git('add','README.md'); self.git('commit','-qm','next')
        stage.tracked(self.src,self.out,['README.md'],revision=original)
        self.assertEqual((self.out/'README.md').read_text(),'snapshot')

    @unittest.skipIf(os.name == 'nt', 'local Windows symlink creation may require privileges')
    def test_never_follows_a_tracked_symlink(self):
        (self.src / 'link').symlink_to('outside-repo')
        self.git('add','link'); self.git('commit','-qm','link')
        with self.assertRaisesRegex(ValueError, 'unsupported tracked'):
            stage.tracked(self.src, self.out, ['link'])
        self.assertFalse(any(self.out.iterdir()))

    def test_rejects_bad_versions(self):
        for v in ['v0.1.0','01.1.0','0.1','0.1.0/escape','0.1.0\n','0.１.0','latest','0.1.0-rc.01','0.1.0+build','0.1.0-rc..2','0.1.0-'+('a'*128)]:
            with self.subTest(v=v), self.assertRaises(ValueError):
                stage.version(v)
        self.assertEqual(stage.version('1.2.3-rc.1'), '1.2.3-rc.1')

    def test_rejects_mismatched_pin(self):
        pin={'version':'0.13.1','commit':'a'*40,'llvm_series':'23.1'}
        good='carrot 0.13.1\ncommit: aaaaaaaaaaaa\nllvm: 23.1.9\n'
        with patch.object(stage.sp,'check_output',return_value=good):
            self.assertEqual(stage.receipt('carrot',pin)['llvm'],'23.1.9')
        for bad in [good.replace('aaaa','bbbb'),good.replace('23.1.9','23.2.0'),good.replace('0.13.1','0.13.2')]:
            with patch.object(stage.sp,'check_output',return_value=bad), self.assertRaises(ValueError):
                stage.receipt('carrot',pin)

    def test_existing_destination_is_never_overwritten(self):
        p=self.out/'already';p.write_text('original')
        with self.assertRaisesRegex(ValueError,'duplicate release'):
            stage.checked_copy(p,p)
        self.assertEqual(p.read_text(),'original')

if __name__ == '__main__':
    unittest.main()
