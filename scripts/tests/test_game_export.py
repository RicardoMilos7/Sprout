from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_game_export import glibc_floor, glibc_version, project_member  # noqa: E402


class ProjectMemberTest(unittest.TestCase):
    def test_packed_project_data_keeps_its_own_prefix(self):
        for container in ("data/", "Meadow.app/Contents/Resources/data/"):
            self.assertEqual(project_member(container + "data/runtime.txt"), "data/runtime.txt")
            self.assertEqual(project_member(container + "art/model.gltf"), "art/model.gltf")
            self.assertEqual(project_member(container + "art/model.bin"), "art/model.bin")

    def test_executable_and_sdk_files_are_not_project_media(self):
        self.assertIsNone(project_member("Meadow.app/Contents/MacOS/Meadow"))
        self.assertIsNone(project_member("licenses/Carrot-MIT.txt"))
        self.assertIsNone(project_member("lib/libwgpu_native.so"))


class GlibcFloorTest(unittest.TestCase):
    def test_only_version_requirements_count_and_numeric_sort_wins(self):
        self.assertEqual(glibc_floor("""Version definition section
  Name: GLIBC_90.1
Version needs section
  Name: GLIBCXX_3.4.32
  Name: GLIBC_2.9
  Name: GLIBC_2.34
  Name: GLIBC_2.2.5
"""), (2, 34, 0))
        self.assertEqual(glibc_version("2.34"), glibc_version("2.34.0"))

    def test_flagged_relocations_set_floor_and_unsupported_tags_fail_closed(self):
        self.assertEqual(glibc_floor("Version needs section\n  Name: GLIBC_ABI_DT_RELR\n"), (2, 36, 0))
        with self.assertRaisesRegex(ValueError, "GLIBC_PRIVATE"):
            glibc_floor("Version needs section\n  Name: GLIBC_PRIVATE\n")
        self.assertIsNone(glibc_floor("No version information found in this file."))


if __name__ == "__main__":
    unittest.main()
