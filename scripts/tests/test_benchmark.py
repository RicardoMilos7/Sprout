import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "benches"))
from build_time import compare, summarize


def result():
    return dict(workload="test", machine_id="same", system=["test"], compiler="pinned",
                sample_pairs=5, cold_project={"median_ms": 100, "p99_ms": 100},
                warm_project={"median_ms": 20, "p99_ms": 30})


class BenchGate(unittest.TestCase):
    def test_nearest_rank_and_median(self):
        self.assertEqual(summarize([9, 1, 2, 4, 3]), {"median_ms": 3, "p99_ms": 9})

    def test_cross_machine_comparison_is_never_valid(self):
        b = result()
        b["machine_id"] = "different"
        with self.assertRaisesRegex(SystemExit, "machine_id"):
            compare(result(), b)

    def test_limit_is_strictly_greater_than_ten_percent(self):
        b = result()
        b["cold_project"]["median_ms"] = 110
        compare(result(), b)
        b["cold_project"]["median_ms"] = 110.001
        with self.assertRaisesRegex(SystemExit, ">10%"):
            compare(result(), b)

    def test_guard_p99_even_if_warm_median_improves(self):
        b = result()
        b["warm_project"]["median_ms"] = 2
        b["warm_project"]["p99_ms"] = 50
        with self.assertRaisesRegex(SystemExit, "warm_project p99"):
            compare(result(), b)


if __name__ == "__main__":
    unittest.main()
