"""Tests for the path.md Reference-layer patch (OpenFill for PhotoCraft).

These live OUTSIDE the package on purpose: path.md rule 13 keeps the package's changed-file
set at exactly eight files, and the Rollback section says to ship notes outside the package.

Run with the private runtime:
    ROOT/python/bin/python3 -s -m unittest discover -s ROOT/tests_reference -v
"""

from __future__ import annotations

import dataclasses
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "OpenFill" / "openfill-photocraft-0.2.7"
sys.path.insert(0, str(PKG))

from PIL import Image  # noqa: E402

from openfill import workflow, png  # noqa: E402
from openfill.backend import InpaintRequest, ModelSpec, Sampling  # noqa: E402
from openfill.config import Settings  # noqa: E402
import openfill_photocraft.bridge as bridge  # noqa: E402
import openfill_photocraft.web as web  # noqa: E402


def _png(width: int, height: int) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), (10, 20, 30)).save(buf, "PNG")
    return buf.getvalue()


def _flux2_model() -> ModelSpec:
    return ModelSpec(
        arch="flux2",
        unet="flux2klein.safetensors",
        clip1="qwen3_text.safetensors",
        vae="flux2vae.safetensors",
    )


def _request(ref_png: bytes = b"", ref_ref: str = "", work=(512, 512), size=(512, 512)) -> InpaintRequest:
    req = InpaintRequest(
        image_png=_png(size[0], size[1]),
        mask_png=_png(size[0], size[1]),
        width=size[0],
        height=size[1],
        work_width=work[0],
        work_height=work[1],
        prompt="a cat on a mat",
        negative="ugly",
        model=_flux2_model(),
        sampling=Sampling(steps=4, cfg=1.0, denoise=1.0, seed=42),
        color_match=0.0,
    )
    req.reference_png = ref_png
    req.reference_ref = ref_ref
    return req


# --------------------------------------------------------------------------- graph


class Flux2GraphTest(unittest.TestCase):
    def test_stock_graph_unchanged_without_reference(self):
        """Verify: 'with None the graph contains no reference nodes' / stock node set."""
        graph = workflow.build_flux2_edit(_request(), "sb-x-image.png", "sb-x-mask.png", 42, workflow.Capabilities())
        for absent in ("load_reference", "reference_scale", "reference_encode", "pos_ref_img", "neg_ref_img"):
            self.assertNotIn(absent, graph, f"stock graph must not contain {absent}")
        ref_latents = [n for n in graph.values() if n["class_type"] == "ReferenceLatent"]
        self.assertEqual(len(ref_latents), 2, "stock graph wires the scene as ref into pos+neg only")
        self.assertEqual(graph["guider"]["inputs"]["positive"], ["pos_ref", 0])
        self.assertEqual(graph["guider"]["inputs"]["negative"], ["neg_ref", 0])

    def test_reference_graph_wired_to_both_conditionings(self):
        """Verify: 'reference path wired to both conditionings'."""
        graph = workflow.build_flux2_edit(
            _request(_png(1200, 800), "sb-x-reference.png"),
            "sb-x-image.png",
            "sb-x-mask.png",
            42,
            workflow.Capabilities(),
        )
        # LoadImage reads the uploaded reference
        self.assertEqual(graph["load_reference"]["class_type"], "LoadImage")
        self.assertEqual(graph["load_reference"]["inputs"]["image"], "sb-x-reference.png")
        # VAEEncode on the scaled reference, using the same VAE as the scene
        self.assertEqual(graph["reference_encode"]["class_type"], "VAEEncode")
        # the reference is encoded with the same VAE as the scene
        self.assertEqual(graph["reference_encode"]["inputs"]["vae"], graph["encode"]["inputs"]["vae"])
        # ReferenceLatent chained onto the scene refs, for positive AND negative
        self.assertEqual(graph["pos_ref_img"]["class_type"], "ReferenceLatent")
        self.assertEqual(graph["pos_ref_img"]["inputs"]["conditioning"], ["pos_ref", 0])
        self.assertEqual(graph["pos_ref_img"]["inputs"]["latent"], ["reference_encode", 0])
        self.assertEqual(graph["neg_ref_img"]["class_type"], "ReferenceLatent")
        self.assertEqual(graph["neg_ref_img"]["inputs"]["conditioning"], ["neg_ref", 0])
        self.assertEqual(graph["neg_ref_img"]["inputs"]["latent"], ["reference_encode", 0])
        # the guider takes the reference-augmented conditionings
        self.assertEqual(graph["guider"]["inputs"]["positive"], ["pos_ref_img", 0])
        self.assertEqual(graph["guider"]["inputs"]["negative"], ["neg_ref_img", 0])

    def test_reference_scale_fits_work_box_in_multiples_of_16(self):
        """Verify: 'one ImageScale with multiples of 16'. Rule 8: fit inside the work box,
        floor both sides to a multiple of 16; a reference smaller than the box is not enlarged."""
        graph = workflow.build_flux2_edit(
            _request(_png(1200, 800), "sb-x-reference.png", work=(512, 512)),
            "sb-x-image.png",
            "sb-x-mask.png",
            42,
            workflow.Capabilities(),
        )
        scale = graph["reference_scale"]
        self.assertEqual(scale["class_type"], "ImageScale")
        w, h = scale["inputs"]["width"], scale["inputs"]["height"]
        self.assertEqual(w % 16, 0)
        self.assertEqual(h % 16, 0)
        self.assertLessEqual(w, 512)
        self.assertLessEqual(h, 512)
        # aspect preserved (1200x800 -> 3:2); 512 wide => ~341 tall => floored to 336
        self.assertEqual((w, h), (512, 336))

    def test_small_reference_is_not_upscaled(self):
        """A reference that already fits inside the work box keeps its size (floored to 16)."""
        graph = workflow.build_flux2_edit(
            _request(_png(100, 80), "sb-x-reference.png", work=(512, 512)),
            "sb-x-image.png",
            "sb-x-mask.png",
            42,
            workflow.Capabilities(),
        )
        scale = graph["reference_scale"]["inputs"]
        self.assertEqual((scale["width"], scale["height"]), (96, 80))

    def test_no_duplicate_node_ids_with_reference(self):
        graph = workflow.build_flux2_edit(
            _request(_png(64, 64), "sb-x-reference.png"),
            "sb-x-image.png",
            "sb-x-mask.png",
            42,
            workflow.Capabilities(),
        )
        # Graph.add raises on a duplicate id, so a successful build already proves uniqueness;
        # assert the reference nodes are all present and distinct.
        self.assertTrue({"load_reference", "reference_scale", "reference_encode", "pos_ref_img", "neg_ref_img"} <= set(graph))


