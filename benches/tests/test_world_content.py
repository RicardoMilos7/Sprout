"""The reader of the disk crossing refuses incomplete or impossible results."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "spikes/world-services"))
import check_content as check


def log(frames=check.FRAMES, peak=90, delivered=9):
    rows = ["WORLD_CONTENT_ADAPTER backend=Test name=A card software=true"]
    rows += ["frame_ns=2000000 stream_ns=1000000"] * (frames - 1) + ["frame_ns=17000000 stream_ns=3000000"]
    rows.append("WORLD_CONTENT platform=web requested=10 cancelled=1 near_all=100 near_textures=90 near_meshes=80 "
                f"near_animation=70 near_audio=60 plain_near=5 wait_start=1 wait_jump1=2 wait_jump2=3 delivered={delivered}")
    rows += [f"WORLD_BUDGET category={c} peak={peak} cap=100" for c in ("textures", "meshes", "animation", "audio")]
    return "\n".join(rows)


class Reader(unittest.TestCase):
    def test_complete_lane(self):
        r = check.read_lane(log(), "web")
        self.assertEqual((r["frame_ms"]["p50"], r["frame_ms"]["worst"], r["missed_60hz"]), (2.0, 17.0, 1))
        self.assertEqual(r["best_quality_near"]["meshes"], 0.8)
        self.assertEqual(r["frames_until_complete"], [1, 2, 3])

    def test_a_passed_budget_a_lost_file_or_a_short_run_is_an_error(self):
        for bad in (log(peak=101), log(peak=0), log(delivered=8), log(frames=100)):
            with self.assertRaises(ValueError):
                check.read_lane(bad, "web")


if __name__ == "__main__":
    unittest.main()
