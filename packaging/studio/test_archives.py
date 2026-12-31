import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import archives

ROOT = Path(__file__).resolve().parents[2]


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        compiler = archives.compiler_at(self.root)
        compiler.parent.mkdir(parents=True)
        compiler.write_bytes(b"the final installed compiler")
        (self.root / archives.STORE / "libraries").mkdir(parents=True)
        self.info = {"engineCommit": "sprout-commit", "version": "0.1.0", "platform": "linux-x64",
                     "compilerCommit": "carrot-commit", "llvmVersion": "23.1.9"}
        self.checked = archives.STORE / "libraries/sprout_game-0123456789abcdef.ctlib"
        self.compiled = archives.STORE / "libraries/sprout_game-0123456789abcdef.a"
        self.info_file = self.root / archives.INSTALL
        self.prime(self.root, self.info)

    def prime(self, root, info, native_env=None):
        compiler = archives.compiler_at(root)
        identity = archives.digest(compiler)
        (root / archives.STORE / "compiler").write_text(f"{compiler.stat().st_size} {identity}\n", encoding="ascii")
        (root / self.checked).write_bytes(b"checked state")
        (root / self.compiled).write_bytes(b"native code")
        self.manifest = {"schema": 1, "engineCommit": info["engineCommit"], "engineVersion": info["version"],
                         "compilerCommit": info["compilerCommit"], "compilerSha256": identity,
                         "llvmVersion": info["llvmVersion"], "target": archives.TRIPLES[info["platform"]],
                         "profiles": list(archives.PROFILES), "flags": dict(archives.FLAGS),
                         "files": [archives.file_record(root, p) for p in (self.checked, self.compiled)]}
        self.write_manifest()

    def write_manifest(self):
        (self.root / archives.MANIFEST).write_text(json.dumps(self.manifest), encoding="utf-8")

    def test_receipt_requires_final_compiler_and_target(self):
        self.assertEqual(archives.verify(self.root, self.info), self.manifest)
        for field in ("engineCommit", "version", "compilerCommit", "llvmVersion"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "does not match"):
                archives.verify(self.root, self.info | {field: "different"})
        with self.assertRaisesRegex(ValueError, "does not match"):
            archives.verify(self.root, self.info | {"platform": "macos-arm64"})
        archives.compiler_at(self.root).write_bytes(b"a different signed compiler ")
        with self.assertRaisesRegex(ValueError, "different compiler"):
            archives.verify(self.root, self.info)

    def test_missing_corrupt_or_unexpected_archives(self):
        (self.root / self.checked).write_bytes(b"changed state")
        with self.assertRaisesRegex(ValueError, "changed SDK"):
            archives.verify(self.root, self.info)
        (self.root / self.checked).unlink()
        with self.assertRaisesRegex(ValueError, "not a regular library archive"):
            archives.verify(self.root, self.info)
        (self.root / self.checked).write_bytes(b"checked state")
        self.manifest["files"].append(self.manifest["files"][0])
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, "duplicate archive"):
            archives.verify(self.root, self.info)
        self.manifest["files"].pop()
        self.manifest["files"][0]["file"] = "../outside.ctlib"
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, "unexpected or duplicate archive"):
            archives.verify(self.root, self.info)

    def test_rejects_stale_target_profile_flags_pin_and_engine_commit(self):
        original = json.loads(json.dumps(self.manifest))
        changes = {
            "schema": 2,
            "engineCommit": "another-engine-commit",
            "engineVersion": "9.9.9",
            "compilerCommit": "another-compiler-commit",
            "llvmVersion": "23.2.0",
            "target": "wasm32-unknown-unknown",
        }
        for field, value in changes.items():
            with self.subTest(field=field):
                self.manifest = json.loads(json.dumps(original))
                self.manifest[field] = value
                self.write_manifest()
                with self.assertRaisesRegex(ValueError, "does not match"):
                    archives.verify(self.root, self.info)
        for value in (["dev"], ["release", "dev"], ["dev", "release", "test"]):
            with self.subTest(profiles=value):
                self.manifest = json.loads(json.dumps(original))
                self.manifest["profiles"] = value
                self.write_manifest()
                with self.assertRaisesRegex(ValueError, "does not match"):
                    archives.verify(self.root, self.info)
        for value in (None, [], {**archives.FLAGS, "debug": True},
                      {**archives.FLAGS, "sanitize": ["address"]},
                      {**archives.FLAGS, "targetCpu": "native"}):
            with self.subTest(flags=value):
                self.manifest = json.loads(json.dumps(original))
                if value is None:
                    self.manifest.pop("flags", None)
                else:
                    self.manifest["flags"] = value
                self.write_manifest()
                with self.assertRaisesRegex(ValueError, "does not match"):
                    archives.verify(self.root, self.info)
        for target in ("aarch64-apple-darwin", "aarch64-linux-android", "aarch64-apple-ios",
                       "wasm32-unknown-unknown", "wasm32-wasip1"):
            with self.subTest(target=target):
                self.manifest = json.loads(json.dumps(original))
                self.manifest["target"] = target
                self.write_manifest()
                with self.assertRaisesRegex(ValueError, "does not match"):
                    archives.verify(self.root, self.info)
        self.manifest = original
        self.write_manifest()
        self.assertEqual(archives.verify(self.root, self.info), original)

    def test_missing_or_broken_receipt_and_extra_files_are_rejected(self):
        (self.root / archives.MANIFEST).unlink()
        with self.assertRaisesRegex(ValueError, "missing or unreadable"):
            archives.verify(self.root, self.info)
        (self.root / archives.MANIFEST).write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "missing or unreadable"):
            archives.verify(self.root, self.info)
        (self.root / archives.MANIFEST).write_text("[]", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "invalid library archive receipt"):
            archives.verify(self.root, self.info)
        self.write_manifest()
        extra = self.root / archives.STORE / "libraries" / "sprout_extra-0123456789abcdef.ctlib"
        extra.write_bytes(b"unlisted")
        with self.assertRaisesRegex(ValueError, "file set differs"):
            archives.verify(self.root, self.info)
        extra.unlink()
        (self.root / archives.STORE / "compiler").unlink()
        with self.assertRaisesRegex(ValueError, "missing compiler identity"):
            archives.verify(self.root, self.info)
        self.prime(self.root, self.info)
        self.manifest["files"] = []
        self.write_manifest()
        for item in (self.root / archives.STORE / "libraries").iterdir():
            item.unlink()
        (self.root / archives.STORE / "libraries").rmdir()
        with self.assertRaisesRegex(ValueError, "missing SDK library directory"):
            archives.verify(self.root, self.info)

    def test_seed_stages_checked_and_native_libraries_with_checksums(self):
        root = self.root / "seed-root"
        compiler = archives.compiler_at(root)
        compiler.parent.mkdir(parents=True)
        compiler.write_bytes(b"seed compiler")
        engine = root / archives.PORTABLE_ENGINE
        (engine / "packages/game").mkdir(parents=True)
        (engine / "packages/game/carrot.toml").write_text("[package]\nname = \"sprout_game\"\n", encoding="utf-8")
        info = {"engineCommit": "engine-commit", "version": "0.1.0", "platform": "linux-x64",
                "compilerCommit": "carrot-commit", "llvmVersion": "23.1.9"}
        written = {}

        def fake_build(root_arg, game, profile, output, env):
            cache = Path(env["CARROT_HOME"]) / "cache/std"
            libraries = cache / "libraries"
            libraries.mkdir(parents=True, exist_ok=True)
            files = {
                cache / "std-0123456789abcdef.bstd": f"std-{profile}".encode(),
                libraries / "sprout_game-0123456789abcdef.ctlib": f"checked-{profile}".encode(),
                libraries / "sprout_game-0123456789abcdef-12345678.a": f"native-{profile}".encode(),
                libraries / "sprout_core-1111111111111111-22222222.code": b"code metadata",
                cache / "ignored.bstd": b"unrecognized std name",
                libraries / "not-a-member.txt": b"unrecognized library",
            }
            for path, data in files.items():
                path.write_bytes(data)
                written[path.name] = data
            return 0.25, ""

        with patch.object(archives, "run_build", side_effect=fake_build) as build:
            archives.seed(root, info)
        self.assertEqual(build.call_count, 2)
        self.assertEqual([c.args[2] for c in build.call_args_list], ["dev", "release"])
        manifest = archives.verify(root, info)
        self.assertEqual(manifest["engineCommit"], info["engineCommit"])
        self.assertEqual(manifest["compilerCommit"], info["compilerCommit"])
        self.assertEqual(manifest["profiles"], ["dev", "release"])
        self.assertEqual(manifest["flags"], archives.FLAGS)
        names = {Path(row["file"]).name for row in manifest["files"]}
        self.assertEqual(names, {
            "std-0123456789abcdef.bstd",
            "sprout_game-0123456789abcdef.ctlib",
            "sprout_game-0123456789abcdef-12345678.a",
            "sprout_core-1111111111111111-22222222.code",
        })
        self.assertNotIn("ignored.bstd", names)
        self.assertNotIn("not-a-member.txt", names)
        for row in manifest["files"]:
            installed = root / row["file"]
            self.assertEqual(installed.stat().st_size, row["bytes"])
            self.assertEqual(archives.digest(installed), row["sha256"])
        # Each copied file is the bytes from the last priming build.
        for name, expected in {
            "std-0123456789abcdef.bstd": b"std-release",
            "sprout_game-0123456789abcdef.ctlib": b"checked-release",
            "sprout_game-0123456789abcdef-12345678.a": b"native-release",
        }.items():
            match = next(row for row in manifest["files"] if Path(row["file"]).name == name)
            self.assertEqual((root / match["file"]).read_bytes(), expected)

    def test_seed_refuses_libraries_without_checked_or_native_game_archive(self):
        root = self.root / "incomplete"
        compiler = archives.compiler_at(root)
        compiler.parent.mkdir(parents=True)
        compiler.write_bytes(b"compiler")
        engine = root / archives.PORTABLE_ENGINE
        (engine / "packages/game").mkdir(parents=True)
        (engine / "packages/game/carrot.toml").write_text("[package]\n", encoding="utf-8")

        def fake_build(root_arg, game, profile, output, env):
            libraries = Path(env["CARROT_HOME"]) / "cache/std/libraries"
            libraries.mkdir(parents=True, exist_ok=True)
            (libraries / "sprout_game-0123456789abcdef.ctlib").write_bytes(b"checked only")
            return 0.1, ""

        with patch.object(archives, "run_build", side_effect=fake_build):
            with self.assertRaisesRegex(ValueError, "both checked and compiled"):
                archives.seed(root, {"engineCommit": "e", "version": "0.1.0", "platform": "linux-x64",
                                     "compilerCommit": "c", "llvmVersion": "23.1.9"})

    def test_qualify_reports_cold_pair_and_installed_link_inputs(self):
        game = self.root / "game"
        game.mkdir()
        work = self.root / "work"
        work.mkdir()
        native_env = None if os.name == "nt" else {"CARROT_CC": "/usr/bin/cc"}
        calls = []

        def fake_build(root_arg, game_arg, profile, output, env):
            calls.append(dict(env))
            if len(calls) == 1:
                if os.name != "nt":
                    Path(env["SPROUT_ARCHIVE_LINK_LOG"]).write_text(
                        json.dumps([str(root_arg / self.compiled)]) + "\n", encoding="utf-8")
                trace = "check bodies 12 cached\n" if os.name == "nt" else "phase link\n"
                return 1.25, trace
            return 9.5, "source build\n"

        with patch.object(archives, "run_build", side_effect=fake_build):
            answer = archives.qualify(self.root, self.info, game, work, native_env)
        self.assertEqual(answer["profile"], "dev")
        self.assertEqual(answer["shippedArchiveSeconds"], 1.25)
        self.assertEqual(answer["sourceSeconds"], 9.5)
        self.assertEqual(answer["regeneratedEngineArchives"], 0)
        expected = [] if os.name == "nt" else [self.compiled.as_posix()]
        self.assertEqual(answer["linkedInstalledArchives"], expected)
        self.assertEqual(len(calls), 2)
        self.assertNotIn("CARROT_NO_LIBRARY_CODE", calls[0])
        self.assertEqual(calls[1]["CARROT_NO_LIBRARY_CODE"], "1")
        self.assertEqual(calls[1]["CARROT_NO_STD_ROUND"], "1")
        self.assertNotEqual(calls[0]["CARROT_HOME"], calls[1]["CARROT_HOME"])
        self.assertEqual(calls[0]["CARROT_TARGET_DIR"], str(work / "archive-cold-target"))
        self.assertEqual(calls[1]["CARROT_TARGET_DIR"], str(work / "source-cold-target"))

    def test_qualify_rejects_rebuilt_or_missing_installed_archives(self):
        game = self.root / "game"
        game.mkdir()
        for mode in ("regenerated", "uncached"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as temp:
                work = Path(temp)
                calls = []

                def fake_build(root_arg, game_arg, profile, output, env):
                    calls.append(dict(env))
                    if len(calls) == 1:
                        if mode == "regenerated":
                            libraries = Path(env["CARROT_HOME"]) / "cache/std/libraries"
                            libraries.mkdir(parents=True, exist_ok=True)
                            (libraries / "sprout_game-0123456789abcdef.ctlib").write_bytes(b"rebuilt")
                        elif os.name == "nt":
                            return 1.0, "check bodies 0 cached\n"
                        else:
                            Path(env["SPROUT_ARCHIVE_LINK_LOG"]).write_text("[]\n", encoding="utf-8")
                        return 1.0, ""
                    return 2.0, ""

                native_env = None if os.name == "nt" else {"CARROT_CC": "/usr/bin/cc"}
                with patch.object(archives, "run_build", side_effect=fake_build):
                    if mode == "regenerated":
                        with self.assertRaisesRegex(ValueError, "installed libraries were not used"):
                            archives.qualify(self.root, self.info, game, work, native_env)
                    elif os.name == "nt":
                        with self.assertRaisesRegex(ValueError, "observe reused checked bodies"):
                            archives.qualify(self.root, self.info, game, work, native_env)
                    else:
                        with self.assertRaisesRegex(ValueError, "did not name the installed"):
                            archives.qualify(self.root, self.info, game, work, native_env)

    def test_finalizing_rekeys_against_mutated_executable(self):
        self.info_file.write_text(json.dumps(self.info | {"seedEngineLibraryArchives": True}), encoding="utf-8")
        executable = archives.compiler_at(self.root)
        executable.write_bytes(b"re-signed compiler")
        with patch.object(archives, "seed", side_effect=self.prime) as seed:
            archives.finalize(self.root)
            self.assertTrue(json.loads(self.info_file.read_text())["engineLibraryArchives"])
            self.assertEqual(archives.verify(self.root, self.info)["compilerSha256"], archives.digest(executable))
            archives.finalize(self.root)
            seed.assert_called_once()

    def test_only_native_host_targets_are_shipped_and_exports_request_their_target(self):
        self.assertEqual(set(archives.TRIPLES.values()), {
            "x86_64-unknown-linux-gnu", "aarch64-apple-darwin", "x86_64-pc-windows-msvc",
        })
        for unsupported in ("wasm32-browser", "wasm32-unknown-unknown", "wasm32-wasip1",
                            "aarch64-linux-android", "x86_64-linux-android",
                            "aarch64-apple-ios", "aarch64-apple-ios-sim"):
            self.assertNotIn(unsupported, archives.TRIPLES.values())
        export = (ROOT / "cli/src/export_tools.ct").read_text(encoding="utf-8")
        self.assertIn("let cross = BundleTarget.host() != Option.Some(selected)", export)
        self.assertRegex(export, r'if cross \{\s*command\.arg\("--target"\)\s*command\.arg\(selected\.triple\(\)\)')
        mobile = (ROOT / "cli/src/mobile_export.ct").read_text(encoding="utf-8")
        self.assertRegex(mobile, r'"--target",\s*triple')
        for triple in ("aarch64-linux-android", "x86_64-linux-android",
                       "aarch64-apple-ios", "aarch64-apple-ios-sim"):
            self.assertIn(triple, mobile)

    def test_archive_environment_is_not_the_developers_cache(self):
        home = self.root / "isolated"
        env = archives.archive_env(self.root, home, {
            "PATH": "/native/bin", "LD_LIBRARY_PATH": "/native/llvm",
            "CARROT_HOME": "wrong", "CARROT_NO_LIBRARY_CODE": "1", "SPROUT_ROOT": "wrong",
        })
        self.assertEqual(Path(env["CARROT_HOME"]), home)
        self.assertEqual(Path(env["CARROT_PACKAGES"]), self.root / "toolchain/packages")
        self.assertEqual(env["LD_LIBRARY_PATH"], "/native/llvm")
        self.assertNotIn("CARROT_NO_LIBRARY_CODE", env)
        self.assertNotIn("SPROUT_ROOT", env)


if __name__ == "__main__":
    unittest.main()