# --------------------------------------------------------------------------- settings


class SettingsTest(unittest.TestCase):
    def test_reference_layer_is_not_persisted(self):
        """Rule 6: the choice is never saved; config.json never holds reference_layer."""
        s = Settings()
        self.assertTrue(hasattr(s, "reference_layer"), "Settings needs a reference_layer field")
        s.reference_layer = "Layer A"
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "config.json"
            s.save(path)
            data = json.loads(path.read_text())
            self.assertNotIn("reference_layer", data, "reference_layer must never reach config.json")
            fresh = Settings.load(path, backup=False)
            self.assertEqual(fresh.reference_layer, "", "a reload starts from the default (empty)")

    def test_reload_settings_keeps_live_value(self):
        """Rule 6: App.reload_settings must keep the live value, exactly like gemini_credentials.
        The real method is bound to a stand-in (it only touches settings + paths.config)."""
        from openfill.app import App

        class _StandIn:
            def __init__(self, settings, config):
                self.settings = settings
                self.paths = type("_Paths", (), {"config": config})()

        with tempfile.TemporaryDirectory() as d:
            config = Path(d) / "config.json"
            Settings().save(config)
            app = _StandIn(Settings(), config)
            app.settings.reference_layer = "Cat"
            App.reload_settings(app)  # the real method, unbound
            self.assertEqual(app.settings.reference_layer, "Cat", "reload_settings must restore the live value")


# --------------------------------------------------------------------------- request


class RequestTest(unittest.TestCase):
    def test_reference_fields_default_empty(self):
        fields = {f.name: f for f in dataclasses.fields(InpaintRequest)}
        self.assertIn("reference_png", fields, "InpaintRequest needs reference_png")
        self.assertEqual(fields["reference_png"].default, b"")
        self.assertIn("reference_ref", fields, "InpaintRequest needs reference_ref")
        self.assertEqual(fields["reference_ref"].default, "")

    def test_planned_inherits_reference_fields(self):
        self.assertTrue(issubclass(workflow.PlannedInpaintRequest, InpaintRequest))
        names = {f.name for f in dataclasses.fields(workflow.PlannedInpaintRequest)}
        self.assertIn("reference_png", names)
        self.assertIn("reference_ref", names)


# --------------------------------------------------------------------------- web


class EditableTest(unittest.TestCase):
    def test_reference_layer_is_editable(self):
        self.assertIn("reference_layer", web.EDITABLE)
        self.assertIs(web.EDITABLE["reference_layer"], str)


# --------------------------------------------------------------------------- rules 1-3


def _rows():
    return [
        {"id": 1, "name": "Background", "kind": "Pixel", "depth": 0, "parent": None, "visible": True, "bounds": [0, 0, 64, 64]},
        {"id": 2, "name": "G", "kind": "Group", "depth": 0, "parent": None, "visible": True, "bounds": None},
        {"id": 3, "name": "Cat", "kind": "Pixel", "depth": 1, "parent": 2, "visible": True, "bounds": [0, 0, 10, 10]},
        {"id": 4, "name": "Cat", "kind": "Pixel", "depth": 0, "parent": None, "visible": False, "bounds": [0, 0, 10, 10]},
    ]


