"""A normal window close is not evidence that the full smoke presented."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_studio import RECEIPTS, modes_for, require_receipt


class StudioSmokeReceipts(unittest.TestCase):
    def test_the_two_independent_ci_steps_cover_the_entire_suite_once(self):
        self.assertEqual(modes_for("crash"), ("--crash-smoke",))
        self.assertEqual(modes_for("windows"), ("--play-smoke", "--window-smoke", "--game-smoke"))
        self.assertEqual(modes_for("all"), modes_for("crash") + modes_for("windows"))

    def test_only_the_requested_mode_can_finish_its_probe(self):
        outputs = {
            "--crash-smoke": "Four crashes of the game left Studio open, with its unsaved scene and code.",
            "--play-smoke": ("Studio played 3 objects in process 201, paused, stepped one frame, "
                             "resumed, restarted and stopped it; the edit scene is unchanged."),
            "--window-smoke": "Native 2D, 3D and code window frames presented.",
            "--game-smoke": "The game window showed 133 game frames at 60 fps (16.71 ms) and closed.",
        }
        self.assertEqual(set(RECEIPTS), set(outputs))
        for mode, line in outputs.items():
            with self.subTest(mode=mode):
                require_receipt(mode, "device info\r\n" + line + "\r\n")
                for wrong in ["", "window closed", "error: " + line,
                              *(v for k, v in outputs.items() if k != mode)]:
                    with self.assertRaises(RuntimeError):
                        require_receipt(mode, wrong)
        with self.assertRaises(RuntimeError):
            require_receipt("--game-smoke", outputs["--game-smoke"].replace("133 game", "0 game"))
