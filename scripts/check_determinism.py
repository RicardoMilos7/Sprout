"""Execute the 100,000-tick simulation and compare native platform receipts.

Use the pinned compiler, build the public example, then execute the emitted
binary in a clean directory. A missing, truncated, duplicated or changed
result is a failure, not a skipped platform.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import tempfile

from toolchain import PIN, ROOT, compiler
from determinism_oracle import digest as oracle_digest

SCHEMA = 1
TICKS = 100_000
U64_MAX = (1 << 64) - 1
PLATFORMS = {
    ("Linux", "x86_64"): "linux-x64",
    ("Linux", "aarch64"): "linux-arm64",
    ("Windows", "amd64"): "windows-x64",
    ("Darwin", "arm64"): "macos-arm64",
}
MACHINES = tuple(sorted(PLATFORMS.values()))
EXAMPLE = "deterministic_ticks"
GOLDEN = ROOT / "packages/game/examples/deterministic_ticks.digest"
INPUTS = ("packages/game", "packages/core", "packages/ecs", "packages/jobs",
          "packages/math", "packages/level2d", "carrot.toml", "carrot.lock",
          "toolchain/carrot.json")
LINE = re.compile(r"sprout-determinism-v1 ticks=100000 hash=(0|[1-9][0-9]{0,19})")


def uint64(value):
    """Reject bools, negative values and overflow even in downloaded receipts."""
    if type(value) is not int or not 0 <= value <= U64_MAX:
        raise ValueError(f"invalid u64 hash: {value!r}")
    return value


def parse_output(output):
    match = LINE.fullmatch(output.rstrip("\r\n"))
    if not match:
        raise ValueError(f"invalid deterministic example output: {output[:200]!r}")
    # Exactly one portable LF or CRLF-terminated result (or a final bare line).
    if output not in (match[0], match[0] + "\n", match[0] + "\r\n"):
        raise ValueError("deterministic example emitted extra lines")
    return uint64(int(match[1]))


def expected_hash(path=GOLDEN):
    value = path.read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"0|[1-9][0-9]{0,19}", value):
        raise ValueError("invalid checked-in golden digest")
    return uint64(int(value))


def local_platform():
    key = (platform.system(), platform.machine().lower())
    if key not in PLATFORMS:
        raise ValueError(f"unrecognised native target: {key}")
    return PLATFORMS[key]


def validate(receipt, machine, golden, revision):
    if not isinstance(receipt, dict) or set(receipt) != {
        "schema", "ticks", "platform", "hash", "carrot", "sprout"
    }:
        raise ValueError("invalid deterministic receipt fields")
    if type(receipt["schema"]) is not int or receipt["schema"] != SCHEMA:
        raise ValueError("different receipt schema")
    if type(receipt["ticks"]) is not int or receipt["ticks"] != TICKS:
        raise ValueError("wrong number of ticks")
    if receipt["platform"] != machine or receipt["carrot"] != PIN["commit"]:
        raise ValueError("receipt is from another platform or compiler")
    if not re.fullmatch(r"[a-f0-9]{40}", revision) or receipt["sprout"] != revision:
        raise ValueError("receipt is from another Sprout commit")
    if uint64(receipt["hash"]) != golden:
        raise ValueError(f"{machine} diverged: {receipt['hash']} != expected {golden}")


def compare(root, golden, revision):
    paths = sorted(root.rglob("*.json"))
    found = set()
    for path in paths:
        machine = path.stem
        if machine not in MACHINES or machine in found:
            raise ValueError(f"unexpected or duplicate receipt: {path.name}")
        validate(json.loads(path.read_text(encoding="utf-8")), machine, golden, revision)
        found.add(machine)
    if found != set(MACHINES):
        raise ValueError(f"missing native receipts: {sorted(set(MACHINES) - found)}")
    return len(found)


def git_revision():
    return subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()


def require_clean_inputs():
    dirty = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=normal", "--", *INPUTS],
        cwd=ROOT, text=True,
    )
    if dirty:
        raise ValueError("commit deterministic workload sources locally before recording a receipt")


def measure(exe, machine, golden, revision):
    require_clean_inputs()
    if local_platform() != machine:
        raise ValueError(f"runner is {local_platform()}, not {machine}")
    env = dict(os.environ, CARROT_NO_VERDICT_CACHE="1", CARROT_JOBS="1")
    with tempfile.TemporaryDirectory(prefix="sprout-determinism-") as work:
        binary = Path(work) / ("ticks.exe" if os.name == "nt" else "ticks")
        subprocess.run(
            [exe, "build", "packages/game", "--example", EXAMPLE,
             "--release", "--locked", "-j1", "-o", str(binary)],
            cwd=ROOT, env=env, check=True, timeout=1800,
        )
        output = subprocess.check_output([str(binary)], cwd=work, text=True, timeout=300)
    receipt = {"schema": SCHEMA, "ticks": TICKS, "platform": machine,
               "hash": parse_output(output), "carrot": PIN["commit"], "sprout": revision}
    validate(receipt, machine, golden, revision)
    require_clean_inputs()
    if git_revision() != revision:
        raise ValueError("Sprout source revision changed during execution")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler")
    parser.add_argument("--platform", choices=MACHINES)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--out", type=Path, help="execute a native binary and save receipt")
    modes.add_argument("--compare", type=Path, help="require every native matrix receipt")
    args = parser.parse_args()
    golden, revision = expected_hash(), git_revision()
    oracle = oracle_digest()
    if oracle != golden:
        raise ValueError(f"checked-in golden digest disagrees with independent integer oracle: {golden} != {oracle}")
    if args.compare:
        count = compare(args.compare, golden, revision)
        print(f"{count} native platforms agree on all {TICKS} ticks: {golden}")
        return
    exe, identity = compiler(args.compiler)
    print(identity, flush=True)
    receipt = measure(exe, args.platform or local_platform(), golden, revision)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(receipt, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{receipt['platform']}: {TICKS} ticks, hash {receipt['hash']}")


if __name__ == "__main__":
    main()
