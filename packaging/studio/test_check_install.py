import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import archives
import check_install


class InstalledArchiveConsumptionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "sdk"
        self.root.mkdir()
        self.commit = "abcdef1234567890abcdef1234567890abcdef12"
        self.marker = {
            "schema": 1, "product": "Sprout Studio", "installed": True,
            "version": "0.1.0", "platform": "linux-x64",
            "engineCommit": "engine-commit", "compilerCommit": self.commit,
            "compilerVersion": "0.14.0", "llvmVersion": "23.1.9",
            "engineLibraryArchives": True,
        }
        compiler = archives.compiler_at(self.root)
        compiler.parent.mkdir(parents=True)
        compiler.write_bytes(b"the final installed compiler")
        identity = archives.digest(compiler)
        store = self.root / archives.STORE
        libraries = store / "libraries"
        libraries.mkdir(parents=True)
        (store / "compiler").write_text(f"{compiler.stat().st_size} {identity}\n", encoding="ascii")
        files = [store / "libraries/sprout_game-0123456789abcdef.ctlib",
                 store / "libraries/sprout_game-0123456789abcdef-12345678.a"]
        files[0].write_bytes(b"checked engine state")
        files[1].write_bytes(b"native engine archive")
        manifest = {
            "schema": 1, "engineCommit": self.marker["engineCommit"],
            "engineVersion": self.marker["version"], "compilerCommit": self.commit,
            "compilerSha256": identity, "llvmVersion": self.marker["llvmVersion"],
            "target": archives.TRIPLES[self.marker["platform"]],
            "profiles": list(archives.PROFILES), "flags": dict(archives.FLAGS),
            "files": [archives.file_record(self.root, path.relative_to(self.root)) for path in files],
        }
        (self.root / archives.MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        (self.root / archives.INSTALL).write_text(json.dumps(self.marker, indent=2) + "\n", encoding="utf-8")
        (self.root / "LICENSE").write_text("Sprout MIT\n", encoding="utf-8")
        (self.root / "toolchain").mkdir(exist_ok=True)
        (self.root / "toolchain/carrot.json").write_text('{"commit": "pin"}\n', encoding="utf-8")
        portable = self.root / archives.PORTABLE_ENGINE
        for what in ("LICENSE", "toolchain/carrot.json"):
            target = portable / what
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((self.root / what).read_bytes())
        (self.root / "editor/demo").mkdir(parents=True)
        (self.root / "editor/demo/note.ct").write_text("demo\n", encoding="utf-8")

    def fake_run(self, events, wrong_project=None):
        def run(cmd, cwd, env):
            args = [str(part) for part in cmd]
            events.append(("run", args, dict(env)))
            if args[0].endswith(("carrot", "carrot.exe")) and args[1] == "--version":
                return f"carrot {self.marker['compilerVersion']}\ncommit: {self.commit[:12]}\n"
            if len(args) > 2 and args[1:3] == ["game", "new"]:
                sample = Path(cwd) / "sample"
                sample.mkdir()
                project = wrong_project or {"name": "sample", "version": self.marker["version"], "template": "mover"}
                (sample / "sprout.project.json").write_text(json.dumps(project), encoding="utf-8")
                return '{"ready": true}\n'
            if len(args) > 2 and args[1:3] == ["game", "run"]:
                return '{"end": {"frame": 2, "bodies": [1]}}\n'
            if "--crash-smoke" in args:
                return "Four crashes of the game left Studio open, with its unsaved scene and code.\n"
            if "--play-smoke" in args:
                return ("Studio played 3 objects in process 201, paused, stepped one frame, "
                        "resumed, restarted and stopped it; the edit scene is unchanged.\n")
            self.fail(f"unexpected command: {args}")
        return run

    def test_check_install_consumes_archives_and_compares_source_behavior(self):
        events = []

        def qualify(*args, **kwargs):
            events.append(("qualify", args, kwargs))
            return {"regressions": []}

        with patch.object(check_install, "run", side_effect=self.fake_run(events)), \
                patch.object(check_install, "qualify", side_effect=qualify):
            check_install.check(self.root, require_archives=True)
        kinds = [event[0] for event in events]
        self.assertEqual(kinds[:3], ["run", "run", "qualify"])
        self.assertEqual(kinds.count("qualify"), 1)
        # Ownership of the empty compiler cache and the sample path passed to qualify.
        qualified = next(event for event in events if event[0] == "qualify")
        args = qualified[1]
        self.assertEqual(args[0], self.root)
        self.assertEqual(args[1], self.marker)
        self.assertEqual(args[2].name, "sample")
        self.assertTrue(args[2].is_absolute())
        self.assertEqual(args[4]["CARROT_HOME"], str(args[3] / "compiler-cache"))
        new_env = next(event[2] for event in events if event[0] == "run" and event[1][1:3] == ["game", "new"])
        self.assertEqual(new_env["CARROT_HOME"], args[4]["CARROT_HOME"])
        runs = [event for event in events if event[0] == "run" and len(event[1]) > 2 and event[1][1:3] == ["game", "run"]]
        self.assertEqual(len(runs), 2)
        cached_env, source_env = runs[0][2], runs[1][2]
        self.assertEqual(cached_env["CARROT_HOME"], str(args[3] / "compiler-cache"))
        self.assertEqual(source_env["CARROT_HOME"], str(args[3] / "source-play-home"))
        self.assertNotEqual(cached_env["CARROT_HOME"], source_env["CARROT_HOME"])
        self.assertEqual(source_env["CARROT_NO_LIBRARY_CODE"], "1")
        self.assertEqual(source_env["CARROT_NO_STD_ROUND"], "1")
        self.assertNotIn("CARROT_NO_LIBRARY_CODE", cached_env)

    def test_require_archives_rejects_a_source_only_installer(self):
        marker = dict(self.marker)
        marker.pop("engineLibraryArchives")
        (self.root / archives.INSTALL).write_text(json.dumps(marker), encoding="utf-8")
        events = []
        with patch.object(check_install, "run", side_effect=self.fake_run(events)):
            with self.assertRaisesRegex(ValueError, "did not include checked engine libraries"):
                check_install.check(self.root, require_archives=True)
        self.assertEqual(events, [])

    def test_broken_archive_and_wrong_portable_engine_fail_before_compiling(self):
        damaged = self.root / archives.STORE / "libraries/sprout_game-0123456789abcdef.ctlib"
        damaged.write_bytes(b"damaged engine state")
        events = []
        with patch.object(check_install, "run", side_effect=self.fake_run(events)):
            with self.assertRaisesRegex(ValueError, "changed SDK library file"):
                check_install.check(self.root, require_archives=True)
        self.assertEqual(events, [])
        damaged.write_bytes(b"checked engine state")
        (self.root / archives.PORTABLE_ENGINE / "toolchain/carrot.json").write_text('{"commit": "other"}\n', encoding="utf-8")
        with patch.object(check_install, "run", side_effect=self.fake_run(events)):
            with self.assertRaisesRegex(ValueError, "portable engine is missing its original toolchain/carrot.json"):
                check_install.check(self.root, require_archives=True)
        self.assertEqual(events, [])

    def test_new_game_must_come_from_the_installed_engine(self):
        events = []
        with patch.object(check_install, "run", side_effect=self.fake_run(
                events, wrong_project={"name": "sample", "version": "9.9.9", "template": "top-down"})), \
                patch.object(check_install, "qualify") as qualify:
            with self.assertRaisesRegex(ValueError, "wrong installed engine"):
                check_install.check(self.root, require_archives=True)
        qualify.assert_not_called()

    def test_qualification_failure_is_not_silently_accepted(self):
        events = []
        with patch.object(check_install, "run", side_effect=self.fake_run(events)), \
                patch.object(check_install, "qualify", side_effect=ValueError("source behavior differed")):
            with self.assertRaisesRegex(ValueError, "source behavior differed"):
                check_install.check(self.root, require_archives=True)
        self.assertFalse(any(event[1][1:3] == ["game", "run"] for event in events))


if __name__ == "__main__":
    unittest.main()
