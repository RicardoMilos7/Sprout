"""Every carrot.lock names what the manifests beside it depend on, also those of
packages outside the workspace, which a workspace check does not look at."""
import subprocess
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def stale(lock):
    """Local packages that a lock file is wrong about."""
    recorded = {p["name"]: set(p["dependencies"]) for p in tomllib.loads(lock.read_text("utf-8"))["package"]}
    wrong, seen, todo = [], set(), [lock.parent]
    while todo:
        folder = todo.pop().resolve()
        if folder in seen:
            continue
        seen.add(folder)
        manifest = tomllib.loads((folder / "carrot.toml").read_text("utf-8"))
        name = manifest.get("package", {}).get("name")
        paths = {n: d["path"] for n, d in manifest.get("dependencies", {}).items() if isinstance(d, dict) and "path" in d}
        todo += [folder / path for path in paths.values()]
        if name and folder != lock.parent.resolve() and not set(paths) <= recorded.get(name, set()):
            wrong.append(name)
        wrong += [n for n in paths if n not in recorded]
    return sorted(set(wrong))


class LockFiles(unittest.TestCase):
    def test_every_lock_file_is_current(self):
        names = subprocess.run(["git", "ls-files", "*carrot.lock"], cwd=ROOT, capture_output=True, text=True, check=True)
        locks = names.stdout.split()
        self.assertIn("spikes/save-web/carrot.lock", locks)
        for name in locks:
            with self.subTest(lock=name):
                self.assertEqual(stale(ROOT / name), [])


if __name__ == "__main__":
    unittest.main()
