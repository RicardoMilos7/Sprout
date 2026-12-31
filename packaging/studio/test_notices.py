import hashlib
import tempfile
import unittest
from pathlib import Path
import notices


class LicenseListTests(unittest.TestCase):
    def test_every_part_has_a_license_and_a_text_that_exists(self):
        import json, re, tempfile
        from pathlib import Path
        from notices import NATIVE, TERMS, DXC_NOTICES, DRACO_NOTICES, first_party, overview
        self.assertEqual(set(TERMS),{'sprout-engine',*NATIVE,*DXC_NOTICES,*DRACO_NOTICES})
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            for f in ['LICENSE',*NATIVE.values()]:
                (root/f).parent.mkdir(parents=True,exist_ok=True);(root/f).write_text(f)
            first_party(root,strict=True)
            crate=root/'licenses/cargo/some-1.0/LICENSE';crate.parent.mkdir(parents=True);crate.write_text('text')
            (root/'licenses/cargo.json').write_text(json.dumps([{'crate':'some','version':'1.0','licenseExpression':'ISC',
                                                                 'file':'licenses/cargo/some-1.0/LICENSE'}]))
            overview(root)
            text=(root/'licenses/README.md').read_text(encoding='utf-8')
            self.assertIn('| Jolt Physics | MIT | [Jolt-MIT.txt](jolt-mit/Jolt-MIT.txt) |',text)
            self.assertIn('| some 1.0 | ISC |',text)
            links=[x for x in re.findall(r'\]\(([^)]+)\)',text) if not x.startswith('../')]
            self.assertEqual(len(links),len(NATIVE)+2)
            for link in links: self.assertTrue((root/'licenses'/link).is_file(),link)


class NoticeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        for key,p in notices.NATIVE.items():
            f=self.root/p;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes((key+'\n').encode())

    def test_strict_stage_preserves_exact_originals(self):
        (self.root/'LICENSE').write_text('publisher notice\n')
        rows=notices.first_party(self.root,True)
        self.assertEqual(len(rows),len(notices.NATIVE)+1)
        for row in rows:
            expected=(self.root/row['source']).read_bytes()
            self.assertEqual((self.root/row['file']).read_bytes(),expected)
            self.assertEqual(row['sha256'],hashlib.sha256(expected).hexdigest())

    def test_missing_engine_or_provider_notice_fails(self):
        with self.assertRaises(ValueError): notices.first_party(self.root,True)
        (self.root/'LICENSE').write_text('notice')
        (self.root/notices.NATIVE['webgpu-c']).unlink()
        with self.assertRaises(ValueError): notices.first_party(self.root,True)

    def test_draco_provider_requires_original_notices(self):
        (self.root/'LICENSE').write_text('publisher notice\n')
        provider=self.root/'toolchain/lib/libcarrot_draco.so'
        provider.parent.mkdir(parents=True,exist_ok=True)
        provider.write_bytes(b'provider fixture')
        with self.assertRaises(ValueError): notices.first_party(self.root,True)
        for key, path in notices.DRACO_NOTICES.items():
            (self.root/path).write_text(key)
        rows=notices.first_party(self.root,True)
        self.assertEqual({row['component'] for row in rows}, {'sprout-engine',*notices.NATIVE,*notices.DRACO_NOTICES})

    def test_conflicting_output_never_silently_overwrites_a_notice(self):
        f=self.root/'LICENSE';f.write_text('a\n')
        dest=self.root/'licenses/sprout-engine/LICENSE';dest.parent.mkdir(parents=True);dest.write_text('b\n')
        with self.assertRaisesRegex(ValueError,'conflicting'): notices.first_party(self.root,True)
        self.assertEqual(dest.read_text(),'b\n')

if __name__=='__main__': unittest.main()
