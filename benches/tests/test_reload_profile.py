from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from reload_profile import PROBE, library_phases, phases  # noqa: E402


BUILD = """sprout reload phase scan-before: 1200000 ns
sprout reload phase glue: 500000 ns
sprout reload phase compiler: 900000000 ns
sprout reload phase parse and check: 420.25 ms
sprout reload phase codegen: 260.5 ms
sprout reload phase link: 101 ms
sprout reload phase library code `sprout_game`: 124.00 ms
sprout reload phase library code `sprout_game`: 6.00 ms
sprout reload phase library code `sprout_data`: not kept: changed engine
sprout reload phase scan-after: 1150000 ns
sprout reload phase load: 1000000 ns
sprout reload phase start: 2000000 ns
"""


class ReloadProfileTest(unittest.TestCase):
    def test_authored_probe_formats_as_carrot_source(self):
        first, next_edit = PROBE.format(0), PROBE.format(12)
        self.assertIn("priv use sprout_game.{Log, system}\n", first)
        self.assertIn('log.info("Sprout reload probe 0000")', first)
        self.assertEqual(next_edit, first.replace("0000", "0012"))

    def test_native_trace_units_and_library_costs(self):
        got = phases(BUILD, "start")
        self.assertEqual(got, {"scan-before": 1.2, "scan-after": 1.15,
                               "glue": .5, "compiler": 900, "parse and check": 420.25,
                               "codegen": 260.5, "link": 101, "load": 1, "start": 2})
        self.assertEqual(library_phases(BUILD), {"sprout_game": 130.0})

    def test_partial_or_mixed_runs_do_not_pass(self):
        with self.assertRaisesRegex(ValueError, "missing .*swap"):
            phases(BUILD, "swap")
        with self.assertRaisesRegex(ValueError, "duplicate scan-before"):
            phases(BUILD + BUILD, "start")
        with self.assertRaisesRegex(ValueError, "missing .*link"):
            phases(BUILD.replace("101 ms", "not a time"), "start")

    def test_keeps_both_reload_subphases_and_total(self):
        edit = BUILD.replace("sprout reload phase start: 2000000 ns", "\n".join([
            "sprout reload phase snapshot: 200000 ns",
            "sprout reload phase restore: 1700000 ns",
            "sprout reload phase swap: 2000000 ns",
        ]))
        got = phases(edit, "swap")
        self.assertEqual((got["snapshot"], got["restore"], got["swap"]), (.2, 1.7, 2))


if __name__ == "__main__":
    unittest.main()
