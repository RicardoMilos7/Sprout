import hashlib
import tempfile
import unittest
from pathlib import Path
import notices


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

    def test_conflicting_output_never_silently_overwrites_a_notice(self):
        f=self.root/'LICENSE';f.write_text('a\n')
        dest=self.root/'licenses/sprout-engine/LICENSE';dest.parent.mkdir(parents=True);dest.write_text('b\n')
        with self.assertRaisesRegex(ValueError,'conflicting'): notices.first_party(self.root,True)
        self.assertEqual(dest.read_text(),'b\n')

if __name__=='__main__': unittest.main()
