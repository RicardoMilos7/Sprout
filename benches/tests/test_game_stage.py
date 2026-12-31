"""Fail closed on missing measurements, different workloads and regressions."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import game_stage as bench


def mock_receipt():
    r = dict(workload="fixture", machine_id="same-host", system=["host"], compiler="pinned", processes=3, frames=5)
    r["results"] = {str(n): {op: {"max_heap_requests": int(op not in bench.FRAMED), "time_ns": {"median": 100, "p99": 1_000_000}}
                              for op in bench.OPS} for n in bench.SIZES}
    return r


class Gate(unittest.TestCase):
    def test_exact_budget_and_same_host(self):
        base = mock_receipt()
        r = copy.deepcopy(base)
        r["results"]["1000"]["events"]["time_ns"]["p99"] = 1_100_000
        self.assertEqual(bench.verify(r, base), [])
        r["results"]["1000"]["events"]["time_ns"]["p99"] = 1_100_001
        self.assertTrue(bench.verify(r, base))
        r = copy.deepcopy(base)
        r["results"]["1000"]["events"]["time_ns"]["median"] = 111
        self.assertTrue(bench.verify(r, base))
        # One late sample of a few microseconds is the machine, not the code.
        for x, late in ((base, 10_700), (r, 30_700)):
            x["results"]["1000"]["events"]["time_ns"] = {"median": 100, "p99": late}
        self.assertEqual(bench.verify(r, base), [])
        r["results"]["1000"]["events"]["time_ns"]["p99"] = 30_701
        self.assertTrue(bench.verify(r, base))
        r["machine_id"] = "elsewhere"
        with self.assertRaises(ValueError):
            bench.verify(r, base)

    def test_a_phase_that_runs_once_may_need_one_more_page_of_memory(self):
        base = mock_receipt()
        r = copy.deepcopy(base)
        r["results"]["1000"]["remove-compare"]["time_ns"]["median"] = 20_100
        self.assertEqual(bench.verify(r, base), [])
        r["results"]["1000"]["remove-compare"]["time_ns"]["median"] = 20_101
        self.assertTrue(bench.verify(r, base))

    def test_a_slower_time_must_repeat_but_a_budget_need_not(self):
        base = mock_receipt()
        def slow(*ops):
            r = copy.deepcopy(base)
            for op in ops:
                r["results"]["1000"][op]["time_ns"]["median"] = 200
            return bench.verify(r, base)
        self.assertEqual(bench.repeated(slow("events"), slow("iterate")), [])
        self.assertEqual(len(bench.repeated(slow("events", "iterate"), slow("iterate"))), 1)
        with tempfile.TemporaryDirectory() as folder:
            def saved(name, receipt):
                path = Path(folder) / name
                path.write_text(json.dumps(receipt))
                return path
            slower = copy.deepcopy(base)
            slower["results"]["1000"]["events"]["time_ns"]["median"] = 200
            same, worse = saved("same", base), saved("worse", slower)
            errors = bench.verify(slower, base)
            bench.finish(errors, [(same, worse), (same, same)])
            with self.assertRaises(SystemExit):
                bench.finish(errors, [(same, worse), (same, worse)])
            with self.assertRaises(SystemExit):
                bench.finish(errors, [])
        greedy = copy.deepcopy(base)
        greedy["results"]["1000"]["iterate"]["max_heap_requests"] = 1
        self.assertEqual(len(bench.repeated(bench.verify(greedy, base), [])), 1)

    def test_zero_counter_cannot_stand_in_for_instrumentation(self):
        r = mock_receipt()
        r["results"]["10000"]["spawn"]["max_heap_requests"] = 0
        self.assertTrue(bench.verify(r))
        for op in bench.FRAMED:
            r = mock_receipt()
            r["results"]["10000"][op]["max_heap_requests"] = 1
            self.assertTrue(bench.verify(r), op)

    def test_missing_operation_or_truncated_burst(self):
        n = 10000
        out = []
        for op in bench.ONCE | bench.FRAMED:
            for _ in range(1 if op in bench.ONCE else 5):
                out.append((n, op, n, 7, 0))
        for i in range(0, n, 1024):
            out.extend([(n, "events", min(n - i, 1024), 7, 1),
                        (n, "events-compare", n, 7, 0)])
        self.assertEqual(set(bench.validate(out, n, 5)), bench.OPS)
        with self.assertRaises(ValueError):
            bench.validate(out[:-1], n, 5)
        broken = list(out)
        broken[-2] = (n, "events", 1024, 7, 1)
        with self.assertRaises(ValueError):
            bench.validate(broken, n, 5)

    def test_unrelated_log_lines_are_not_samples(self):
        self.assertEqual(bench.records("a progress message", "time"), [])
        with self.assertRaises(ValueError):
            bench.records("stage-scale time 1000 idle-frame 1000 -1 0", "time")
