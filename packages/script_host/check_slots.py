"""Run the shipped Seed Run library in fresh native processes using only a temporary profile."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runner", type=Path)
    p.add_argument("library", type=Path)
    args = p.parse_args()
    runner, library = args.runner.resolve(strict=True), args.library.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="sprout-player-saves-") as temp:
        root = Path(temp).resolve()
        env = dict(os.environ, HOME=str(root), XDG_DATA_HOME=str(root / "data"),
                   XDG_CONFIG_HOME=str(root / "config"), APPDATA=str(root / "roaming"),
                   LOCALAPPDATA=str(root / "local"))
        def run(action):
            return subprocess.run([runner, library, action], cwd=root, env=env,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, timeout=40)
        fresh = run("write")
        assert fresh.returncode == 0 and "saved: 1 seed, volume 31" in fresh.stdout, fresh.stdout
        progress, = root.rglob("progress-checkpoint.sprout.json")
        settings, = root.rglob("prefs-player.sprout.json")
        assert progress.parent != settings.parent, (progress, settings)
        old, prefs = progress.read_bytes(), settings.read_bytes()
        # A writer killed before publication can leave this independent sibling;
        # real readers must select the exact committed slot, not the newest file.
        progress.with_suffix(".orphan").write_bytes(old[:9])
        resumed = run("resume")
        assert resumed.returncode == 0 and "collected the second seed" in resumed.stdout, resumed.stdout
        assert progress.read_bytes() == old and settings.read_bytes() == prefs
        # A valid JSON document with one stale checksum is a failure, never an
        # empty save. Reading it cannot modify either file, even across a restart.
        corrupt = old.replace(b'"value":"1"', b'"value":"9"', 1)
        assert corrupt != old
        progress.write_bytes(corrupt)
        refused = run("resume")
        assert refused.returncode != 0 and "checksum" in refused.stdout, refused.stdout
        assert progress.read_bytes() == corrupt and settings.read_bytes() == prefs
        print(f"Seed Run: save/quit/resume + rejected corruption; {len(old)} B progress, {len(prefs)} B settings")


if __name__ == "__main__":
    main()
