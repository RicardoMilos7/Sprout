import copy
import json
import statistics
import sys
import tempfile
import unittest
from pathlib import Path

RELOAD = Path(__file__).resolve().parents[2] / "spikes" / "reload"
sys.path.insert(0, str(RELOAD))
from check_evidence import PIN, audit, validate  # noqa: E402

# The immutable on-disk fixture came from an older verified toolchain. Test
# the historical receipt without pretending it was produced by today's pin.
FIXTURE_PIN = {"version": "0.12.1", "commit": "831b822ad5d169dc7203901125bfe1020b076fd0",
               "llvm_series": "23.1"}


class Gate(unittest.TestCase):
    def setUp(self):
        self.report = json.loads((RELOAD / "evidence/linux-x64-debug.json").read_text())

    def test_real_native_receipt_and_timing(self):
        count, p50, p99 = validate(self.report, "linux-x64", "debug", pin=FIXTURE_PIN)
        self.assertEqual(count, 1000)
        self.assertLessEqual(p50, p99)

    def test_production_gate_rejects_obsolete_compiler_receipt(self):
        # If the pin advances, old historical evidence must not pass today's
        # gate merely because it was used as a unit-test fixture.
        current = {**FIXTURE_PIN, "commit": "f" * 40}
        with self.assertRaisesRegex(ValueError, "wrong compiler source or LLVM"):
            validate(self.report, "linux-x64", "debug", pin=current)
        if PIN["commit"] != FIXTURE_PIN["commit"]:
            # A release bump is caught by the version, a commit bump by the source.
            with self.assertRaisesRegex(ValueError, "wrong compiler (version|source or LLVM)"):
                validate(self.report, "linux-x64", "debug")

    def test_cross_build_is_not_native(self):
        with self.assertRaisesRegex(ValueError, "wrong native OS"):
            validate(self.report, "windows-x64-msvc", "debug", pin=FIXTURE_PIN)
        self.report["carrot"] = self.report["carrot"].replace("x86_64-unknown-linux-gnu", "aarch64-apple-darwin")
        with self.assertRaisesRegex(ValueError, "wrong compiler host"):
            validate(self.report, "linux-x64", "debug", pin=FIXTURE_PIN)

    def test_wrong_version_short_run_and_shallowed_proof_rejected(self):
        patches = [
            ("measured_swaps", 99), ("profile", "release"),
            ("carrot", self.report["carrot"].replace("831b822ad5d1", "f"*12)),
            ("linux_exact_live_image_checks", 0), ("failure_probes", ["mismatch"]),
            ("retired_artifacts_removed", 1), ("final_score", self.report["final_score"] - 1),
            ("host_swap_us", {"p50":0,"p99":float("nan"),"worst":2}),
        ]
        for key, value in patches:
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate({**self.report, key: value}, "linux-x64", "debug", pin=FIXTURE_PIN)

    def test_differing_tail_cannot_hide_behind_green_summary(self):
        r = copy.deepcopy(self.report)
        for row in r["memory_samples"][-40:]:
            row["rss_kib"] += 64
        with self.assertRaisesRegex(ValueError, "summary disagrees"):
            validate(r, "linux-x64", "debug", pin=FIXTURE_PIN)
        s = r["memory_kib"]["rss_kib"]
        s.update(end=s["end"]+64, max=s["max"]+64,first_to_last_quarter_median_delta=64)
        with self.assertRaisesRegex(ValueError, "grew by"):
            validate(r, "linux-x64", "debug", pin=FIXTURE_PIN)

    def test_full_matrix_never_accepts_linux_only_or_one_profile(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t); linux = d/"reload-linux-x64"; linux.mkdir()
            (linux/"reload-debug.json").write_text(json.dumps(self.report))
            with self.assertRaisesRegex(ValueError,"missing report"):
                audit(d, pin=FIXTURE_PIN)
            (linux/"reload-release.json").write_text((RELOAD/"evidence/linux-x64-release.json").read_text())
            self.assertEqual(len(audit(linux,"linux-x64", pin=FIXTURE_PIN)),2)
            with self.assertRaisesRegex(ValueError,"windows-x64-msvc"):
                audit(d, pin=FIXTURE_PIN)

    def check_control(self, r):
        def gate(report):
            validate(report, "macos-arm64", "release", pin=FIXTURE_PIN)

        def grow(rows, by):
            for row in rows[-40:]:
                row["rss_kib"] += by

        def summarise(report):
            values = [row["rss_kib"] for row in report["memory_samples"]]
            n = len(values) // 4
            report["memory_kib"]["rss_kib"] = {
                "start": values[0], "end": values[-1], "min": min(values), "max": max(values),
                "first_to_last_quarter_median_delta":
                    statistics.median(values[-n:]) - statistics.median(values[:n])}

        # Growth of the host alone is a leak; the same growth in the C control is the loader's.
        grow(r["memory_samples"], 64)
        summarise(r)
        with self.assertRaisesRegex(ValueError, "grew by"):
            gate(r)
        grow(r["control_memory_samples"], 64)
        with self.assertRaisesRegex(ValueError, "control summary"):
            gate(r)
        r["control_median_delta_kib"]["rss_kib"] = 64
        gate(r)
        with self.assertRaisesRegex(ValueError, "control sample"):
            gate({**r, "control_memory_samples": r["control_memory_samples"][1:]})
        with self.assertRaisesRegex(ValueError, "inapplicable control"):
            validate({**self.report, "control_memory_samples": []}, "linux-x64", "debug", pin=FIXTURE_PIN)

    def test_six_fixture_reports_require_one_actual_run_identity(self):
        # Synthetic OS headers exercise validator branches, not host evidence.
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            for name, target, arch, triple in [
                ("linux-x64", "Linux-test", "x86_64", "x86_64-unknown-linux-gnu"),
                ("windows-x64-msvc","Windows-test","AMD64","x86_64-pc-windows-msvc"),
                ("macos-arm64","macOS-test","arm64","aarch64-apple-darwin"),
            ]:
                d = root/("reload-"+name); d.mkdir()
                for profile in ("debug","release"):
                    r = copy.deepcopy(self.report)
                    r.update(profile=profile, target=target, arch=arch, ci={
                        "repository": "RicardoMilos7/Sprout", "run_id":"17","attempt":"1","commit":"a"*40})
                    r["carrot"] = r["carrot"].replace("x86_64-unknown-linux-gnu",triple)
                    if name != "linux-x64":
                        r["linux_exact_live_image_checks"] = 0
                    if name == "macos-arm64":
                        r["darwin_dyld_pair_checks"] = r["measured_swaps"]+r["warmup_swaps"]
                        del r["memory_kib"]["private_kib"]
                        for row in r["memory_samples"]:
                            del row["private_kib"]
                        flat = [{"cycle": row["cycle"], "rss_kib": 1000} for row in r["memory_samples"]]
                        r.update(control_memory_samples=flat, control_median_delta_kib={"rss_kib": 0})
                    (d/f"reload-{profile}.json").write_text(json.dumps(r))
            self.assertEqual(len(audit(root, pin=FIXTURE_PIN)),6)
            bad = root/"reload-macos-arm64"/"reload-release.json"
            self.check_control(json.loads(bad.read_text()))
            r=json.loads(bad.read_text());r["ci"]["attempt"]="2";bad.write_text(json.dumps(r))
            with self.assertRaisesRegex(ValueError,"different runs"):
                audit(root, pin=FIXTURE_PIN)
            r.pop("ci");bad.write_text(json.dumps(r))
            with self.assertRaisesRegex(ValueError,"missing hosted run"):
                audit(root, pin=FIXTURE_PIN)
