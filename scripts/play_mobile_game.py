#!/usr/bin/env python3
"""Install a game that `sprout export` made on an emulator or simulator, play it with touches,
turn the screen, leave and return, start it again, and judge the pictures of the screen.

  play_mobile_game.py android --game pong --package pong.apk --device emulator-5554 --out DIR
  play_mobile_game.py ios --game pong --package pong-sim.zip --device UUID --out DIR

It needs Pillow, and for iOS XcodeGen. The package stays unsigned: a copy gets a throwaway
signature, because neither system starts an app without one. This shows that the exported game
runs, not that a phone runs it, and not how fast.
"""
import argparse
from dataclasses import dataclass
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "scripts/fixtures/mobile_play"
STEPS = ("start", "held", "landscape", "portrait", "home", "resumed", "relaunched")


def near(rgb, want, limit=36):
    return all(abs(a - b) <= limit for a, b in zip(rgb, want))


def runs(flags):
    """The stretches of true values, as (first, past the last)."""
    out, start = [], None
    for i, flag in enumerate([*flags, False]):
        if flag and start is None:
            start = i
        elif not flag and start is not None:
            out.append((start, i))
            start = None
    return out


class Mask:
    """The pixels of one colour."""

    def __init__(self, picture, colour):
        from PIL import Image, ImageChops
        channels = [band.point([255 if abs(v - want) <= 36 else 0 for v in range(256)])
                    for band, want in zip(picture.split(), colour)]
        both = ImageChops.multiply(ImageChops.multiply(channels[0], channels[1]), channels[2])
        self.image = both
        self.columns = [v > 0 for v in both.resize((both.width, 1), Image.Resampling.BOX).convert("L").tobytes()]

    def blobs(self):
        """(left, top, right, bottom) of what is apart from the rest, column by column and then row by row."""
        found = []
        for left, right in runs(any(self.image.crop((x, 0, x + 1, self.image.height)).tobytes())
                                for x in range(self.image.width)):
            part = self.image.crop((left, 0, right, self.image.height))
            for top, bottom in runs(any(part.crop((0, y, part.width, y + 1)).tobytes()) for y in range(part.height)):
                box = part.crop((0, top, part.width, bottom)).getbbox()
                found.append((left + box[0], top + box[1], left + box[2], top + box[3]))
        return found


@dataclass
class Seen:
    """Where the game's picture is on the screen, and its state in the game's own pixels."""
    left: float
    top: float
    scale: float
    screen: tuple
    state: dict

    def at(self, x, y):
        return (self.left + x * self.scale) / self.screen[0], (self.top + y * self.scale) / self.screen[1]


