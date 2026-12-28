"""Small release-site tests. The workflow additionally builds/checks the real API."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import game_guide as site


class GameGuideTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def test_published_versions_resolve_annotated_tags_not_current_head_or_drafts(self):
        def git(*args):
            return site.git(self.root, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args)
        git("init", "-q")
        git("commit", "--allow-empty", "-qm", "shipped")
        old = git("rev-parse", "HEAD")
        git("tag", "-am", "release", "v0.1.0")
        git("commit", "--allow-empty", "-qm", "new API")
        main = git("rev-parse", "HEAD")
        actual = site.discover(self.root, [{"tag_name": "v0.1.0", "draft": False},
                                           {"tag_name": "v0.2.0", "draft": True}])
        self.assertEqual(actual, [{"version": "dev", "commit": main}, {"version": "v0.1.0", "commit": old}])
        self.assertNotEqual(main, old)
        with self.assertRaises((ValueError, subprocess.CalledProcessError)):
            site.discover(self.root, [{"tag_name": "v0.3.0", "draft": False}])
        for bad in ["../dev", "refs/main", ".hidden", "DEV", "<script>", "1.2", "v01.0.0"]:
            with self.subTest(value=bad), self.assertRaises(ValueError):
                site.valid_version(bad)

    def test_rewrite_links_to_published_page_or_immutable_source_reject_missing_and_escape(self):
        docs = self.root / "docs/guide"
        docs.mkdir(parents=True)
        guide = docs / "README.md"
        other = docs / "example.md"
        other.touch()
        (self.root / "README.md").touch()
        sha = "a" * 40

        def link(url):
            node = {"t": "Link", "c": [["", [], []], [], [url, ""]]}
            site.rewrite(node, self.root, guide, sha)
            return node["c"][2][0]
        self.assertEqual(link("example.md#build"), "example.html#build")
        self.assertEqual(link("../../README.md#engine"), f"{site.SOURCE}{sha}/README.md#engine")
        self.assertEqual(link("#install"), "#install")
        for bad in ["missing.md", "javascript:alert(1)", "//bad", "file:///etc/passwd", "../../../private"]:
            with self.subTest(value=bad), self.assertRaises(ValueError):
                link(bad)

    def test_real_search_contract_checks_every_result_and_all_versions_before_index(self):
        def part(v, sha):
            doc = self.root / v
            api = doc / "api"
            api.mkdir(parents=True)
            (api / "index.html").touch()
            (doc / "index.html").touch()
            rows = [{"n": name, "u": "index.html"} for name in ("Query", "Commands", "Transform")]
            def write(items):
                (api / "search-index.js").write_text("window.CARROT_DOC_INDEX = " + json.dumps(items) + ";")
            write(rows)
            self.assertEqual(site.check_search(api), 3)
            write([*rows, {"n": "Bad", "u": "../index.html"}])
            with self.assertRaises(ValueError):
                site.check_search(api)
            write(rows)
            data = {"version": v, "commit": sha}
            (doc / "version.json").write_text(json.dumps(data))
            return data
        dev, old = part("dev", "a" * 40), part("v0.1.0", "b" * 40)
        with self.assertRaisesRegex(ValueError, "does not match"):
            site.index(self.root, [dev, dict(old, commit="c" * 40)])
        self.assertFalse((self.root / "index.html").exists())
        site.index(self.root, [dev, old])
        self.assertIn('href="v0.1.0/api/index.html"', (self.root / "index.html").read_text())
