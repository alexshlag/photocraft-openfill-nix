# Tests for the local-model family recognition (ticket 02: qwen-image files were skipped
# because classify() knew only SD1.5/SDXL/FLUX.1 Fill).
# Run: cd <repo> && ./python/bin/python3 -s -m unittest discover -s tests_local -v
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "OpenFill" / "openfill-photocraft-0.2.7"))

from openfill import local_models  # noqa: E402
SRC = REPO / "OpenFill" / "openfill-photocraft-0.2.7" / "openfill" / "local_models.py"
QWEN_FILE = Path("/home/andrew/.local/share/comfyui/models/diffusion_models/qwen-image-2.1-UC-int8_convrot.safetensors")


def _shapes(pairs):
    return {name: shape for name, shape in pairs}


QWEN_SHAPES = _shapes([
    ("img_in.weight", [4096, 64]),
    ("txt_in.in_layer.weight", [4096, 3584]),
    ("transformer_blocks.0.attn.to_q.weight", [4096, 4096]),
    ("transformer_blocks.0.img_mlp.proj.weight", [12288, 4096]),
])
FLUX_FILL_SHAPES = _shapes([
    ("img_in.weight", [3072, 384]),
    ("double_blocks.0.img_attn.qkv.weight", [3072, 6144]),
])
FLUX_DEV_SHAPES = _shapes([
    ("img_in.weight", [3072, 64]),
    ("double_blocks.0.img_attn.qkv.weight", [3072, 6144]),
])
SDXL_SHAPES = _shapes([
    ("diffusion_model.input_blocks.0.0.weight", [320, 4, 3, 3]),
    ("diffusion_model.label_emb.0.0.weight", [2816, 256]),
])
SD15_SHAPES = _shapes([
    ("diffusion_model.input_blocks.0.0.weight", [320, 9, 3, 3]),
])


class ClassifyTest(unittest.TestCase):
    def test_qwen_single_stream_mmdit(self):
        self.assertEqual(local_models.classify(QWEN_SHAPES).family, "qwen-edit")

    def test_flux_fill_still_first(self):
        self.assertEqual(local_models.classify(FLUX_FILL_SHAPES).family, "flux-fill")

    def test_flux_dev_rejected_with_message(self):
        found = local_models.classify(FLUX_DEV_SHAPES)
        self.assertEqual(found.family, "")
        self.assertIn("FLUX.1 Fill", found.note)

    def test_sdxl_and_sd15_unchanged(self):
        self.assertEqual(local_models.classify(SDXL_SHAPES).family, "sdxl")
        self.assertEqual(local_models.classify(SD15_SHAPES).family, "sd15-inpaint")

    def test_unknown_message_mentions_qwen(self):
        found = local_models.classify(_shapes([("random.weight", [1, 1])]))
        self.assertEqual(found.family, "")
        self.assertIn("Qwen-Image-Edit", found.note)


class WiringTest(unittest.TestCase):
    """Every family classify can return must be wired everywhere the scan touches it —
    a missing FAMILY_FOLDERS key raises and with_local() swallows the whole scan."""

    # gguf only makes sense for the transformer families that ship as GGUF
    EXTENSIONS = {
        "sd15-inpaint": (".safetensors",),
        "sdxl": (".safetensors",),
        "flux-fill": (".safetensors", ".gguf"),
        "qwen-edit": (".safetensors", ".gguf"),
    }

    def test_all_families_wired(self):
        for family, exts in self.EXTENSIONS.items():
            self.assertIn(family, local_models.FAMILY_FOLDERS, family)
            self.assertIn(family, local_models.FAMILY_NAMES, family)
            for ext in exts:
                template = local_models.TEMPLATES.get((family, ext))
                self.assertIsNotNone(template, f"{family}{ext}")

    def test_qwen_template_is_a_catalog_entry(self):
        import json

        catalog = json.loads((SRC.parent.parent / "models" / "catalog.json").read_text())
        entries = catalog if isinstance(catalog, list) else catalog.get("models")
        ids = {e.get("id") for e in entries}
        template = local_models.TEMPLATES[("qwen-edit", ".safetensors")]
        self.assertIn(template, ids)

    def test_gguf_folder_scanned(self):
        self.assertIn("gguf", local_models.FOLDERS)
        self.assertIn("gguf", local_models.FAMILY_FOLDERS["qwen-edit"])


@unittest.skipUnless(QWEN_FILE.is_file(), "the user's qwen file is not on this disk")
class LiveHeaderTest(unittest.TestCase):
    def test_user_qwen_file_classifies_as_qwen_edit(self):
        found = local_models.inspect(QWEN_FILE)
        self.assertEqual(found.family, "qwen-edit", found.note)

    def test_user_flux2_file_is_not_mistaken_for_fill(self):
        flux2 = QWEN_FILE.parent / "flux-2-klein-4b-fp8.safetensors"
        if not flux2.is_file():
            self.skipTest("flux-2-klein not on this disk")
        found = local_models.inspect(flux2)
        self.assertNotEqual(found.family, "flux-fill")


if __name__ == "__main__":
    unittest.main()