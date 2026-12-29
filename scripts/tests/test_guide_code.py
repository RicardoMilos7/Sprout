import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_guide_code as guide


class GuideCodeTests(unittest.TestCase):
    def page(self, text):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        page = Path(temp.name) / "page.md"
        page.write_text(text, encoding="utf-8")
        (Path(temp.name) / "one/src").mkdir(parents=True)
        return page

    def test_runs_only_the_game_and_its_tests(self):
        self.assertEqual(guide.command('sprout game new a --engine "/path/to/Sprout"', "S"),
                         ["S", "game", "new", "a", "--engine", str(guide.ROOT)])
        for line in ["rm -r x", "sprout export desktop", "carrot run x"]:
            with self.subTest(line=line), self.assertRaises(ValueError):
                guide.command(line, "S")

    def test_a_page_says_what_really_happens(self):
        text = "```sh\nsprout game new one\n```\n```carrot src/a.ct\nlet x = 1\n```\n```sh\nsprout game run one\n```\n```text\n{}\n```\n"
        done = type("Done", (), {"stdout": "the jar holds 3\n", "stderr": "", "returncode": 0})
        with patch.object(guide.subprocess, "run", return_value=done):
            page = self.page(text.format("jar holds 3"))
            self.assertEqual(guide.follow(page, "S", page.parent), {"files": 1, "commands": 2, "lines": 1})
            self.assertEqual((page.parent / "one/src/a.ct").read_text(), "let x = 1\n")
            page = self.page(text.format("jar holds 4"))
            with self.assertRaisesRegex(RuntimeError, "expected jar holds 4"):
                guide.follow(page, "S", page.parent)

    def test_every_fence_is_checked(self):
        page = self.page("```sh\nsprout game new one\n```\n```json\n{}\n```\n")
        done = type("Done", (), {"stdout": "", "stderr": "", "returncode": 0})
        with patch.object(guide.subprocess, "run", return_value=done), self.assertRaisesRegex(ValueError, "not checked"):
            guide.follow(page, "S", page.parent)


if __name__ == "__main__":
    unittest.main()
