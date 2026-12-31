"""The cross-platform gate refuses missing, wrong and ambiguous reports."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_determinism as d
from determinism_oracle import digest


class DeterminismReceipts(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.rev = "a" * 40
        self.golden = 123456

    def receipt(self, machine):
        return {"schema": 1, "ticks": 100000, "platform": machine,
                "hash": self.golden, "carrot": d.PIN["commit"], "sprout": self.rev}

    def write(self, machine, **overrides):
        path = self.root / (machine + ".json")
        path.write_text(json.dumps(dict(self.receipt(machine), **overrides)))
        return path

    def all(self):
        for machine in d.MACHINES:
            self.write(machine)

    def test_independent_oracle(self):
        self.assertEqual(digest(), 15486172965225692437)

    def test_exact_result(self):
        self.assertEqual(d.parse_output("sprout-determinism-v1 ticks=100000 hash=0\n"), 0)
        self.assertEqual(d.parse_output("sprout-determinism-v1 ticks=100000 hash=18446744073709551615\r\n"), d.U64_MAX)
        for malformed in ("", "noise", "sprout-determinism-v1 ticks=99999 hash=1",
                          "sprout-determinism-v1 ticks=100000 hash=18446744073709551616",
                          "sprout-determinism-v1 ticks=100000 hash=01",
                          "sprout-determinism-v1 ticks=100000 hash=1\n\n",
                          "sprout-determinism-v1 ticks=100000 hash=1\nnoise"):
            with self.subTest(malformed=malformed), self.assertRaises(ValueError):
                d.parse_output(malformed)

    def test_golden_must_be_unsigned_decimal(self):
        path = self.root / "golden.txt"
        path.write_text("18446744073709551615\n")
        self.assertEqual(d.expected_hash(path), d.U64_MAX)
        for invalid in ("-1", "1.0", "00", "18446744073709551616", ""):
            path.write_text(invalid)
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                d.expected_hash(path)

    def test_complete_native_matrix(self):
        self.all()
        self.assertEqual(d.compare(self.root, self.golden, self.rev), len(d.MACHINES))

    def test_missing_duplicate_unexpected(self):
        self.all()
        machine = d.MACHINES[0]
        (self.root / (machine + ".json")).unlink()
        with self.assertRaisesRegex(ValueError, "missing native"):
            d.compare(self.root, self.golden, self.rev)
        self.write(machine)
        duplicate = self.root / "duplicate"
        duplicate.mkdir()
        (duplicate / (machine + ".json")).write_text(json.dumps(self.receipt(machine)))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            d.compare(self.root, self.golden, self.rev)
        (duplicate / (machine + ".json")).unlink()
        self.write("unknown")
        with self.assertRaisesRegex(ValueError, "unexpected"):
            d.compare(self.root, self.golden, self.rev)

    def test_rejects_mismatched_results_and_metadata(self):
        self.all()
        for overrides in ({"hash": 1}, {"hash": True}, {"ticks": 99999},
                          {"ticks": 100000.0}, {"carrot": "wrong"}, {"sprout": "b" * 40},
                          {"schema": True}, {"platform": "other"}, {"extra": "unknown"}):
            self.write(d.MACHINES[0], **overrides)
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                d.compare(self.root, self.golden, self.rev)


if __name__ == "__main__":
    unittest.main()
