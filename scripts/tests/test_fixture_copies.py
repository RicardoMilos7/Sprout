"""Carrot embeds only files beside the source, so some tests keep a copy of a sample's file."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COPIES = {"editor/desktop/src/game_fixtures/hud-demo.scene.json": "games/hud-demo/scene.sprout.json"}


class FixtureCopies(unittest.TestCase):
    def test_copies_match_their_originals(self):
        for copy, original in COPIES.items():
            with self.subTest(copy=copy):
                self.assertEqual((ROOT / copy).read_text(encoding="utf-8"),
                                 (ROOT / original).read_text(encoding="utf-8"),
                                 f"copy {original} to {copy} again")


if __name__ == "__main__":
    unittest.main()
