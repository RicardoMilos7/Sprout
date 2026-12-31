"""Build and run an exact dynamic game-library audio cursor round trip.

No game asset/device is needed; receipt ownership/format/ABI is exercised with
a generated fixture and a real host, guest, disk writer and library loader.
All save folders and shared-library output belong to a disposable directory.
"""
from pathlib import Path
import argparse
import os
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
EXT = { "win32": ".dll", "darwin": ".dylib" }.get(sys.platform, ".so")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--carrot", default=os.environ.get("CARROT_BIN", "carrot"))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="sprout-dynamic-audio-") as work:
        work = Path(work)
        def package(name, source, dependencies=""):
            folder = work / name
            (folder / "src").mkdir(parents=True)
            (folder / "carrot.toml").write_text(
                f'[package]\nname="{name}"\nversion="0.1.0"\nedition="2027"\nlicense="MIT"\n'
                f'[lib]\nkind="shared"\n{dependencies}', encoding="utf-8"
            )
            (folder / "src/lib.ct").write_text(source, encoding="utf-8")
            return folder

        guest = package("audio_cursor_guest", (ROOT / "scripts/fixtures/audio_campaign_guest.ct").read_text(),
                        f'[dependencies]\nsprout_game={{path="{(ROOT / "packages/game").as_posix()}"}}\n')
        abi = (ROOT / "packages/game/src/guest.ct").read_text().split("const STAGE_ABI: u32 = ")[1].splitlines()[0]
        old = package("old_audio_guest", f"c fn sprout_stage_abi(): u32 {{ {int(abi) - 1} }}\n")
        host, new, previous = work / "host.exe", work / ("guest" + EXT), work / ("old" + EXT)
        for target, output, extra in [(guest, new, []), (old, previous, []),
                                      (ROOT / "packages/script_host", host, ["--example", "audio_campaign"])]:
            subprocess.run([args.carrot, "build", str(target), *extra, "--offline",
                            "--release", "-j1", "-o", str(output)], cwd=ROOT, check=True, timeout=600)
        subprocess.run([str(host), str(new), str(previous)], cwd=work, check=True, timeout=30)


if __name__ == "__main__":
    main()
