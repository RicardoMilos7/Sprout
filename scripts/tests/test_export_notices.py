"""The clean-machine export gate requires exact upstream notice bytes."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('check_game_export', ROOT / 'scripts/check_game_export.py')
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)


class ExportNotices(unittest.TestCase):
    def setUp(self):
        # Hosted jobs select a Draco provider for real exports. The packages
        # made here hold none, so the selection must not reach the checker.
        environment = patch.dict(os.environ)
        environment.start()
        self.addCleanup(environment.stop)
        os.environ.pop('SPROUT_DRACO_REDIST_DIR', None)

    def test_notice_check_rejects_missing_or_changed_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            sources = base / 'packages'
            (base / 'LICENSE').write_text('Carrot')
            for name, path in CHECK.CARROT_NOTICES.items():
                file = sources / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(name.encode())
            jolt = ROOT / 'packages/physics/licenses/Jolt-MIT.txt'
            for prefix in ['licenses/', 'Garden.app/Contents/Resources/licenses/']:
                for fault in [None, 'missing', 'changed']:
                    with self.subTest(prefix=prefix, fault=fault):
                        package = base / 'game.zip'
                        with zipfile.ZipFile(package, 'w') as archive:
                            archive.writestr(prefix + 'Jolt-MIT.txt', jolt.read_bytes())
                            archive.writestr(prefix + 'Sprout-MIT.txt', (ROOT / 'LICENSE').read_bytes())
                            archive.writestr(prefix + 'Carrot-MIT.txt', (base / 'LICENSE').read_bytes())
                            for name, path in CHECK.CARROT_NOTICES.items():
                                if name == 'WebGPU-BSD.txt' and fault == 'missing':
                                    continue
                                payload = (sources / path).read_bytes()
                                if name == 'WebGPU-BSD.txt' and fault == 'changed':
                                    payload += b'!'
                                archive.writestr(prefix + name, payload)
                        if fault is None:
                            CHECK.inspect_notices(package, sources)
                        else:
                            with self.assertRaises(AssertionError):
                                CHECK.inspect_notices(package, sources)
