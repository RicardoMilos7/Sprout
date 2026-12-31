from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_game_export import project_member  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