class Pong:
    size = (320, 180)
    app = "org.sprout.pong"
    # Use the interior of both touch zones, far from the OS back-swipe edge.
    # A 100 ms hold can end without a single frame on the hosted emulator.
    # Both gestures get enough time to overlap a displayed frame.
    holds = ((40, 30, 0.65), (280, 150, 0.55))

    @staticmethod
    def look(picture):
        # Two bars, 4 wide and 34 high, 292 apart. The marks of the score are 3 by 9.
        mint = Mask(picture, (145, 222, 169)).blobs()
        bars = [b for b in mint
                if b[2] - b[0] >= 4 and 6.5 < (b[3] - b[1]) / (b[2] - b[0]) < 10.5]
        if len(bars) != 2:
            return None
        (a, b), scale = bars, (bars[1][0] - bars[0][0]) / 292
        if any(abs((x[3] - x[1]) / scale - 34) > 2 for x in bars):
            return None
        # The game draws the dashes of the net in the middle, from y = 2, every 10. The edges of
        # the clock at the top of the screen can have their colour.
        net = [m for m in Mask(picture, (84, 104, 100)).blobs() if abs((m[0] + m[2] - a[0] - b[2]) / 2) < 3 * scale]
        if not net:
            return None
        top = min(m[1] for m in net) - 2 * scale
        cream = Mask(picture, (255, 230, 167)).blobs()
        ball = [m for m in cream if 0.6 < (m[2] - m[0]) / max(1, m[3] - m[1]) < 1.6]
        left = a[0] - 12 * scale

        def tallies(colour, first, step):
            def matches(i, y):
                x, y = round(left + (first + step * i + 1) * scale), round(top + y * scale)
                return (0 <= x < picture.width and 0 <= y < picture.height
                        and near(picture.getpixel((x, y)), colour))

            # The right tallies share the ball's colour. Sample their known
            # tall geometry, rather than merging their columns with the ball.
            return sum(all(matches(i, y) for y in (7, 10, 14)) for i in range(7))

        return Seen(left, top, scale, picture.size, {
            "left": ((a[1] + a[3]) / 2 - top) / scale, "right": ((b[1] + b[3]) / 2 - top) / scale,
            "ball": tuple(round((v - o) / scale) for v, o in zip(ball[0][:2], (left, top))) if ball else None,
            "score": (tallies((145, 222, 169), 141, -5), tallies((255, 230, 167), 177, 5))})

    @staticmethod
    def judge(seen):
        start, held = seen["start"].state, seen["held"].state
        assert max(start["score"]) < 7, f"play started in a finished match: {start['score']}"
        assert abs(start["left"] - 90) < 3 and abs(start["right"] - 90) < 3, f"the paddles do not start in the middle: {start}"
        assert held["left"] < start["left"] - 8, f"the left finger did not move its paddle up: {held}"
        assert held["right"] > start["right"] + 8, f"the right finger did not move its paddle down: {held}"
        assert len({s.state["ball"] for s in seen.values() if s.state["ball"] is not None}) > 1, "the ball stands still"
        return ("left", "right")


class PeaSteps:
    size = (384, 224)
    app = "org.sprout.peasteps"
    # The middle third goes right. The first gap comes after about 45 pixels.
    holds = ((192, 208, 0.35),)

    @staticmethod
    def look(picture):
        # The signs on the three buttons are the lowest green things: 56 to 325 across, 201 to 216 down.
        green = Mask(picture, (133, 201, 129)).blobs()
        if not green:
            return None
        last = max(green, key=lambda b: b[3])
        signs = [b for b in green if b[3] > last[1]]
        scale = (max(b[2] for b in signs) - min(b[0] for b in signs)) / 269
        if len(signs) < 2 or not scale or abs((last[3] - last[1]) / scale - 15) > 1.5:
            return None
        left, top = min(b[0] for b in signs) - 56 * scale, last[1] - 201 * scale
        # 12 by 14 or so; the largest thing of this colour.
        hero = max(Mask(picture, (239, 183, 149)).blobs(), key=lambda b: (b[2] - b[0]) * (b[3] - b[1]), default=None)
        if hero is None:
            return None
        return Seen(left, top, scale, picture.size, {
            "x": ((hero[0] + hero[2]) / 2 - left) / scale, "y": ((hero[1] + hero[3]) / 2 - top) / scale})

    @staticmethod
    def judge(seen):
        start, held = seen["start"].state, seen["held"].state
        assert held["x"] > start["x"] + 8, f"the finger did not move the player to the right: {start}, then {held}"
        assert abs(held["y"] - start["y"]) < 3, f"the player does not stand on the ground: {start}, then {held}"
        return ("x", "y")


GAMES = {"pong": Pong, "platformer": PeaSteps}


def looks(game, png):
    """The game on this picture of the screen, which a simulator may give lying on either side."""
    from PIL import Image
    picture = Image.open(io.BytesIO(png)).convert("RGB")
    upright = game.look(picture)
    if upright:
        return [upright]
    return [seen for turn in (90, 270) if (seen := game.look(picture.rotate(turn, expand=True)))]


def look(game, png):
    return next(iter(looks(game, png)), None)


