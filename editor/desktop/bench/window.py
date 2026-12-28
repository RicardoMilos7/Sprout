#!/usr/bin/env python3
"""Open a real Studio window on Windows and measure what the offscreen profile cannot: how long a
cold process takes to show its workspace, and what it uses while nobody touches it.

  window.py --studio FILE [--project DIR] [--repeat 5] [--idle 10]

It works on a copy of the project, with settings of its own. Files that the system has read before
stay in its cache, so the first start after a reboot is slower. Do not cover the window meanwhile.
"""
import argparse
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from profile import ROOT, process_counters

user32 = ctypes.WinDLL("user32", use_last_error=True) if os.name == "nt" else None
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True) if os.name == "nt" else None


def declare():
    for name in ("GetDC", "CreateCompatibleDC", "CreateCompatibleBitmap", "SelectObject"):
        getattr(user32 if name == "GetDC" else gdi32, name).restype = wintypes.HANDLE
    user32.GetDC.argtypes = [wintypes.HWND]
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
    gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HANDLE]
    gdi32.GetPixel.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
    gdi32.DeleteDC.argtypes = [wintypes.HDC]
    gdi32.DeleteObject.argtypes = [wintypes.HANDLE]


def window_of(pid):
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def look(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(wintypes.HWND(hwnd)):
            found.append(hwnd)
        return True

    user32.EnumWindows(look, 0)
    return found[0] if found else None


def colours(hwnd):
    """How many colours a grid over the window has; a window that is not drawn yet has one or two."""
    box = wintypes.RECT()
    user32.GetClientRect(wintypes.HWND(hwnd), ctypes.byref(box))
    screen = user32.GetDC(None)
    memory = gdi32.CreateCompatibleDC(screen)
    picture = gdi32.CreateCompatibleBitmap(screen, max(1, box.right), max(1, box.bottom))
    before = gdi32.SelectObject(memory, picture)
    try:
        user32.PrintWindow(hwnd, memory, 3)
        return len({gdi32.GetPixel(memory, x, y) for x in range(4, box.right, 23) for y in range(4, box.bottom, 11)})
    finally:
        gdi32.SelectObject(memory, before)
        gdi32.DeleteObject(picture)
        gdi32.DeleteDC(memory)
        user32.ReleaseDC(None, screen)


def cycles(pid):
    """Processor cycles of the process. Its times count clock ticks and miss work that ends between two."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    process, used = kernel32.OpenProcess(0x1000, False, pid), ctypes.c_uint64()
    try:
        if not kernel32.QueryProcessCycleTime(wintypes.HANDLE(process), ctypes.byref(used)):
            raise ctypes.WinError(ctypes.get_last_error())
        return used.value
    finally:
        kernel32.CloseHandle(wintypes.HANDLE(process))


def last_input():
    """When a key, button or pointer of the computer was last used."""
    class Info(ctypes.Structure):
        _fields_ = [("size", wintypes.UINT), ("time", wintypes.DWORD)]
    info = Info(ctypes.sizeof(Info), 0)
    user32.GetLastInputInfo(ctypes.byref(info))
    return info.time


def cycle_rate():
    """Cycles a second of a core that is busy all the time."""
    before, at = cycles(os.getpid()), time.perf_counter()
    while time.perf_counter() - at < 0.5:
        pass
    return (cycles(os.getpid()) - before) / (time.perf_counter() - at)


def once(studio, project, idle, settle):
    with tempfile.TemporaryDirectory(prefix="sprout-window-", ignore_cleanup_errors=True) as tmp:
        copy = Path(tmp) / "project"
        shutil.copytree(project, copy, ignore=shutil.ignore_patterns("target", ".sprout"))
        env = dict(os.environ, APPDATA=str(Path(tmp) / "roaming"), LOCALAPPDATA=str(Path(tmp) / "local"))
        started = time.perf_counter()
        app = subprocess.Popen([str(studio), "--project", str(copy)], env=env, cwd=tmp,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            hwnd = shown = None
            while shown is None:
                if app.poll() is not None or time.perf_counter() - started > 60:
                    raise SystemExit("Studio ended or showed nothing in a minute")
                hwnd = hwnd or window_of(app.pid)
                if hwnd and colours(hwnd) > 30:
                    shown = time.perf_counter() - started
                time.sleep(0.01)
            result = {"workspace_shown_s": round(shown, 3)}
            if idle:
                time.sleep(settle)
                rate, rest, other = cycle_rate(), [], []
                end = time.perf_counter() + 4 * idle
                while len(rest) < idle and time.perf_counter() < end:
                    hand, before, at = last_input(), cycles(app.pid), time.perf_counter()
                    time.sleep(1)
                    used = 100 * (cycles(app.pid) - before) / rate / (time.perf_counter() - at)
                    # A pointer that moves over Studio is work, not rest.
                    (rest if last_input() == hand else other).append(used)
                if len(rest) < idle:
                    raise SystemExit("The computer was in use: too few seconds without input")
                result |= {"idle_seconds": len(rest), "seconds_with_input_left_out": len(other),
                           "idle_percent_of_one_core": round(sum(rest) / len(rest), 3),
                           "worst_second": round(max(rest), 3),
                           "resident_mib": process_counters(app.pid)["resident_bytes"] // 2**20}
            user32.PostMessageW(hwnd, 0x0010, 0, 0)
            app.wait(15)
            return result
        finally:
            if app.poll() is None:
                app.kill()
                app.wait(10)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--studio", type=Path, required=True, help="a release build")
    parser.add_argument("--project", type=Path, default=ROOT / "editor/demo")
    parser.add_argument("--repeat", type=int, default=5)
    parser.add_argument("--idle", type=int, default=15, help="seconds without input to watch the last window at rest")
    args = parser.parse_args()
    if os.name != "nt":
        raise SystemExit("This opens and watches a window of Windows")
    declare()
    for i in range(args.repeat):
        last = i + 1 == args.repeat
        print(json.dumps(once(args.studio.resolve(), args.project.resolve(), args.idle if last else 0, 5)), flush=True)


if __name__ == "__main__":
    sys.exit(main())
