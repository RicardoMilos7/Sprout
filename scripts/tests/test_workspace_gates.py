"""The bounded per-member gate must cover the whole metadata workspace."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check import workspace_packages


class WorkspaceGates(unittest.TestCase):
    def test_exact_members_sorted_and_no_dependencies_joined(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            packages = []
            for name in ("b", "a", "dependency"):
                manifest = root / name / "carrot.toml"
                manifest.parent.mkdir()
                manifest.touch()
                packages.append({"name": name, "manifest_path": str(manifest)})
            graph = {"workspace_members": ["b", "a"], "packages": packages}
            self.assertEqual(workspace_packages(graph, root),
                             [(root / name).resolve() for name in ("a", "b")])
            for bad_members in ([], ["a", "a"], ["missing"]):
                with self.subTest(bad_members=bad_members), self.assertRaises(ValueError):
                    workspace_packages({**graph, "workspace_members": bad_members}, root)
            with self.assertRaises(ValueError):
                workspace_packages({**graph, "packages": packages + [packages[0]]}, root)

    def test_shares_cover_every_package_once_and_spread_the_slow_ones(self):
        from check import HEAVY, share_of
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            packages = [root / path for path in ["packages/a", "packages/b", "packages/c", *HEAVY]]
            shares = [share_of(packages, root, f"{n}/3") for n in (1, 2, 3)]
            self.assertEqual(sorted(sum(shares, [])), sorted(packages))
            self.assertEqual([share[0] for share in shares], [root / path for path in HEAVY[:3]])
            self.assertEqual(share_of(packages, root, "1/1")[:5], [root / path for path in HEAVY])
            for bad in ("0/2", "3/2"):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    share_of(packages, root, bad)

    def test_symlinked_workspace_preserves_identity_and_refuses_escapes(self):
        # macOS temp roots commonly spell /private/var as /var. Exercise the
        # same alias on other POSIX hosts; do not make a Windows symlink a CI prerequisite.
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            real = base / "workspace"
            alias = base / "alias"
            (real / "app").mkdir(parents=True)
            (real / "app/carrot.toml").touch()
            external = base / "external"
            external.mkdir()
            (external / "carrot.toml").touch()
            try:
                alias.symlink_to(real, target_is_directory=True)
                (real / "escape").symlink_to(external, target_is_directory=True)
            except (OSError, NotImplementedError) as err:
                self.skipTest(f"directory symlinks unsupported: {err}")
            graph = {"workspace_members": ["app"], "packages": [
                {"name": "app", "manifest_path": str(alias / "app/carrot.toml")}]}
            self.assertEqual(workspace_packages(graph, alias), [real / "app"])
            graph["packages"][0]["manifest_path"] = str(alias / "escape/carrot.toml")
            with self.assertRaisesRegex(ValueError, "invalid workspace manifest"):
                workspace_packages(graph, alias)

    def test_refuse_manifest_outside_root_or_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            outer = Path(tmp)
            root = outer / "workspace"
            root.mkdir()
            manifest = outer / "carrot.toml"
            manifest.touch()
            for path in (manifest, root / "missing/carrot.toml"):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    workspace_packages({"workspace_members": ["game"],
                                        "packages": [{"name": "game", "manifest_path": str(path)}]}, root)

    def test_ci_cache_pruning_is_opt_in_and_does_not_touch_other_data(self):
        from check import prune_ci_cache
        with tempfile.TemporaryDirectory() as tmp:
            runner = Path(tmp).resolve()
            home = runner / "sprout-carrot-home"
            generated = home / "cache/std/libraries"
            generated.mkdir(parents=True)
            data = home / "important"
            data.write_text("unchanged")
            archive = generated / "generated.a"
            archive.write_bytes(b"0" * (1024 * 1024 + 1))
            env = {"CARROT_HOME": str(home), "RUNNER_TEMP": str(runner),
                   "GITHUB_ACTIONS": "true"}
            prune_ci_cache(env)
            self.assertTrue(archive.is_file())
            with self.assertRaises(ValueError):
                prune_ci_cache({**env, "GITHUB_ACTIONS": "false",
                                "SPROUT_CI_CACHE_LIMIT_MIB": "1"})
            self.assertTrue(archive.is_file())
            prune_ci_cache({**env, "SPROUT_CI_CACHE_LIMIT_MIB": "1"})
            self.assertFalse(generated.exists())
            self.assertEqual(data.read_text(), "unchanged")
