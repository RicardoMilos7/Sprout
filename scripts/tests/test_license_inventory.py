"""Keep the engine owner's SPDX decision consistent across distributed packages."""
import subprocess
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class LicenseInventory(unittest.TestCase):
    def test_all_tracked_package_manifests_declare_mit(self):
        paths = subprocess.check_output(['git', 'ls-files', '-z', '--', '*carrot.toml'], cwd=ROOT)
        checked = 0
        for name in paths.decode().split('\0'):
            if not name:
                continue
            package = tomllib.loads((ROOT / name).read_text(encoding='utf-8')).get('package')
            if package is not None:
                self.assertEqual(package.get('license'), 'MIT', name)
                checked += 1
        self.assertGreater(checked, 50)
        self.assertIn('MIT License', (ROOT / 'LICENSE').read_text(encoding='utf-8'))
