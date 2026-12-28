from pathlib import Path
import tempfile
import unittest

import manifest
from macos import system


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.v='1.2.3-rc.1'
        for f in manifest.names(self.v): (self.root/f).write_bytes(f.encode())
        self.original=manifest.content(self.root,self.v)
        (self.root/'SHA256SUMS').write_bytes(self.original)

    def test_exact_native_set_and_standard_format(self):
        manifest.check(self.root,self.v)
        self.assertEqual(len(self.original.splitlines()),3)
        for row in self.original.splitlines(): self.assertRegex(row,rb'^[a-f0-9]{64}  sprout-studio-[^/]+$')
        with self.assertRaises(ValueError): manifest.names('../x')

    def test_tampered_asset_is_not_verified(self):
        (self.root/manifest.names(self.v)[0]).write_bytes(b'different')
        with self.assertRaises(ValueError): manifest.check(self.root,self.v)

    def test_rejects_missing_empty_unexpected_duplicate_rows(self):
        receipt=self.root/'SHA256SUMS'
        for bad in [b'',self.original+self.original.splitlines(keepends=True)[0],self.original+b'unsigned.txt\n']:
            receipt.write_bytes(bad)
            with self.assertRaises(ValueError): manifest.check(self.root,self.v)
        asset=self.root/manifest.names(self.v)[1];asset.write_bytes(b'')
        with self.assertRaises(ValueError): manifest.content(self.root,self.v)
        asset.unlink()
        with self.assertRaises(ValueError): manifest.content(self.root,self.v)

    def test_mac_only_treats_system_paths_as_system(self):
        for good in ['/System/Library/Frameworks/AppKit.framework/Versions/C/AppKit','/usr/lib/libSystem.B.dylib']: self.assertTrue(system(good))
        for bad in ['/usr/local/lib/example','/System/Library-spoof/lib','/opt/homebrew/lib/example','@rpath/example']: self.assertFalse(system(bad))


if __name__=='__main__': unittest.main()
