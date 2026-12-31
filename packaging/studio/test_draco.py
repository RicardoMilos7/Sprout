import hashlib
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import unittest

import draco
import stage


class DracoTests(unittest.TestCase):
    def test_refuse_arbitrary_files_and_wrong_name(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fake = root / 'codec'
            fake.write_bytes(b'not a library')
            with self.assertRaises(ValueError):
                draco.verify(fake)
            with self.assertRaises(ValueError):
                draco.stage(fake, 'linux-x64', root, 'HEAD', root / 'out', stage.tracked, stage.checked_copy)

    @unittest.skipUnless(os.environ.get('SPROUT_TEST_DRACO_PROVIDER') and os.environ.get('SPROUT_TEST_CARROT_SOURCE'),
                         'actual pinned native provider and source not supplied')
    def test_actual_provider_and_exact_pinned_notices(self):
        provider = Path(os.environ['SPROUT_TEST_DRACO_PROVIDER'])
        source = Path(os.environ['SPROUT_TEST_CARROT_SOURCE'])
        revision = os.environ.get('SPROUT_TEST_CARROT_COMMIT') or subprocess.check_output(
            ['git','-C',source,'rev-parse','HEAD'], text=True).strip()
        target = {('linux','x86_64'):'linux-x64',('darwin','arm64'):'macos-arm64',('win32','amd64'):'windows-x64'}[
            (sys.platform, platform.machine().lower())]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shipped = draco.stage(provider, target, source, revision, root, stage.tracked, stage.checked_copy)
            self.assertEqual(hashlib.sha256(shipped.read_bytes()).digest(), hashlib.sha256(provider.read_bytes()).digest())
            self.assertEqual(draco.verify(shipped), shipped)
            for name, original in draco.NOTICES.items():
                expected = subprocess.check_output(['git','-C',source,'show',f'{revision}:crates/carrot_draco_provider/{original}'])
                self.assertEqual((shipped.parent/name).read_bytes(), expected)
            self.assertFalse((root/'.stage-draco-notice').exists())


if __name__ == '__main__':
    unittest.main()