def judge(game, pictures):
    """Every step of STEPS from its picture. Fails with the first thing that is wrong."""
    seen = {name: look(game, png) for name, png in pictures.items()}
    # Two ways up can both look like the game. The one that kept its state is right, if there is one.
    if seen["held"] and seen["landscape"]:
        held = seen["held"].state
        seen["landscape"] = min(looks(game, pictures["landscape"]), key=lambda s: sum(
            abs(v - held[k]) for k, v in s.state.items() if isinstance(v, float)))
    assert seen.pop("home") is None, "the game is still on the screen after going home"
    for name, s in seen.items():
        assert s, f"the game is not on the screen: {name}"
        w, h = game.size
        room = (s.left, s.top, s.screen[0] - s.left - w * s.scale, s.screen[1] - s.top - h * s.scale)
        assert min(room) > -2, f"the game does not fit on the screen: {name}, {room}"
        print(f"{name:<11}{s.screen[0]}x{s.screen[1]}, {s.scale:.2f} times, margins "
              f"{', '.join(f'{v:.0f}' for v in room)}: "
              + ", ".join(f"{k} {v:.0f}" if isinstance(v, float) else f"{k} {v}" for k, v in s.state.items()))
    kept = game.judge(seen)
    assert seen["landscape"].screen[0] > seen["landscape"].screen[1], "the screen did not turn"
    assert seen["landscape"].scale > 1.2 * seen["portrait"].scale, "the picture did not grow in landscape"
    for name in ("landscape", "portrait", "resumed"):
        for key in kept:
            before, now = seen["held"].state[key], seen[name].state[key]
            assert abs(before - now) < 3, f"{key} was {before:.1f} and is {now:.1f}: {name}"
    for key in kept:
        fresh, now = seen["start"].state[key], seen["relaunched"].state[key]
        assert abs(fresh - now) < 3, f"{key} starts at {fresh:.1f}, but at {now:.1f} after a new start"


def run(*argv, timeout=120, **options):
    return subprocess.run([str(a) for a in argv], check=True, timeout=timeout, **options)


def android(args, game):
    if not re.fullmatch(r"emulator-\d+", args.device):
        raise SystemExit("This turns the device: name an emulator")
    adb = lambda *a, timeout=60: run("adb", "-s", args.device, *a, timeout=timeout, stdout=subprocess.PIPE).stdout
    tools = Path(os.environ.get("ANDROID_SDK_ROOT") or os.environ["ANDROID_HOME"]) / "build-tools/35.0.0"
    pictures = {}

    def picture(name, right=lambda s: s is not None, seconds=60):
        """Wait for what should come; `judge` says what is wrong if it does not."""
        end = time.monotonic() + seconds
        while True:
            pictures[name] = adb("exec-out", "screencap", "-p")
            (args.out / f"{name}.png").write_bytes(pictures[name])
            seen = look(game, pictures[name])
            if right(seen) or time.monotonic() > end:
                return seen
            time.sleep(0.5)

    with tempfile.TemporaryDirectory(prefix="sprout-play-") as work:
        key, signed = Path(work) / "throwaway.p12", Path(work) / "signed.apk"
        run("keytool", "-genkeypair", "-noprompt", "-storetype", "PKCS12", "-keystore", key, "-keyalg", "RSA",
            "-keysize", "2048", "-alias", "debug", "-dname", "CN=Sprout emulator check only",
            "-storepass", "android", "-keypass", "android", "-validity", "7", stdout=subprocess.DEVNULL)
        run(tools / "apksigner", "sign", "--ks", key, "--ks-pass", "pass:android", "--out", signed, args.package)
        adb("install", "-r", signed, timeout=300)
    start = lambda: adb("shell", "am", "start", "-W", "-n", f"{game.app}/org.sprout.engine.GameScreen", timeout=180)
    adb("shell", "wm", "user-rotation", "lock", "0")
    adb("logcat", "-c")
    try:
        # A previous rehearsal may still have the game open, including a
        # completed match whose paddles no longer respond.
        adb("shell", "am", "force-stop", game.app)
        start()
        seen = picture("start", seconds=180)
        assert seen, "the game did not appear"
        w, h = seen.screen
        gestures = []
        for x, y, seconds in game.holds:
            u, v = seen.at(x, y)
            at = [str(round(u * w)), str(round(v * h))]
            gestures.append(" ".join(["input", "touchscreen", "swipe", *at, *at, str(round(seconds * 1000))]))
        # Send only the calculated integer coordinates, in one command to the
        # emulator. Don't add a host adb round trip between gestures.
        adb("shell", " && ".join(gestures))
        time.sleep(0.25)
        picture("held")
        adb("shell", "wm", "user-rotation", "lock", "1")
        time.sleep(2)
        picture("landscape", lambda s: s and s.screen[0] > s.screen[1])
        adb("shell", "wm", "user-rotation", "lock", "0")
        time.sleep(2)
        picture("portrait", lambda s: s and s.screen[0] < s.screen[1])
        adb("shell", "input", "keyevent", "KEYCODE_HOME")
        picture("home", lambda s: s is None)
        time.sleep(3)
        start()
        picture("resumed")
        adb("shell", "am", "force-stop", game.app)
        picture("stopped", lambda s: s is None)
        pictures.pop("stopped")
        start()
        picture("relaunched")
    finally:
        try:
            (args.out / "device.log").write_bytes(adb("logcat", "-d", "-t", "1500", timeout=20))
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as lost:
            print(f"The emulator kept no log: {lost}")
    return pictures


