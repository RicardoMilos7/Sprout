"""Measure bounded Sprout file-source decoding, not device playback.

Build: carrot build packages/audio --example file_stream --release -j1 -o file-stream
Run:   python packages/audio/bench/check_file_stream.py ./file-stream
       optionally --tail to decode across the final source frame (long
       compressed seeks replay codec history and may take substantial CPU).
Every fixture is generated local 8 kHz mono silence, not a recording or song.
Linux wait4 reports peak child RSS in KiB; Windows reports the peak working set
of the child. Timings are observations, not a
real-time disk/device gap or hardware playback guarantee.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

CODECS = {
    "wav": "pcm_s16le",
    "flac": "flac",
    "mp3": "libmp3lame",
    "ogg": "libvorbis",
}


# A small native wait4 launcher avoids inheriting the Python parent's
# high-water RSS across fork/exec, which can hide small decoder variations.
LAUNCHER = r"""#define _GNU_SOURCE
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
int main(int argc, char **argv) {
    if (argc < 3) return 2;
    pid_t pid = fork();
    if (pid < 0) return 3;
    if (pid == 0) { execv(argv[1], argv + 1); _exit(127); }
    int status;
    struct rusage usage;
    if (wait4(pid, &status, 0, &usage) != pid) return 4;
    if (!WIFEXITED(status) || WEXITSTATUS(status)) return 5;
    printf("RSS_KIB %ld\n", usage.ru_maxrss);
    return 0;
}
"""


def peak_working_set(process):
    """The peak working set in KiB of a Windows child that has ended."""
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (name, ctypes.c_size_t)
            for name in ("peak", "now", "peak_paged", "paged", "peak_nonpaged", "nonpaged", "file", "peak_file")
        ]

    counters = Counters(cb=ctypes.sizeof(Counters))
    query = ctypes.windll.psapi.GetProcessMemoryInfo
    query.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    if not query(int(process._handle), ctypes.byref(counters), counters.cb):
        raise ctypes.WinError()
    return counters.peak // 1024


def run_sample(runner, executable, path, tail):
    arguments = [executable, path, *(["tail"] if tail else [])]
    if os.name == "nt":
        with subprocess.Popen(arguments, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) as child:
            printed = child.communicate()[0].strip()
            if child.returncode:
                raise RuntimeError(f"decoder failed with {child.returncode}: {printed}")
            return printed, peak_working_set(child)
    receipt = subprocess.check_output([runner, *arguments], stderr=subprocess.STDOUT, text=True).strip()
    match = re.search(r"^RSS_KIB (\d+)$", receipt, re.MULTILINE)
    if not match:
        raise RuntimeError(f"missing isolated-process RSS: {receipt}")
    prefix = receipt[:match.start()].strip()
    return prefix, int(match[1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--tail", action="store_true", help="seek to final source frame, then wrap")
    parser.add_argument("--format", action="append", choices=CODECS, help="default: all four")
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="sprout-stream-") as directory:
        root = Path(directory)
        source = root / "waitrss.c"
        runner = root / "waitrss"
        if os.name != "nt":
            source.write_text(LAUNCHER)
            subprocess.run(["cc", "-O2", source, "-o", runner], check=True)
        for seconds in (60, 3600):
            for extension in args.format or CODECS:
                path = root / f"{seconds}.{extension}"
                subprocess.run([
                    "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
                    "-f", "lavfi", "-i", "anullsrc=r=8000:cl=mono", "-t", str(seconds),
                    "-c:a", CODECS[extension], str(path),
                ], check=True)
                receipt, rss = run_sample(runner, binary, path, args.tail)
                fields = dict(re.findall(r"(\w+)=([^ ]+)", receipt))
                frames = int(fields["source_frames"])
                # As long as FFmpeg itself decodes it: some versions of it write an MP3
                # header that keeps a few hundred frames of the encoder at the end.
                decoded = subprocess.check_output(
                    ["ffmpeg", "-loglevel", "error", "-nostdin", "-i", str(path), "-f", "s16le", "-"])
                assert frames == len(decoded) // 2, (path, len(decoded) // 2, receipt)
                assert 0 <= frames - seconds * 8000 < 1152, (path, receipt)
                assert int(fields["output_frames"]) == 8192, receipt
                assert float(fields["sum"]) == 0.0, receipt
                expected = ((frames - 1) * 48000 if args.tail else 0) + 8192 * 8000
                assert int(fields["phase"]) == expected % (frames * 48000), receipt
                print(f"{extension} {seconds}s file={path.stat().st_size} RSS={rss} KiB {receipt}", flush=True)
                path.unlink()


if __name__ == "__main__":
    main()
