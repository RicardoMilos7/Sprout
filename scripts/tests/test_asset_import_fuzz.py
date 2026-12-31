"""The glTF fuzz targets, committed corpus and bounded campaign gate stay wired."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PKG = ROOT / "packages/asset_import"


class AssetImportFuzz(unittest.TestCase):
    def test_corpus_copies_match_their_originals(self):
        copies = {
            "triangle.glb": "triangle.glb",
            "rich.glb": "rich.glb",
            "basis-required.glb": "upstream/basis-required.glb",
            "colors-alpha.glb": "upstream/colors-alpha.glb",
            "draco-flat.glb": "upstream/draco-flat.glb",
            "material-extensions.glb": "upstream/material-extensions.glb",
            "meshopt-triangles.glb": "upstream/meshopt-triangles.glb",
        }
        for copy, original in copies.items():
            with self.subTest(copy=copy):
                self.assertEqual(
                    (PKG / "fuzz/corpus/gltf_bytes" / copy).read_bytes(),
                    (PKG / "src/fixtures" / original).read_bytes(),
                    f"refresh {copy} from src/fixtures/{original}",
                )
        self.assertEqual(len((PKG / "fuzz/corpus/gltf_bytes/arbitrary").read_bytes()), 4)

    def test_fresh_schema_and_arbitrary_byte_targets_are_present(self):
        source = (PKG / "src/fuzz_tests.ct").read_text(encoding="utf-8")
        for token in (
            "fuzz gltf_bytes(data: [u8])",
            "fuzz gltf_structure(data: [u8])",
            "ModelSource.try_from_bytes",
            "put(&mut bytes, 0x46546c67)",
            "source.model",
            "source.geometry",
            "source.character",
        ):
            self.assertIn(token, source)
        for target in ("gltf_bytes", "gltf_structure"):
            seeds = [p for p in (PKG / "fuzz/corpus" / target).iterdir() if p.is_file()]
            self.assertTrue(seeds, f"missing committed seeds for {target}")

    def test_local_campaign_gate_replays_and_fuzzes_both_targets(self):
        script = (ROOT / "scripts/check_asset_import_fuzz.sh").read_text(encoding="utf-8")
        for token in (
            "--fuzz-replay",
            "gltf_bytes",
            "gltf_structure",
            "--max-time",
            "ASSET_FUZZ_SECONDS",
        ):
            self.assertIn(token, script)


if __name__ == "__main__":
    unittest.main()