def ios(args, game):
    sim = ("xcrun", "simctl")
    run(*sim, "bootstatus", args.device, "-b", timeout=300)
    with tempfile.TemporaryDirectory(prefix="sprout-play-") as work:
        work = Path(work)
        with zipfile.ZipFile(args.package) as z:
            z.extractall(work)
        app = work / "SproutGame.app"
        # `extractall` leaves out who may run a file.
        (app / "SproutGame").chmod(0o755)
        run("codesign", "--force", "--sign", "-", app)
        run(*sim, "install", args.device, app, timeout=300)
        for file in FIXTURES.iterdir():
            shutil.copy(file, work)
        run("xcodegen", "generate", "--spec", work / "project.yml", "--project", work, timeout=120)
        build = ("xcodebuild", "-project", work / "PlayGame.xcodeproj", "-scheme", "PlayGame",
                 "-destination", f"id={args.device}", "-derivedDataPath", work / "build",
                 "-parallel-testing-enabled", "NO")

        def xcode(step, **env):
            log = args.out / f"{step}.log"
            with log.open("wb") as out:
                done = subprocess.run([str(a) for a in (*build, step)], timeout=900, stdout=out,
                                      stderr=subprocess.STDOUT, env={**os.environ, **env})
            if done.returncode:
                raise SystemExit(f"{step} failed:\n" + log.read_text(errors="replace")[-4000:])

        xcode("build-for-testing")
        run(*sim, "launch", "--terminate-running-process", args.device, game.app)
        first, seen, end = args.out / "first.png", None, time.monotonic() + 120
        while not seen and time.monotonic() < end:
            time.sleep(1)
            run(*sim, "io", args.device, "screenshot", first, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            seen = look(game, first.read_bytes())
        assert seen, "the game did not appear"
        # Calibration is not play. Pong advances while we wait for Xcode's
        # test runner; activating this same process can reopen a finished
        # match. The XCTest launches its own new process after calibration.
        run(*sim, "terminate", args.device, game.app)
        holds = [(*seen.at(x, y), seconds) for x, y, seconds in game.holds]
        # xcodebuild gives what starts with TEST_RUNNER_ to the test, without that start.
        xcode("test-without-building", TEST_RUNNER_GAME_ID=game.app, TEST_RUNNER_GAME_PICTURES=str(args.out),
              TEST_RUNNER_GAME_HOLDS=";".join(",".join(f"{v:.4f}" for v in hold) for hold in holds))
        run(*sim, "terminate", args.device, game.app)
    return {name: (args.out / f"{name}.png").read_bytes() for name in STEPS}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("system", choices=("android", "ios"))
    parser.add_argument("--game", choices=sorted(GAMES), required=True)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--device", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out = args.out.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    game = GAMES[args.game]
    about = json.loads((ROOT / "games" / args.game / "mobile/sprout.mobile.json").read_text(encoding="utf-8"))
    assert about["application_id"] == game.app, about
    judge(game, (android if args.system == "android" else ios)(args, game))
    print(f"PASS {args.system}: the exported {about['title']} was played by touch, turned, left, resumed and started again")


if __name__ == "__main__":
    main()
