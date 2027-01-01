"""Whole-world receipts must not silently compare incomplete benchmark data."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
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

    def run_main(self, candidate_median, candidate_p99):
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            head = temp / "head"
            base = temp / "base"
            for root in (head, base):
                (root / world.BENCH).parent.mkdir(parents=True)
                (root / world.BENCH).write_bytes(b"fixture workload\n")
                (root / "toolchain").mkdir()
                (root / "toolchain/carrot.json").write_bytes(b"pin\n")
            report = temp / "report.json"

            real_run = subprocess.run

            def fake_run(cmd, **kwargs):
                # Patching the module's run also catches what the standard library
                # runs for itself, such as `uname -p` for platform.processor().
                if "cwd" not in kwargs:
                    return real_run(cmd, **kwargs)
                if "build" in cmd:
                    return subprocess.CompletedProcess(cmd, 0, "", "")
                root = Path(kwargs["cwd"]).resolve()
                if root == head.resolve():
                    out = example(candidate_median, candidate_p99)
                elif root == base.resolve():
                    out = example(100, 200)
                else:
                    raise AssertionError(f"unexpected cwd {root}")
                return subprocess.CompletedProcess(cmd, 0, out + "\n", "")

            argv = ["whole_world.py", "--root", str(head), "--base-root", str(base),
                    "--out", str(report)]
            with patch.object(sys, "argv", argv), \
                    patch.object(world, "compiler", return_value=("carrot", "test-compiler")), \
                    patch.object(world.subprocess, "run", side_effect=fake_run):
                error = None
                try:
                    with contextlib.redirect_stdout(io.StringIO()):
                        world.main()
                except SystemExit as stopped:
                    error = stopped
            data = json.loads(report.read_text(encoding="utf-8"))
            return error, data

    def test_more_than_ten_percent_slowdown_fails_and_is_in_the_written_report(self):
        error, report = self.run_main(111, 221)
        self.assertIsNotNone(error)
        message = str(error)
        self.assertIn("fixed median", message)
        self.assertIn("more than 10% slower in all pairs", message)
        self.assertEqual(len(report["regressions"]), 8)
        self.assertEqual(len(report["before"]), 3)
        self.assertEqual(len(report["after"]), 3)
        self.assertEqual(report["compiler"], "test-compiler")
        self.assertEqual(report["entities"], 300_000)
        self.assertEqual(report["reverse_sources"], 4096)
        self.assertAlmostEqual(report["rss_bytes_per_entity"]["after"], 80_000_000 / 300_000)
        self.assertAlmostEqual(report["rss_bytes_per_entity"]["before"], 80_000_000 / 300_000)

    def test_exact_ten_percent_boundary_and_faster_build_pass(self):
        for candidate in ((110, 220), (90, 180)):
            with self.subTest(candidate=candidate):
                error, report = self.run_main(*candidate)
                self.assertIsNone(error)
                self.assertEqual(report["regressions"], [])
                self.assertEqual(len(report["after"]), 3)

    def test_ci_runs_benchmark_tests_reports_and_fails_on_regressions(self):
        workflow = (ROOT / ".github/workflows/whole-world.yml").read_text(encoding="utf-8")
        self.assertIn("python -m unittest discover -s benches/tests -p test_whole_world.py", workflow)
        self.assertIn("python benches/whole_world.py --out .sprout/whole-world.json", workflow)
        self.assertRegex(workflow, r"uses: actions/upload-artifact@v4\s+if: always\(\)")
        self.assertIn("BASE_SHA", workflow)
        self.assertIn("--base-root", workflow)
        self.assertIn("Report world benchmark measurements and slowdowns", workflow)
        self.assertIn("GITHUB_STEP_SUMMARY", workflow)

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
