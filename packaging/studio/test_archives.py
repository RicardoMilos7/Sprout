import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import archives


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
                         "profiles": list(archives.PROFILES),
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
