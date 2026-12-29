from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from roadmap import gates, link_problems, tag_of, wanted  # noqa: E402


class Roadmap(unittest.TestCase):
    def test_the_page_lists_every_milestone_with_streaming_before_networking(self):
        rows = gates((ROOT / "docs/roadmap.md").read_text(encoding="utf-8"))
        tags = [row[0] for row in rows]
        self.assertEqual(sorted(tags, key=lambda t: int(t[1:])), [f"M{i}" for i in range(20)])
        self.assertEqual(tags.index("M14"), tags.index("M8") + 1)
        titles = [title for title, _ in wanted(rows).values()]
        self.assertEqual(titles, sorted(titles))
        self.assertIn("After M8.", wanted(rows)["M14"][1])

    def test_titles_name_their_milestone(self):
        self.assertEqual([tag_of(t) for t in ["[M4] Reload", "[1.0] Ship", "Studio: theme", "[M4]x"]],
                         ["M4", "1.0", None, None])

    def test_a_gate_must_follow_the_one_before_and_list_its_issues(self):
        rows = [("M0", "a", 1, "x"), ("M1", "b", 5, "y")]
        issues = {1: {"title": "[M0] Gate", "body": "- [ ] #2"}, 2: {"title": "[M0] One", "body": ""},
                  5: {"title": "[M1] Gate", "body": "**Depends on:** #1 (prior gate).\n#6"},
                  6: {"title": "[M1] Two", "body": ""}}
        self.assertEqual(link_problems(rows, issues), [])
        issues[5]["body"] = "**Depends on:** #12.\n#66"
        self.assertEqual(link_problems(rows, issues), ["M1: #5 does not depend on #1", "M1: #5 does not list #6"])


if __name__ == "__main__":
    unittest.main()
