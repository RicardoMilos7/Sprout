#!/usr/bin/env python3
"""Install the platform probe on an emulator or simulator, use it with real touches, and check
what is on the screen and what the app reported.

  drive.py android --apk FILE --device emulator-5554 --out DIR
  drive.py ios --app DIR --device UUID --out DIR

The checks need Pillow. A software GPU shows that the code works, not how fast a phone is, and
"played" means that the system's output took every sample, not that somebody heard it.
"""
import argparse
import io
from pathlib import Path
import re
import shutil
import subprocess
import time

HERE = Path(__file__).resolve().parent
APP = "org.sprout.spike"


def run(*argv, timeout=120, **options):
    return subprocess.run([str(a) for a in argv], check=True, timeout=timeout, **options)


def until(what, probe, seconds=60):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        found = probe()
        if found:
            return found
        time.sleep(0.3)
    raise SystemExit(f"Timed out waiting for {what}")


def kind_of(rgb):
    r, g, b = rgb[:3]
    if g > r + 60 and g > b + 25 and g > 130:
        return "green"
    if r > 200 and 80 < g < 180 and b < 130 and r > g + 60:
        return "orange"
    if max(r, g, b) < 60 and b > r:
        return "dark"
    return "other"


def look(png):
    """"green" or "orange" when that triangle, and nothing of the other colour, is on the dark scene."""
    from PIL import Image
    picture = Image.open(io.BytesIO(png)).convert("RGB")
    picture.thumbnail((240, 240), Image.Resampling.NEAREST)
    w, h = picture.size
    grid = [[kind_of(picture.getpixel((x, y))) for x in range(w)] for y in range(h)]
    count = {k: sum(row.count(k) for row in grid) for k in ("green", "orange", "dark", "other")}
    shown = [k for k in ("green", "orange") if count[k] > 0.1 * w * h]
    if len(shown) != 1 or count[({"green", "orange"} - set(shown)).pop()] > 8 or count["dark"] < 0.1 * w * h:
        return None
    # A triangle fills half of its own box; a cleared screen or a rectangle does not.
    at = [(x, y) for y, row in enumerate(grid) for x, k in enumerate(row) if k == shown[0]]
    xs, ys = [p[0] for p in at], [p[1] for p in at]
    box = (max(xs) - min(xs) + 1) * (max(ys) - min(ys) + 1)
    return shown[0] if 0.4 < len(at) / box < 0.6 else None


class Report:
    """The app's own lines so far."""

    def __init__(self, read):
        self.read, self.seen = read, 0

    def lines(self):
        found = self.read()
        bad = [line for line in found if line.startswith("FAIL") or re.search(r"status=-\d", line)]
        if bad:
            raise SystemExit("The probe reported a failure:\n" + "\n".join(bad))
        return found

    def expect(self, *patterns, seconds=60):
        """These lines come in this order after everything expected before."""
        def probe():
            lines, at, found = self.lines(), self.seen, []
            for pattern in patterns:
                while at < len(lines) and not re.fullmatch(pattern, lines[at]):
                    at += 1
                if at == len(lines):
                    return None
                found.append(lines[at])
                at += 1
            self.seen = at
            return found

        try:
            return until(" then ".join(patterns), probe, seconds)
        except SystemExit as gone:
            raise SystemExit(f"{gone}\nReported:\n" + "\n".join(self.read())) from None


OPEN = r"open (\d+)x(\d+) status=1"
CUE = r"cue played frames=960"
# One measured, non-silent clip per touch, not all([]) on missing output.
PEAK = r"cue peak (-?[0-9]+(?:[.][0-9]+)?) dB"


def require_ios_cue(records):
    seen = [re.fullmatch(PEAK, line) for line in records if line.startswith("cue peak")]
    if len(seen) != 1 or not seen[0] or not -40 < float(seen[0].group(1)) <= 0 or not any(re.fullmatch(CUE, l) for l in records):
        raise SystemExit("Touch did not finish one non-silent 960-frame cue")


def size(line):
    return tuple(map(int, re.fullmatch(OPEN, line).groups()))


