"""Work by others, and media whose origin nobody wrote down, cannot slip in.

Everything that Sprout ships or a game made with it contains is listed in
docs/third-party-notices.md. These tests fail when a file arrives that the page
does not mention, and when the lists that copy notices disagree with each other.
"""
import ast
import os
from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath
import re
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "docs/third-party-notices.md"
MEDIA = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".svg", ".hdr", ".exr", ".ktx2", ".glb", ".gltf", ".fbx",
         ".obj", ".wav", ".ogg", ".mp3", ".flac", ".ttf", ".otf", ".woff", ".woff2", ".mp4", ".webm"}
# Libraries as files, which only a build may produce.
BINARY = {".dll", ".so", ".dylib", ".a", ".lib", ".exe", ".wasm", ".jar", ".aar"}
NOTICE = re.compile(r"^(licen[sc]e|copying|copyright|notice|ofl|unlicense)", re.I)


def tracked():
    names = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    return [PurePosixPath(n) for n in names if n]


def media_patterns(page):
    """The first column of the table under "Media in this repository"."""
    part = page.split("## Media in this repository", 1)[1].split("\n## ", 1)[0]
    return [p for row in re.findall(r"^\| (`.*?) \|", part, re.M) for p in re.findall(r"`([^`]+)`", row)]


def unlisted(files, patterns):
    return [str(f) for f in files if f.suffix.lower() in MEDIA and not any(fnmatchcase(str(f), p) for p in patterns)]


class ThirdParty(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = PAGE.read_text(encoding="utf-8")
        cls.files = tracked()

    def test_every_picture_sound_model_and_font_has_an_origin(self):
        patterns = media_patterns(self.page)
        self.assertEqual(unlisted(self.files, patterns), [], f"say where these come from in {PAGE.name}")
        unused = [p for p in patterns if not any(fnmatchcase(str(f), p) for f in self.files)]
        self.assertEqual(unused, [], "rows for files that are gone")

    def test_a_new_file_is_noticed(self):
        self.assertEqual(unlisted([PurePosixPath("games/new-game/art/hero.PNG")], media_patterns(self.page)),
                         ["games/new-game/art/hero.PNG"])

    def test_no_library_is_checked_in(self):
        self.assertEqual([str(f) for f in self.files if f.suffix.lower() in BINARY], [])

    def test_every_notice_file_and_downloaded_source_is_on_the_page(self):
        texts = [f for f in self.files if (NOTICE.match(f.name) and f.suffix.lower() in ("", ".txt", ".md", ".regex") or "licenses" in f.parts)
                 and f.parts[0] != "spikes" and str(f) != "LICENSE"]
        self.assertGreater(len(texts), 3)
        self.assertEqual([str(f) for f in texts if f"../{f}" not in self.page], [])
        fetched = [f for f in self.files if (f.suffix == ".cmake" or f.name == "CMakeLists.txt") and f.parts[0] != "spikes"
                   and re.search(r"FetchContent_Declare|ExternalProject_Add", (ROOT / f).read_text(encoding="utf-8"))]
        self.assertTrue(fetched)
        self.assertEqual([str(f) for f in fetched if f"../{f}" not in self.page], [])

    def carrot_notices(self):
        """What an exported game takes from Carrot's packages."""
        code = (ROOT / "packages/export/src/native.ct").read_text(encoding="utf-8")
        return set(re.findall(r'\("[\w-]+\.txt", "([^"]+)"\)', code))

    def test_exports_the_export_check_and_studio_copy_the_same_notices(self):
        exported = self.carrot_notices()
        self.assertGreater(len(exported), 5)
        for file, name, prefix in (("scripts/check_game_export.py", "CARROT_NOTICES", ""),
                                   ("packaging/studio/notices.py", "NATIVE", "toolchain/packages/")):
            tree = ast.parse((ROOT / file).read_text(encoding="utf-8"))
            table = next(ast.literal_eval(n.value) for n in tree.body
                         if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == name)
            self.assertEqual({v[len(prefix):] for v in table.values() if v.startswith(prefix)},
                             exported, file)
        for path in exported:
            self.assertIn(PurePosixPath(path).name, self.page)

    def test_the_toolchain_brought_no_new_notice(self):
        """With CARROT_PACKAGES: every notice in the installed packages is copied."""
        home = os.environ.get("CARROT_PACKAGES")
        if not home:
            self.skipTest("CARROT_PACKAGES names no toolchain")
        found = {p.relative_to(home).as_posix() for p in Path(home).rglob("*")
                 if NOTICE.match(p.name) and p.suffix != ".ct" and p.is_file()}
        # A text that is copied from another package is there already.
        copied = {(Path(home) / f).read_bytes() for f in self.carrot_notices()}
        found = {f for f in found if (Path(home) / f).read_bytes() not in copied}
        self.assertEqual(found - self.carrot_notices(), set(), "copy these into exports and list them")


if __name__ == "__main__":
    unittest.main()
