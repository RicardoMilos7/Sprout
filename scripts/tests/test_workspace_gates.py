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
            self.assertEqual(workspace_packages(graph, root), [root / "a", root / "b"])
            for bad_members in ([], ["a", "a"], ["missing"]):
                with self.subTest(bad_members=bad_members), self.assertRaises(ValueError):
                    workspace_packages({**graph, "workspace_members": bad_members}, root)
            with self.assertRaises(ValueError):
                workspace_packages({**graph, "packages": packages + [packages[0]]}, root)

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
