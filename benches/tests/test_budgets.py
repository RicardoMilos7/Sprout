import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import budgets  # noqa: E402


def receipt(**times):
    return {"machine_id": "pc", "system": ["Windows", "11", "AMD64"], "settings": {"frames": 1200},
            "times_ms": {name: budgets.summary(raw, 16) for name, raw in times.items()}}


class BudgetTests(unittest.TestCase):
    def test_summary_is_nearest_rank_and_counts_missed_frames(self):
        s = budgets.summary([float(n) for n in range(1, 101)], 90)
        self.assertEqual((s["p50"], s["p99"], s["worst"], s["missed"]), (50, 99, 100, 10))
        self.assertNotIn("p99.9", s)
        self.assertEqual(budgets.summary([float(n) for n in range(1, 1001)], 90)["p99.9"], 999)

    def test_over_budget_is_named(self):
        self.assertEqual(budgets.broken(receipt(entities=[1.0] * 100)), [])
        self.assertIn("entities: p99 2.50 ms", budgets.broken(receipt(entities=[1.0] * 98 + [2.5] * 2))[0])
        now = receipt() | {"window": {"cold_start_s": [0.7, 2.1], "idle_percent_of_one_core": 1.5}}
        self.assertEqual(len(budgets.broken(now)), 2)

    def test_only_more_than_ten_percent_on_the_same_machine_counts(self):
        before = receipt(sprites=[10.0] * 100)
        self.assertEqual(budgets.compare(before, receipt(sprites=[10.9] * 100)), [])
        self.assertEqual(len(budgets.compare(before, receipt(sprites=[11.2] * 100))), 2)
        # A twentieth of a millisecond is the machine's noise, however large in percent.
        self.assertEqual(budgets.compare(receipt(sprites=[0.1] * 100), receipt(sprites=[0.14] * 100)), [])
        other = copy.deepcopy(before) | {"machine_id": "laptop"}
        with self.assertRaises(SystemExit):
            budgets.compare(other, before)

    def test_table_shows_every_measured_row(self):
        text = budgets.table(receipt(entities=[1.0] * 100) | {"empty_game_mib": {"2d": 197.7}})
        self.assertIn("| ECS: move 100,000 entities | 2.00 | 1.00 | 1.00 | – | 1.00 | 0 of 100 |", text)
        self.assertIn("empty 2D scene | – | 198 MiB |", text)


if __name__ == "__main__":
    unittest.main()
