"""Black-box version regression for the actual CLI, not a Hub or compiler mock."""
import json
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def run(argv, cwd, ok=True):
    done = subprocess.run(list(map(str, argv)), cwd=cwd, capture_output=True, timeout=120,
                          encoding="utf-8", errors="replace")
    if (done.returncode == 0) != ok:
        raise RuntimeError(f"{argv!r}: exit {done.returncode}\n{done.stdout[-500:]}\n{done.stderr[-1500:]}")
    return done.stdout


def check_selected_engine(sprout, parent):
    """The CLI executable and the SDK named by --engine need not be the same release."""
    sdk = parent / "different SDK"
    game = sdk / "packages/game"
    shutil.copytree(ROOT / "packages/game", game, ignore=shutil.ignore_patterns("target"))
    shutil.copyfile(ROOT / "LICENSE", sdk / "LICENSE")
    manifest = game / "carrot.toml"
    original = manifest.read_text(encoding="utf-8")
    changed, n = re.subn(r'^version\s*=\s*"[^"]+"', 'version = "9.7.3-test+other"',
                         original, count=1, flags=re.MULTILINE)
    assert n == 1, "the release fixture expects the tracked sprout_game manifest to own its version"
    manifest.write_text(changed, encoding="utf-8")
    for name, starter, options in (("chosen_mover", "mover", []), ("chosen_empty", "empty", ["--starter", "empty"])):
        cmd = [sprout, "game", "new", name, "--engine", sdk, *options, "--json"]
        assert json.loads(run(cmd, parent))["ready"]
        record = parent / name / "sprout.project.json"
        got = json.loads(record.read_text(encoding="utf-8"))
        assert (got["name"], got["version"], got["template"]) == (name, "9.7.3-test+other", starter), got
        record.write_text('{"futureTool":{"theme":1},"version":"8.0.0"}', encoding="utf-8")
        saved = record.read_bytes()
        run(cmd, parent, ok=False)
        assert record.read_bytes() == saved, "rerunning a scaffold replaced unknown project fields"
    manifest.write_text(changed.replace("9.7.3-test+other", "broken"), encoding="utf-8")
    run([sprout, "game", "new", "must_not_exist", "--engine", sdk, "--starter", "empty"], parent, ok=False)
    assert not (parent / "must_not_exist").exists(), "invalid engine must fail before creating any project files"
