"""Run a real control and one isolated HDR format substitution; never edit the pinned package."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parent
cli = os.environ.get("CARROT", "carrot")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--expect-supported", action="store_true", help="require the HDR native GPU result on a newer pin")
opt = parser.parse_args()
subprocess.run([cli, "run", str(root), "--locked", "-j1"], check=True)
with tempfile.TemporaryDirectory(prefix="sprout-hdr-") as tmp:
    app = Path(tmp)
    for name in ("carrot.toml", "carrot.lock"):
        shutil.copyfile(root / name, app / name)
    (app / "src").mkdir()
    text = (root / "src/main.ct").read_text()
    pin = "TextureFormat.Rgba8Unorm // CANDIDATE_FORMAT"
    assert text.count(pin) == 1, "control source format marker changed"
    (app / "src/main.ct").write_text(text.replace(pin, "TextureFormat.Rgba16Float // CANDIDATE_FORMAT"))
    argv = [cli, "run" if opt.expect_supported else "check", str(app), "--locked", "-j1"]
    proc = subprocess.run(argv, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    print(proc.stdout, end="")
    if opt.expect_supported:
        if proc.returncode:
            raise SystemExit(proc.returncode)
    else:
        if proc.returncode == 0:
            raise SystemExit("float format now type-checks: rerun with --expect-supported to verify real rendering")
        if "Rgba16Float" not in proc.stdout or "E0002" not in proc.stdout:
            raise SystemExit("unexpected failure; this did not reproduce the missing texture format")
