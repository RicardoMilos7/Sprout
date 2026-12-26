#!/usr/bin/env python3
"""Compile negative API consumers with the actual pinned toolchain; never run them."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
HEADER = """use sprout_ecs.{World, WriteRead}
struct Pos { x: i32 }
struct Vel { x: i32 }
"""
CASES = {
    "cannot_write_read": ("""fn bad(p:&mut Pos, v:&mut Vel) {v.x+=p.x}
fn main(){let _=WriteRead<Pos,Vel>.bind(bad)}
""", {"E0141"}),
    "cannot_edit_world_from_query": ("""fn main(){
 let mut w=World.new(5,2).unwrap()
 let _=w.each_write_read<Pos,Vel,_>(|_:&mut Pos,_:&Vel|{
     let _=w.register<i32>(sprout_ecs.StorageKind.Dense)
 })
}
""", {"E0110"}),
}

def main():
    compiler = os.environ.get("CARROT_BIN", "carrot")
    with tempfile.TemporaryDirectory(prefix="sprout-ecs-diag-") as tmp:
        for name, (body, codes) in CASES.items():
            project = Path(tmp, name)
            (project / "src").mkdir(parents=True)
            (project / "carrot.toml").write_text(
                '[package]\nname = "rejected"\nversion = "0.1.0"\nedition = "2027"\n'
                '[dependencies]\nsprout_ecs = { path = ' + json.dumps(str(ROOT)) + ' }\n'
            )
            (project / "src/main.ct").write_text(HEADER + body)
            run = subprocess.run([compiler, "check", str(project), "--color", "never"], text=True,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if run.returncode == 0 or not any("[" + c + "]" in run.stdout for c in codes):
                raise SystemExit(f"{name}: expected rejection {codes}, got {run.returncode}\n{run.stdout}")
            print(f"{name}: " + ", ".join(sorted(c for c in codes if "["+c+"]" in run.stdout)))
if __name__ == "__main__":
    main()
