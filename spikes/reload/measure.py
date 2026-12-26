"""Observe the game host, not the compiler or Python harness. All units are KiB."""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from pathlib import Path


def usage(pid: int) -> dict[str, int]:
    if sys.platform.startswith("linux"):
        values = {}
        for line in Path(f"/proc/{pid}/smaps_rollup").read_text().splitlines():
            parts = line.split()
            if len(parts) == 3 and parts[2] == "kB":
                values[parts[0].removesuffix(":")] = int(parts[1])
        return {"rss_kib": values["Rss"],
                "private_kib": values["Private_Clean"] + values["Private_Dirty"]}
    if sys.platform == "darwin":
        # ps uses KiB on Darwin; ru_maxrss would report a high-water mark, not current RSS.
        return {"rss_kib": int(subprocess.check_output(
            ["/bin/ps", "-p", str(pid), "-o", "rss="], text=True, timeout=5).strip())}
    if sys.platform == "win32":
        from ctypes import wintypes
        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
                (k, ctypes.c_size_t) for k in ("peak_ws", "ws", "peak_paged", "paged",
                    "peak_nonpaged", "nonpaged", "pagefile", "peak_pagefile", "private")]
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        psapi.GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        process = kernel32.OpenProcess(0x0400 | 0x0010, False, pid)
        if not process:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            counters = Counters()
            counters.cb = ctypes.sizeof(counters)
            if not psapi.GetProcessMemoryInfo(process, ctypes.byref(counters), counters.cb):
                raise ctypes.WinError(ctypes.get_last_error())
            return {"rss_kib": counters.ws // 1024, "private_kib": counters.private // 1024}
        finally:
            kernel32.CloseHandle(process)
    raise RuntimeError(f"No host memory probe for {sys.platform}")


def assert_live_image(pid: int, staging: Path, expected: Path) -> bool:
    """Linux observes mappings; on Windows, unlink of every retired DLL is tested independently."""
    if not sys.platform.startswith("linux"):
        return False
    prefix = os.fspath(staging.resolve()) + os.sep
    paths = {parts[5] for line in Path(f"/proc/{pid}/maps").read_text().splitlines()
             if len(parts := line.split(maxsplit=5)) == 6 and parts[5].startswith(prefix)}
    if paths != {os.fspath(expected.resolve())}:
        raise AssertionError(f"unexpected mapped staged libraries: {sorted(paths)}; wanted {expected}")
    return True
