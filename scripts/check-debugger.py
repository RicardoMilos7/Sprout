#!/usr/bin/env python3
"""Exercise the actual Studio debug client through carrot dap against its own child.

Use the repository-pinned Carrot compiler, LLVM toolchain and lldb-dap on PATH.
A denied attach is an explicit platform failure, never a successful smoke.
"""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol-only", action="store_true", help="use a scripted DAP peer; does not test native debugger execution")
    args=parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    env=os.environ.copy()
    if args.protocol_only:
        print("TEST MODE: actual carrot dap, scripted backend and values; NOT native LLDB.", flush=True)
        if os.name == "nt":
            raise SystemExit("The scripted peer is a POSIX executable; run the native mode on Windows.")
        env["CARROT_DAP_BACKEND"]=str(repo / "scripts/fixtures/debug_adapter.py")
    else:
        print("NATIVE MODE: actual carrot dap + platform debugger; native attach permission required.", flush=True)
    tool = os.environ.get("CARROT") or shutil.which("carrot")
    if not tool:
        raise SystemExit("Set CARROT to the pinned compiler or put carrot on PATH.")
    with tempfile.TemporaryDirectory(prefix="sprout-dap-") as work:
        root = Path(work)
        (root / "src").mkdir()
        (root / "carrot.toml").write_text('[package]\nname="sprout_debug_fixture"\nversion="0.1.0"\nedition="2027"\n', encoding="utf-8")
        source = """fn main() {
    let _ = io.stdin().read_line()
    let sap: i32 = 41
    let actual = sap + 1
    println("{}", actual)
}
"""
        (root / "src" / "main.ct").write_text(source, encoding="utf-8")
        exe = root / ("game.exe" if os.name == "nt" else "game")
        check = root / ("inspect.exe" if os.name == "nt" else "inspect")
        subprocess.run([tool, "build", str(root), "-g", "-o", str(exe)], check=True)
        subprocess.run([tool, "build", str(repo / "packages/editor_play"), "--example", "debug_inspection", "--locked", "-o", str(check)], check=True)
        subprocess.run([str(check), str(exe), str(root), "4"], check=True, timeout=30, env=env)


if __name__ == "__main__":
    main()
