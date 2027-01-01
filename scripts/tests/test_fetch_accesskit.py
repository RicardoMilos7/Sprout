"""The library for screen readers is the pinned one, under the name Radish loads."""
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import fetch_accesskit  # noqa: E402


class FetchAccessKit(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        packed = io.BytesIO()
        with zipfile.ZipFile(packed, "w") as z:
            z.writestr("lib/reader", b"library")
        self.archive = self.home / "release.zip"
        self.archive.write_bytes(packed.getvalue())
        self.pin = {"version": "1", "url": "unused", "bytes": len(packed.getvalue()),
                    "sha256": hashlib.sha256(packed.getvalue()).hexdigest(),
                    "libraries": {"here": {"member": "lib/reader", "file": "reader.so",
                                           "sha256": hashlib.sha256(b"library").hexdigest()}}}

    def fetch(self, where="here"):
        return fetch_accesskit.fetch(self.home / "out", self.archive, self.pin, where)

    def test_the_library_is_taken_out_once(self):
        path = self.fetch()
        self.assertEqual(path.read_bytes(), b"library")
        self.archive.unlink()
        self.assertEqual(self.fetch(), path)

    def test_other_bytes_are_refused(self):
        self.archive.write_bytes(self.archive.read_bytes() + b"more")
        with self.assertRaises(SystemExit):
            self.fetch()
        self.assertFalse((self.home / "out").exists())

    def test_a_changed_library_is_not_used(self):
        self.fetch().write_bytes(b"other")
        with self.assertRaises(SystemExit):
            self.fetch()

    def test_an_unknown_system_is_refused(self):
        with self.assertRaises(SystemExit):
            self.fetch("moon-x86_64")

    def test_everyone_uses_the_pinned_names(self):
        rows = json.loads(fetch_accesskit.PIN.read_text(encoding="utf-8"))["libraries"]
        for file in ("packages/export/src/export_target.ct", "packaging/studio/launcher.ct", "packaging/studio/stage.py"):
            text = (ROOT / file).read_text(encoding="utf-8")
            for row in rows.values():
                self.assertIn(f'"{row["file"]}"', text, file)
        voice = (ROOT / "packages/player/src/voice.ct").read_text(encoding="utf-8")
        for row in rows.values():
            self.assertTrue(row["file"].endswith(".dll") or row["file"] in voice, row["file"])


if __name__ == "__main__":
    unittest.main()