class ReferenceRulesTest(unittest.TestCase):
    def test_group_kinds_are_skipped(self):
        """Rule 1: picture layers only; 'group'/'folder' kinds skipped (case-insensitive)."""
        pics = bridge.reference_picture_layers(_rows())
        self.assertEqual([r["id"] for r in pics], [1, 3, 4])
        # a folder kind is skipped too, whatever the capitalisation
        rows = [{"id": 9, "name": "F", "kind": "Folder"}]
        self.assertEqual(bridge.reference_picture_layers(rows), [])

    def test_spec_is_unique_name_else_id(self):
        """Rule 2: store the exact name when unique and not numeric; otherwise id:<n>."""
        choices = {spec: (label, row["id"]) for label, spec, row in bridge.reference_choices(_rows())}
        self.assertIn("Background", choices, "a unique non-numeric name is its own spec")
        self.assertNotIn("Cat", choices, "a duplicate name is not stored as a bare name")
        self.assertIn("id:3", choices)
        self.assertIn("id:4", choices)

    def test_duplicate_names_shown_with_id(self):
        """Rule 3: duplicate names are shown as 'Name (ID n)'."""
        labels = [label for label, _spec, _row in bridge.reference_choices(_rows())]
        self.assertIn("Cat (ID 3)", labels)
        self.assertIn("Cat (ID 4)", labels)
        self.assertIn("Background", labels)

    def test_resolve_accepts_id_name_and_bare_id(self):
        """Rule 2: resolution accepts id:<n>, exact name, or bare id."""
        row, status = bridge.resolve_reference(_rows(), "id:3")
        self.assertEqual(status, "ok")
        self.assertEqual(row["id"], 3)
        row, status = bridge.resolve_reference(_rows(), "Background")
        self.assertEqual(status, "ok")
        self.assertEqual(row["id"], 1)
        row, status = bridge.resolve_reference(_rows(), "4")  # bare id
        self.assertEqual(status, "ok")
        self.assertEqual(row["id"], 4)

    def test_resolve_group_and_missing(self):
        """Rule 1: a store that resolves to a group is reported as a group; unknown is missing."""
        _row, status = bridge.resolve_reference(_rows(), "id:2")  # a Group
        self.assertEqual(status, "group")
        _row, status = bridge.resolve_reference(_rows(), "Nonexistent")
        self.assertEqual(status, "missing")
        _row, status = bridge.resolve_reference(_rows(), "Cat")  # duplicate name: not resolvable
        self.assertEqual(status, "missing")
        _row, status = bridge.resolve_reference(_rows(), "")
        self.assertEqual(status, "missing")


# --------------------------------------------------------------------------- rule 5 memory


class ReferenceMemoryTest(unittest.TestCase):
    """Rule 5: the session map document -> spec, keyed by (tab index, name), capped at 32."""

    def setUp(self):
        from openfill_photocraft.bar import ReferenceMemory  # lazy: only this class needs bar.py

        self.ReferenceMemory = ReferenceMemory
        self.mem = ReferenceMemory()

    def test_lookup_empty_by_default(self):
        self.assertEqual(self.mem.lookup((0, "photo.png")), "")

    def test_remember_roundtrip(self):
        self.mem.remember((0, "photo.png"), "Cat")
        self.assertEqual(self.mem.lookup((0, "photo.png")), "Cat")

    def test_remember_empty_clears(self):
        self.mem.remember((0, "photo.png"), "Cat")
        self.mem.remember((0, "photo.png"), "")
        self.assertEqual(self.mem.lookup((0, "photo.png")), "")

    def test_documents_keep_their_own_spec(self):
        """A choice is never applied to another document."""
        self.mem.remember((0, "a.png"), "Cat")
        self.mem.remember((1, "b.png"), "Dog")
        self.assertEqual(self.mem.lookup((0, "a.png")), "Cat")
        self.assertEqual(self.mem.lookup((1, "b.png")), "Dog")
        self.assertEqual(self.mem.lookup((0, "b.png")), "", "a document with no spec is empty")

    def test_capped_at_32_documents(self):
        for i in range(self.ReferenceMemory.CAP):
            self.mem.remember((0, f"d{i}.png"), f"spec{i}")
        self.mem.remember((0, "overflow.png"), "x")  # one too many: the oldest is evicted
        self.assertEqual(len(self.mem._map), self.ReferenceMemory.CAP)
        self.assertEqual(self.mem.lookup((0, "d0.png")), "", "the oldest document was evicted")
        self.assertEqual(self.mem.lookup((0, "overflow.png")), "x")

    def test_forget_removes_entry(self):
        """Rule 3: a stale spec leaves no entry behind."""
        self.mem.remember((0, "a.png"), "Cat")
        self.mem.forget((0, "a.png"))
        self.assertEqual(self.mem.lookup((0, "a.png")), "")


if __name__ == "__main__":
    unittest.main(verbosity=2)