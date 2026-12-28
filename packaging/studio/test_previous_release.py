import json
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
import unittest
from unittest.mock import patch

import previous_release as previous

PIN = {"version": "0.13.1", "commit": "a" * 40, "llvm_series": "23.1"}


class OldProjects(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.root = Path(self.home.name) / "explicit repo"
        self.root.mkdir()
        self.git("init", "--quiet")
        self.git("config", "user.name", "test")
        self.git("config", "user.email", "test@invalid.example")
        (self.root / "editor/desktop").mkdir(parents=True)
        (self.root / "toolchain").mkdir()
        (self.root / "toolchain/carrot.json").write_text(json.dumps(PIN))
        (self.root / "packages").mkdir()
        for sample in previous.SAMPLES:
            folder = self.root / sample
            folder.mkdir(parents=True)
            (folder / "scene.sprout.json").write_text("tagged scene")
            (folder / "carrot.toml").write_text("tagged manifest")
        self.version("0.9.9")
        self.git("tag", "v0.9.9")
        self.version("0.10.0")
        self.git("tag", "-a", "v0.10.0", "-m", "stable")
        self.git("tag", "v99.0.0-rc.1")
        self.old = self.git("rev-parse", "HEAD")
        # A current example is not evidence that the earlier project still works.
        (self.root / previous.SEED / "scene.sprout.json").write_text("candidate only")
        self.version("0.11.0")
        self.git("tag", "v0.11.0")

    def git(self, *args):
        return sp.check_output(["git", "-C", self.root, *args], text=True, stderr=sp.PIPE).strip()

    def version(self, value):
        (self.root / "editor/desktop/carrot.toml").write_text(f'[package]\nversion="{value}"\n')
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", value)

    def test_numeric_predecessor_annotated_tag_and_shallow_refusal(self):
        _, cur, old = previous.select(self.root, "v0.11.0")
        self.assertEqual((cur, old), ("0.11.0", ("v0.10.0", self.old)))
        with self.assertRaises(ValueError):
            previous.select(self.root, "v0.10.0")
        shallow = Path(self.home.name) / "shallow"
        sp.run(["git", "clone", "--quiet", "--depth", "1", self.root.as_uri(), shallow], check=True)
        with self.assertRaisesRegex(ValueError, "shallow"):
            previous.select(shallow)

    def test_first_release_explicitly_not_applicable_and_same_version_main_retests(self):
        self.git("tag", "-d", "v0.9.9", "v0.10.0")
        report = previous.qualify(self.root, release_tag="v0.11.0", studio=None, compiler=None,
                                  engine=None, packages=None, env={})
        self.assertEqual(report["status"], "no-previous-stable-release")
        self.assertEqual(report["samples"], {})
        self.git("commit", "--allow-empty", "--quiet", "-m", "development")
        _, cur, old = previous.select(self.root)
        self.assertEqual((cur, old[0]), ("0.11.0", "v0.11.0"))

    def exercise(self, *, reject=None, checkpoint=lambda _: None):
        def runner(argv, cwd, env):
            if "--upgrade-smoke-from" in argv:
                p = argv[2]
                self.assertEqual((p / "scene.sprout.json").read_text(), "tagged scene")
                data = {"version": "0.10.0"}
                (p / previous.RECORD).write_text(json.dumps(data))
                backup = p.with_name(p.name + "-sprout-backup-1")
                shutil.copytree(p, backup)
                if reject == "backup":
                    (backup / "scene.sprout.json").write_text("lost")
                data["version"] = "0.11.0"
                (p / previous.RECORD).write_text(json.dumps(data))
                return json.dumps({"previous": "0.10.0", "current": "0.11.0", "backup": str(backup)})
            if "--play-smoke" in argv:
                if reject == "no_play" or (reject == "no_seed_play" and argv[2].name == "script-demo"):
                    return "All good"
                if reject == "modified":
                    (argv[2] / "scene.sprout.json").write_text("overwritten")
                return "Studio played 6 objects in process 123, paused, stepped one frame, resumed, restarted and stopped it; the edit scene is unchanged."
            if "build" in argv:
                if reject != "no_native_link":
                    Path(argv[argv.index("-o") + 1]).write_bytes(b"fixture-only native artifact")
            else:
                self.assertIn("check", argv)
            self.assertEqual(cwd.name, "script-demo")
            self.assertIn("--offline", argv)
            self.assertTrue((cwd / "../../packages").is_dir())
            return ""

        with patch.object(previous, "receipt", return_value={"commit": "a"*12, "llvm": "23.1.9"}):
            return previous.qualify(self.root, release_tag="v0.11.0", studio=Path("studio"),
                compiler=Path("carrot"), engine=self.root, packages=self.root / "packages",
                env={"PATH": ""}, run_cmd=runner, checkpoint=checkpoint)

    def test_restores_only_previous_bytes_and_requires_each_independent_receipt(self):
        result = self.exercise()
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["priorCommit"], self.old)
        self.assertEqual(set(result["samples"]), set(previous.SAMPLES))
        self.assertTrue(result["samples"][previous.SEED]["checkedCarrotSource"])
        for failure, message in (("backup", "bytes changed"), ("no_play", "real game process"), ("modified", "bytes changed"), ("no_native_link", "preflight library")):
            with self.subTest(failure=failure), self.assertRaisesRegex(ValueError, message):
                self.exercise(reject=failure)

    def test_failed_release_keeps_earlier_sample_receipt_and_exact_failing_stage(self):
        path = Path(self.home.name) / "reports" / "previous-projects.json"
        with self.assertRaisesRegex(ValueError, "real game process"):
            self.exercise(reject="no_seed_play", checkpoint=lambda data: previous.save_report(path, data))
        got = json.loads(path.read_bytes())
        self.assertEqual((got["status"], got["sample"], got["stage"]),
                         ("failed", previous.SEED, "native-studio-open-play-and-restart"))
        self.assertEqual(set(got["samples"]), {previous.GARDEN})
        self.assertTrue(got["samples"][previous.GARDEN]["checkedBackup"])
        self.assertFalse(path.with_suffix(".json.tmp").exists())

    def test_only_previously_owned_glue_can_regenerate_and_never_in_backup(self):
        tree = Path(self.home.name) / "game"
        (tree / "src").mkdir(parents=True)
        for path, prefix in previous.GENERATED_PREFIX.items():
            (tree / path).write_bytes(prefix + b"; old generated body")
        custom = tree / "src/custom.ct"
        custom.write_bytes(previous.GENERATED_PREFIX["src/lib.ct"] + b"; still a user file")
        before = previous.digest_tree(tree)
        owned = {p for p in before if previous.generator_owned(tree, p)}
        self.assertEqual(owned, set(previous.GENERATED_PREFIX))
        (tree / "src/lib.ct").write_bytes(previous.GENERATED_PREFIX["src/lib.ct"] + b"; new generated body")
        self.assertEqual(previous.same_authored(tree, before, may_refresh=owned), ["src/lib.ct"])
        with self.assertRaisesRegex(ValueError, "Authored bytes changed"):
            previous.same_authored(tree, before)  # Backup has no exemptions.
        (tree / "src/lib.ct").write_bytes(b"fn hand_written() {}")
        with self.assertRaisesRegex(ValueError, "Authored bytes changed"):
            previous.same_authored(tree, before, may_refresh=owned)
        # A previous hand-written lib.ct does not become disposable if a
        # future generator (incorrectly) replaces it with a marked file.
        old = previous.digest_tree(tree)
        eligible = {p for p in old if previous.generator_owned(tree, p)}
        (tree / "src/lib.ct").write_bytes(previous.GENERATED_PREFIX["src/lib.ct"])
        with self.assertRaisesRegex(ValueError, "Authored bytes changed"):
            previous.same_authored(tree, old, may_refresh=eligible)

    def test_mistagged_predecessor_is_an_error_not_an_excuse_to_skip(self):
        self.git("tag", "v0.10.9", self.old)
        with self.assertRaisesRegex(ValueError, "does not match"):
            previous.select(self.root, "v0.11.0")


if __name__ == "__main__":
    unittest.main()
