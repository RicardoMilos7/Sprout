from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_game_export import (  # noqa: E402
    glibc_floor,
    glibc_version,
    native_sidecar,
    project_member,
    target_image_matches,
)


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


class TargetImageTest(unittest.TestCase):
    def elf(self, machine=183):
        data = bytearray(64)
        data[:4] = b"\x7fELF"
        data[4], data[5], data[16], data[25] = 2, 1, 3, 1
        data[18:20] = machine.to_bytes(2, "little")
        return bytes(data)

    def pe(self, machine=0x8664, dll=False):
        data = bytearray(128)
        data[:2] = b"MZ"
        data[60:64] = (64).to_bytes(4, "little")
        data[64:68] = b"PE\0\0"
        data[68:70] = machine.to_bytes(2, "little")
        data[84:86] = (2).to_bytes(2, "little")
        data[86:88] = (0x2002 if dll else 2).to_bytes(2, "little")
        data[88:90] = (0x20b).to_bytes(2, "little")
        return bytes(data)

    def macho(self, filetype):
        data = bytearray(32)
        data[0:4] = (0xfeedfacf).to_bytes(4, "little")
        data[4:8] = (0x0100000c).to_bytes(4, "little")
        data[12:16] = filetype.to_bytes(4, "little")
        return bytes(data)

    def test_target_headers_match_only_their_architecture_and_kind(self):
        self.assertTrue(target_image_matches(self.elf(), "aarch64-unknown-linux-gnu"))
        self.assertFalse(target_image_matches(self.elf(), "x86_64-unknown-linux-gnu"))
        self.assertTrue(target_image_matches(self.pe(), "x86_64-pc-windows-msvc"))
        self.assertFalse(target_image_matches(self.pe(), "aarch64-pc-windows-msvc"))
        self.assertFalse(target_image_matches(self.pe(dll=True), "x86_64-pc-windows-msvc"))
        self.assertTrue(target_image_matches(self.pe(dll=True), "x86_64-pc-windows-msvc", library=True))
        self.assertTrue(target_image_matches(self.macho(2), "aarch64-apple-darwin"))
        self.assertFalse(target_image_matches(self.macho(2), "aarch64-apple-darwin", library=True))
        self.assertTrue(target_image_matches(self.macho(6), "aarch64-apple-darwin", library=True))
        self.assertFalse(target_image_matches(self.macho(6), "aarch64-apple-darwin"))

    def test_sidecar_names_are_checked(self):
        for name in ("lib/libwgpu_native.so", "wgpu_native.dll", "libcarrot_draco.so",
                     "Meadow.app/Contents/MacOS/libaccesskit-0.24.0.dylib", "vcruntime140.dll",
                     "lib/libktx.so.4"):
            self.assertTrue(native_sidecar(name), name)
        for name in ("data/art.png", "sprout-export.json", "licenses/Sprout-MIT.txt"):
            self.assertFalse(native_sidecar(name), name)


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
