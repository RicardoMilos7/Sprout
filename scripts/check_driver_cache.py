#!/usr/bin/env python3
"""Verify authenticated Linux Vulkan pipeline-cache restart behavior.

Build packages/render3d --example driver_cache once. Pass the built executable;
each receipt is a fresh process. For a software-Vulkan rehearsal, select Mesa
llvmpipe with the normal VK_DRIVER_FILES/LD_LIBRARY_PATH settings. Disable
Mesa's independent shader disk cache to isolate Sprout's cache.
"""
import argparse
import os
from pathlib import Path
import re
import statistics
import subprocess
import tempfile


def validate(binary: Path, parent: Path, rounds: int) -> None:
    base_env = dict(os.environ, MESA_SHADER_CACHE_DISABLE="true")
    samples: dict[str, list[int]] = {k: [] for k in ("off", "cold", "warm")}
    digests: set[str] = set()

    def run(cache: Path, mode: str, private: bool = True) -> tuple[int, str]:
        cache.mkdir(exist_ok=True)
        env = dict(base_env, XDG_CACHE_HOME=str(cache),
                   XDG_CONFIG_HOME=str(cache / "config"),
                   SPROUT_PIPELINE_CACHE="0" if mode == "off" else "1")
        out = subprocess.check_output([binary], env=env, text=True, timeout=90)
        print(mode, out.strip(), flush=True)
        receipt = re.search(
            r"native_cache active=(true|false) private=(true|false) "
            r"imported=(true|false) fenced_us=(\d+) .*pixel_sha256=([a-f0-9]{64})", out)
        assert receipt, out
        active, saved, imported, elapsed, digest = receipt.groups()
        assert active == str(mode != "off").lower(), out
        assert saved == str(private and mode != "off").lower(), out
        assert imported == str(mode == "warm").lower(), out
        digests.add(digest)
        return int(elapsed), digest

    with tempfile.TemporaryDirectory(prefix="sprout-cache-", dir=parent) as work:
        base = Path(work)
        for i in range(rounds):
            pair = base / f"pair-{i}"
            # All cold lanes must precede their own warm lane. Alternate the
            # independent disabled lane before/after them to avoid order bias.
            order = ("off", "cold", "warm") if i % 2 == 0 else ("cold", "warm", "off")
            for mode in order:
                elapsed, _ = run(pair, mode)
                samples[mode].append(elapsed)
        private = base / "pair-0" / "org.sprout.engine.pipeline-cache"
        record = private / "forward-v1.cache"
        secret = base / "pair-0" / "config" / "org.sprout.engine.pipeline-key" / "key-v1"
        assert private.stat().st_mode & 0o777 == 0o700
        assert record.stat().st_mode & 0o077 == secret.stat().st_mode & 0o077 == 0
        assert secret.stat().st_size == 32
        assert 64 < record.stat().st_size <= 16 * 1024 * 1024 + 144

        # The provider must not see the doctored blob even when permissions and
        # the filename match. An isolated failed import still renders exactly.
        bad = bytearray(record.read_bytes())
        bad[43] ^= 1
        record.write_bytes(bad)
        run(base / "pair-0", "tampered")
        # A complete cache from another local secret still lacks provenance.
        other_record = base / "pair-1" / private.name / "forward-v1.cache"
        if rounds > 1:
            record.write_bytes(other_record.read_bytes())
            assert secret.read_bytes() != (base / "pair-1" / "config" / secret.parent.name / secret.name).read_bytes()
            run(base / "pair-0", "foreign-key")
        # A symlink instead of a final record is never followed. The cache may
        # replace the symlink atomically with a new authenticated export.
        other = base / "untouched"
        other.write_bytes(b"untouched")
        record.unlink()
        record.symlink_to(other)
        run(base / "pair-0", "symlink-record")
        assert other.read_bytes() == b"untouched"

        world = base / "world-write"
        world.mkdir()
        world.chmod(0o777)
        run(world, "unsafe-dir", private=False)
        assert not (world / private.name).exists()
        link = base / "link"
        link.symlink_to(base / "pair-0", target_is_directory=True)
        run(link, "unsafe-dir", private=False)

        assert len(digests) == 1, digests
        print("Fenced microseconds by mode:", samples)
        print("Medians:", {k: statistics.median(v) for k, v in samples.items()})
        print("All render pixels:", digests)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("binary", type=Path)
    p.add_argument("--rounds", type=int, default=5)
    p.add_argument("--work-dir", type=Path, default=Path("target"))
    args = p.parse_args()
    if args.rounds < 1:
        p.error("--rounds must be at least one")
    args.work_dir.mkdir(exist_ok=True, parents=True)
    validate(args.binary.resolve(), args.work_dir.resolve(), args.rounds)
