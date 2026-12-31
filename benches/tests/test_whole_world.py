"""Whole-world receipts must not silently compare incomplete benchmark data."""
import importlib.util
from pathlib import Path
import unittest

BENCH = Path(__file__).resolve().parents[1] / "whole_world.py"
SPEC = importlib.util.spec_from_file_location("sprout_whole_world", BENCH)
world = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(world)


def example(median=100, p99=200):
    return "\n".join(
        ["other log output", "whole-world population 300000 4096 80000000"]
        + [f"whole-world {key} {median} {p99} 61" for key in world.METRICS]
    )


class WholeWorldTests(unittest.TestCase):
    def test_strict_receipt(self):
        out = example()
        self.assertEqual(world.parse(out)["rss_bytes"], 80_000_000)
        for malformed in (out.replace("300000", "299999"),
                          out.replace(" 61", " 60"),
                          out.replace("100 200", "0 200"),
                          out.replace("whole-world page", "whole-world fixed"),
                          out.split("whole-world reverse")[0],
                          out + "\nwhole-world fixed 100 200 61"):
            with self.assertRaises(ValueError):
                world.parse(malformed)

    def test_reports_only_reproducible_slower_receipts(self):
        base = [world.parse(example())] * 3
        exactly = [world.parse(example(110, 220))] * 3
        slow = [world.parse(example(111, 221))] * 3
        self.assertEqual(world.regressions(base, exactly), [])
        self.assertEqual(len(world.regressions(base, slow)), 8)
        slow[1] = exactly[1]
        self.assertEqual(world.regressions(base, slow), [])
        with self.assertRaises(ValueError):
            world.regressions(base, slow[:2])


if __name__ == "__main__":
    unittest.main()