def android(args):
    if not re.fullmatch(r"emulator-\d+", args.device):
        raise SystemExit("This rotates the device and clears its log: name an emulator")
    adb = lambda *a, timeout=60: run("adb", "-s", args.device, *a, timeout=timeout, stdout=subprocess.PIPE).stdout

    def read():
        text = adb("logcat", "-d", "-v", "raw", "-s", "SproutProbe:*").decode(errors="replace")
        (args.out / "android-report.log").write_text(text, encoding="utf-8")
        return [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("---------")]

    report = Report(read)
    start = lambda: adb("shell", "am", "start", "-W", "-n", f"{APP}/.Probe", timeout=180)

    def picture(name, colour, seconds=90):
        def probe():
            png = adb("exec-out", "screencap", "-p")
            (args.out / f"android-{name}.png").write_bytes(png)
            return look(png) == colour

        until(f"a {colour} triangle on screen ({name})", probe, seconds)

    def touch(name):
        w, h = map(int, re.findall(r"(\d+)x(\d+)", adb("shell", "wm", "size").decode())[-1])
        at = [str(w // 2), str(h // 2)]
        held = subprocess.Popen(["adb", "-s", args.device, "shell", "input", "swipe", *at, *at, "8000"])
        picture(f"{name}-touched", "orange", 8)
        held.wait(60)
        report.expect("touch down", "draw pressed=1 status=1", CUE, "touch up", "draw pressed=0 status=1")
        picture(f"{name}-released", "green", 20)

    adb("install", "-r", args.apk, timeout=300)
    adb("shell", "wm", "user-rotation", "lock", "0")
    adb("logcat", "-c")
    try:
        start()
        opened = report.expect(OPEN, "draw pressed=0 status=1", seconds=180)
        portrait = size(opened[0])
        assert portrait[0] < portrait[1], portrait
        picture("portrait", "green")
        touch("portrait")
        adb("shell", "wm", "user-rotation", "lock", "1")

        def turned():
            w, h = size(report.expect(OPEN)[0])
            return w > h

        until("a landscape surface", turned)
        picture("landscape", "green")
        adb("shell", "wm", "user-rotation", "lock", "0")
        until("a portrait surface", lambda: (lambda wh: wh[0] < wh[1])(size(report.expect(OPEN)[0])))
        adb("shell", "input", "keyevent", "KEYCODE_HOME")
        report.expect("paused, surface closed")
        start()
        report.expect(OPEN, "draw pressed=0 status=1")
        picture("resumed", "green")
        touch("resumed")
    finally:
        try:
            (args.out / "android-full.log").write_bytes(adb("logcat", "-d", "-t", "1500", timeout=20))
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as lost:
            print(f"The emulator kept no log: {lost}")
    print("PASS Android: triangle, touch, sound, rotation, background and return")


def ios(args):
    sim = ("xcrun", "simctl")
    run(*sim, "bootstatus", args.device, "-b", timeout=300)
    run(*sim, "install", args.device, args.app, timeout=300)
    touch = args.out / "touch"
    touch.mkdir(exist_ok=True)
    # The project looks for its sources beside itself.
    for name in ("project.yml", "ProbeTouch.swift"):
        shutil.copy(HERE / "ios/uitest" / name, touch)
    run("xcodegen", "generate", "--spec", touch / "project.yml", "--project", touch, timeout=120)
    build = ("xcodebuild", "-project", touch / "ProbeTouch.xcodeproj", "-scheme", "ProbeTouch",
             "-destination", f"id={args.device}", "-derivedDataPath", touch / "build")
    built = args.out / "ios-touch-build.log"
    with built.open("wb") as out:
        made = subprocess.run([str(a) for a in (*build, "build-for-testing")], timeout=900, stdout=out,
                              stderr=subprocess.STDOUT)
    if made.returncode:
        raise SystemExit("The touch test does not build:\n" + built.read_text(errors="replace")[-4000:])
    log = args.out / "ios-report.log"
    with log.open("wb") as out:
        app = subprocess.Popen([*sim, "launch", "--terminate-running-process", "--console-pty", args.device, APP],
                               stdout=out, stderr=subprocess.STDOUT)
    report = Report(lambda: [line.strip()[6:] for line in log.read_text(errors="replace").splitlines()
                             if line.strip().startswith("PROBE ")])
    try:
        opened = report.expect(OPEN, "draw pressed=0 status=1", seconds=180)
        portrait = size(opened[0])
        assert portrait[0] < portrait[1], portrait
        with (args.out / "ios-touch.log").open("wb") as out:
            hand = subprocess.Popen([str(a) for a in (*build, "test-without-building")],
                                    stdout=out, stderr=subprocess.STDOUT)
        # What the screen showed, without repeats, for as long as the test uses the app.
        story, shot = [], args.out / "ios-now.png"
        deadline = time.monotonic() + 600
        while hand.poll() is None:
            if time.monotonic() > deadline:
                hand.kill()
                raise SystemExit("The touch test did not end")
            run(*sim, "io", args.device, "screenshot", shot, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            png = shot.read_bytes()
            seen = look(png)
            if not story or story[-1] != seen:
                story.append(seen)
                (args.out / f"ios-{len(story):02}-{seen or 'other'}.png").write_bytes(png)
        if hand.returncode:
            raise SystemExit("The touch test failed:\n" + (args.out / "ios-touch.log").read_text(errors="replace")[-4000:])
        print("On screen:", story)
        used = ("touch down", "draw pressed=1 status=1", PEAK, CUE, "touch up", "draw pressed=0 status=1")
        require_ios_cue(report.expect(*used, seconds=5))
        w, h = size(report.expect(OPEN, seconds=5)[0])
        assert w > h, f"expected a landscape surface, got {w}x{h}"
        require_ios_cue(report.expect("surface closed", OPEN, "draw pressed=0 status=1", *used, seconds=5))
        order = iter(s for s in story if s)
        if not all(any(s == want for s in order) for want in ("green", "orange", "green", "orange", "green")):
            raise SystemExit(f"The triangle did not follow both touches on screen: {story}")
    finally:
        subprocess.run([*sim, "terminate", args.device, APP], timeout=60, check=False)
        app.kill()
    print("PASS iOS Simulator: triangle, touch, sound, rotation, background and return")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("system", choices=("android", "ios"))
    parser.add_argument("--apk", type=Path)
    parser.add_argument("--app", type=Path)
    parser.add_argument("--device", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out = args.out.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.system == "android":
        if not args.apk: parser.error("android needs --apk")
        android(args)
    else:
        if not args.app: parser.error("ios needs --app")
        ios(args)


if __name__ == "__main__":
    main()
