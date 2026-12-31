"""The judge of the exported phone games, on pictures drawn here instead of a phone's."""
import io
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import play_mobile_game as play  # noqa: E402

try:
    from PIL import Image, ImageDraw
except ImportError:
    Image = None


def pong(size, room, left=90, right=90, ball=(200, 60), turn=0, score=(1, 0)):
    """The court as games/pong/mobile draws it, between the bars (left, top, right, bottom) of a phone."""
    court = Image.new("RGB", (320, 180), (16, 24, 32))
    draw = ImageDraw.Draw(court)
    for y in range(2, 180, 10):
        draw.rectangle((159, y, 160, y + 4), (84, 104, 100))
    for x, y in ((12, left), (304, right)):
        draw.rectangle((x, y - 17, x + 3, y + 16), (145, 222, 169))
    for i in range(score[0]):
        draw.rectangle((141 - i * 5, 6, 143 - i * 5, 14), (145, 222, 169))
    for i in range(score[1]):
        draw.rectangle((177 + i * 5, 6, 179 + i * 5, 14), (255, 230, 167))
    draw.rectangle((ball[0] - 3, ball[1] - 3, ball[0] + 2, ball[1] + 2), (255, 230, 167))
    w, h = size[0] - room[0] - room[2], size[1] - room[1] - room[3]
    scale = min(w / 320, h / 180)
    court = court.resize((round(320 * scale), round(180 * scale)), Image.Resampling.NEAREST)
    screen = Image.new("RGB", size, (11, 16, 15))
    screen.paste(court, (room[0] + (w - court.width) // 2, room[1] + (h - court.height) // 2))
    out = io.BytesIO()
    screen.rotate(turn, expand=True).save(out, "PNG")
    return out.getvalue()


@unittest.skipUnless(Image, "needs Pillow")
class Judge(unittest.TestCase):
    def setUp(self):
        tall, wide = ((603, 1311), (0, 93, 0, 51)), ((1311, 603), (93, 0, 93, 31))
        moved = {"left": 17, "right": 120}
        blank = io.BytesIO()
        Image.new("RGB", (603, 1311), (200, 120, 60)).save(blank, "PNG")
        self.good = {
            "start": pong(*tall), "held": pong(*tall, **moved, ball=(90, 20)),
            "landscape": pong(*wide, **moved, ball=(100, 40)), "portrait": pong(*tall, **moved),
            "home": blank.getvalue(), "resumed": pong(*tall, **moved), "relaunched": pong(*tall)}
        self.tall, self.wide, self.moved = tall, wide, moved

    def refused(self, why, **wrong):
        with self.assertRaisesRegex(AssertionError, why):
            play.judge(play.Pong, {**self.good, **wrong})

    def test_a_game_that_works_passes_whichever_way_a_picture_lies(self):
        for turn in (0, 90, 270):
            picture = pong(*self.wide, **self.moved, turn=turn)
            play.judge(play.Pong, {**self.good, "landscape": picture})

    def test_what_is_wrong_is_named(self):
        fresh, empty = self.good["start"], self.good["home"]
        self.refused("left finger", held=fresh)
        self.refused("resumed", resumed=fresh)
        self.refused("after a new start", relaunched=self.good["held"])
        self.refused("after going home", home=fresh)
        self.refused("not on the screen: portrait", portrait=empty)
        self.refused("did not turn", landscape=self.good["portrait"])
        self.refused("stands still", **{name: pong(*self.wide if name == "landscape" else self.tall, **(
            {} if name in ("start", "relaunched") else self.moved)) for name in play.STEPS if name != "home"})

    def test_finished_calibration_match_is_not_a_valid_start(self):
        for loss in ((7, 0), (1, 7)):
            with self.subTest(loss=loss):
                old = pong(*self.tall, score=loss)
                self.assertEqual(play.look(play.Pong, old).state["score"], loss)
                self.refused("started in a finished match", start=old)
        ball = pong(*self.tall, score=(1, 6), ball=(208, 10))
        self.assertEqual(play.look(play.Pong, ball).state["score"], (1, 6))


if __name__ == "__main__":
    unittest.main()
