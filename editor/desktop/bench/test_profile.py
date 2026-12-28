"""Parser tests use synthetic numbers only; the engine's native probe supplies the measurements."""
import unittest
import os
import sys
import platform
from profile import DISTRIBUTIONS, PASS, parse, summarize, compare, process_counters, idle_process_metrics, collect_one


def receipt(gpu=False):
    lines = [f"PROFILE entities=10000 dimensions=1180x760 samples_per_action=100 warmup=4 gpu={str(gpu).lower()}"]
    for label in ["small"] * 5 + ["large"]:
        lines.append(f"STARTUP {label} open_ns=1 model_ns=2 first_commit_ns=3 workers_ns=4 ready_ns=10 nodes=250")
    lines.append("IDLE_BEGIN")
    lines.append("IDLE wall_ns=3000000000 pumps=12 redraws=0 min_wait_ms=250")
    for label, count in DISTRIBUTIONS.items():
        values = [10] * count if label == "small-ready" else list(range(1, count + 1))
        summary = summarize(values)
        lines.append(f"LATENCY {label} " + " ".join(f"{k}={v}" for k,v in summary.items()))
        lines.append(f"RAW {label} " + ",".join(map(str, values)))
    if gpu:
        lines.extend(["GPU adapter: test backend=Vulkan software=true", "GPU_STARTUP device_renderer_ns=1 first_fenced_frame_ns=2"])
    lines.append(PASS)
    return "\n".join(lines)


class ReceiptTests(unittest.TestCase):
    def test_exact_oracle_and_nearest_rank(self):
        self.assertEqual(parse(receipt(), False)["distributions"]["select"]["p99_ns"], 99)
        self.assertEqual(parse(receipt(True), True)["adapter"], "test backend=Vulkan software=true")

    def test_reject_incomplete_inconsistent_or_bad_oracle(self):
        for changed in [receipt().replace(PASS, ""), receipt().replace("redraws=0", "redraws=1"),
                        receipt().replace("nodes=250", "nodes=10000"), receipt().replace("p99_ns=99", "p99_ns=98"),
                        receipt().replace("IDLE_BEGIN", ""), receipt(True)]:
            with self.subTest(changed=changed[-60:]), self.assertRaises(ValueError):
                parse(changed, False)
        with self.assertRaises(ValueError):
            parse(receipt(), True)

    def test_idle_process_counter_reporting_and_handshake(self):
        self.assertFalse(idle_process_metrics(None, None, 3_000_000_000)["available"])
        base = {"cpu_ticks": 100, "ticks_per_second": 100, "resident_bytes": 4096}
        after = dict(base, cpu_ticks=101)
        self.assertAlmostEqual(idle_process_metrics(base, after, 3_000_000_000)["cpu_percent_one_core"], 1/3)
        if platform.system() in ("Linux", "Windows"):
            self.assertGreater(process_counters(os.getpid())["resident_bytes"], 0)
        # Synthetic child verifies the actual two-way protocol, not engine perf.
        code = f"""import sys
for line in {receipt().splitlines()!r}:
    print(line, flush=True)
    if line == 'IDLE_BEGIN':
        assert sys.stdin.readline().strip() == 'go'
    elif line.startswith('IDLE '):
        assert sys.stdin.readline().strip() == 'done'
"""
        native = collect_one([sys.executable, "-c", code], False)
        self.assertEqual(native["idle"]["redraws"], 0)
        self.assertIn("available", native["process_idle"])

    def test_comparison_refuses_mismatched_host_and_detects_regression(self):
        row = dict(workload="w", machine_id="m", system=["s"], execution={"cpu_affinity":[0]}, compiler="c", mode="headless", repeat=1,
                   adapter=None, pooled={label: {"p50_ns": 100, "p99_ns": 100} for label in DISTRIBUTIONS})
        self.assertFalse(compare(row, row))
        with self.assertRaises(ValueError):
            compare(row, dict(row, machine_id="other"))
        pooled = {k: v.copy() for k,v in row["pooled"].items()}
        pooled["undo"]["p99_ns"] = 111
        self.assertEqual(len(compare(row, dict(row, pooled=pooled))), 1)


if __name__ == "__main__":
    unittest.main()
