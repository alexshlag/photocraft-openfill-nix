# Reference layer patch — completion note

**Date:** applied this session. **Package:** `OpenFill/openfill-photocraft-0.2.7` (unpacked zip, not a git repo).
**Backup:** `OpenFill/openfill-photocraft-0.2.7.BACKUP` (verified identical to the package before any edit).
**Spec:** `path.md` (Reference layer / Krita-style reference control for FLUX.2). All 8 changes applied; the
changed-file set is **exactly the eight files** `path.md` allows.

## What it does

A per-document **Reference** drop-down in the OpenFill panel (Fill and Remove tabs only). The chosen layer's
isolated pixels are exported *before* the scene is captured, so the reference never composites into the scene;
it is then fed to **FLUX.2** (`flux2_edit`) as an extra `ReferenceLatent` conditioning image. Picking **None**
(or leaving it unset) leaves the stock graph untouched.

## The eight changed files

| # | File | Change |
|---|------|--------|
| 1 | `openfill/config.py` | `Settings.reference_layer: str = field(default="", metadata={"persist": False})` — session-only, never written to disk. |
| 2 | `openfill_photocraft/web.py` | `"reference_layer": str` added to `EDITABLE`. |
| 3 | `openfill/backend.py` | `InpaintRequest.reference_png: bytes = b""` and `reference_ref: str = ""`. |
| 4 | `openfill/backends/comfy.py` | `ComfyBackend.inpaint` uploads `reference_png` (own try/except; on failure leaves `reference_ref = ""`). |
| 5 | `openfill/workflow.py` | `build_flux2_edit` wires `LoadImage → ImageScale → VAEEncode → ReferenceLatent` when a reference is present. **`build_fill` is byte-identical** (verified by diff). |
| 6 | `openfill/app.py` | `generative_fill` exports/hides/restores the reference around the capture; `reload_settings` preserves `reference_layer` (like `gemini_credentials`). |
| 7 | `openfill_photocraft/bridge.py` | `PhotoCraftBridge.export_layer_png` / `set_layer_visible` + pure helpers `reference_picture_layers` / `reference_choices` / `resolve_reference`. |
| 8 | `openfill_photocraft/bar.py` | `ui.Select` "Reference" row after Model (packed for Fill/Remove only), `ReferenceMemory` session map, off-thread layer-list refresh (≤2 s, stale replies discarded, keyed by tab index + document name). |

## Invariants honoured (path.md)

- `None` ⇒ stock graph unchanged; reference failure **never** fails the job (logged at every layer, never raised).
- Reference exported **before** capture, layer hidden during capture, visibility restored in `finally`.
- No control-channel / ComfyUI calls on the UI thread (layer list read on a worker thread, marshalled back with `call_soon`).
- No secrets in logs (only layer name and byte counts).
- Additive and idempotent; `reference_layer` is `persist=False` and survives `reload_settings`.
- Sizing is computed in the builder from `png.read_header` (rule 8); long side capped at 1024 px.

## Tests

**Location:** `tests_reference/test_reference_patch.py` (21 tests, outside the package).
**Run:**
```sh
cd /home/andrew/programs/photocraft-openfill-setup-main
./python/bin/python3 -s -m unittest discover -s tests_reference -v
```
**Result:** `Ran 21 tests … OK`.

Coverage: FLUX.2 graph wiring (6), `Settings` default + non-persistence (2), `InpaintRequest` fields (2),
`EDITABLE` (1), reference rules — group/missing/stale spec, None ⇒ stock (4), `ReferenceMemory` session map
(6: empty default, round-trip, clear, per-document, 32-entry cap, forget).

## Needs a manual smoke test (tk glue — cannot run headless)

The pure logic is unit-tested; the tkinter widget behaviour is not (no display in this environment). After
launching, confirm:

1. **Reference** row appears under **Model**, only on **Fill** and **Remove** (hidden on Expand/Cutout/Upscale/Create).
2. Drop-down lists **None** first, then picture layers (groups/folders excluded); duplicate names show as `Name (ID n)`.
3. Picking a layer survives switching Fill ⇄ Remove, and is **not** persisted across panel restarts.
4. Switching documents restores that document's own choice; a layer deleted/renamed away falls back to **None**.
5. With a reference chosen and a **FLUX.2** model selected, a Fill run does **not** fail and the reference does
   not appear composited into the result. With a non-FLUX.2 model, the log notes the reference was ignored.

## Notes

- The reference applies to **`flux2_edit` only** (rule 7). Other templates log and skip.
- The chosen spec is stored as the exact layer name when unique and non-numeric, else `id:<n>` (rule 2), so
  renames keep id-based choices alive.
- Models are still required for a functional Fill/Remove test: gear → Models → install **LaMa** (~0.2 GB) and
  **DreamShaper 8 Inpainting** (~2 GB).

## Rollback

Restore the package from the backup and delete the test directory:
```sh
cd /home/andrew/programs/photocraft-openfill-setup-main/OpenFill
rm -rf openfill-photocraft-0.2.7
cp -a openfill-photocraft-0.2.7.BACKUP openfill-photocraft-0.2.7
rm -rf ../tests_reference
```
The backup is the pristine pre-patch tree; restoring it is deterministic.