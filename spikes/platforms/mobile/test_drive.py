"""A scheduled callback or absent meter must not satisfy the mobile sound gate."""
import unittest
from drive import require_ios_cue


class CueChecks(unittest.TestCase):
    def test_one_real_completed_and_measured_clip(self):
        require_ios_cue(["touch down", "cue peak -12.8 dB", "cue played frames=960", "touch up"])

    def test_missing_silent_invalid_or_partial(self):
        for rows in [[], ["cue played frames=960"], ["cue peak -12.8 dB"],
                     ["cue peak -12.8 dB", "cue played frames=959"],
                     ["cue peak -80 dB", "cue played frames=960"],
                     ["cue peak inf dB", "cue played frames=960"],
                     ["cue peak 12.8 dB", "cue played frames=960"]]:
            with self.subTest(rows=rows), self.assertRaises(SystemExit):
                require_ios_cue(rows)
