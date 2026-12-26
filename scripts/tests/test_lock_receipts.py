"""A compiler pin update must also refresh checked-in standalone locks."""
import subprocess
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def official_receipts(lock):
    entries = tomllib.loads(lock.read_text(encoding="utf-8"))["package"]
    return {entry["name"]: (entry["version"], entry["checksum"])
            for entry in entries if entry.get("source") == "official"}


class PinReceipts(unittest.TestCase):
    def test_standalone_official_packages_match_root_receipt(self):
        # Exclude ignored generated wrapper locks and the compiler checkout.
        paths = subprocess.check_output(
            ["git", "ls-files", "-z", "--", "*carrot.lock"], cwd=ROOT
        ).decode("utf-8").split("\0")
        root = official_receipts(ROOT / "carrot.lock")
        standalone = [ROOT / path for path in paths if path and path != "carrot.lock"]
        self.assertTrue(root)
        self.assertTrue(standalone, "expected checked-in standalone spike locks")
        for lock in standalone:
            with self.subTest(lock=lock.relative_to(ROOT)):
                for name, receipt in official_receipts(lock).items():
                    if name in root:
                        self.assertEqual(root[name], receipt,
                                         f"{lock.relative_to(ROOT)}: refresh {name} with pinned Carrot")
