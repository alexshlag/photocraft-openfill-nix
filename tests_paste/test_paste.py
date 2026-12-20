# OpenFill for PhotoCraft
# SPDX-License-Identifier: Apache-2.0
"""Ticket 03: paste in the prompt survives an image-only clipboard.

Pure logic (``clipboard_text``), source guards on the bindings, and a live Tk
round-trip through the real CLIPBOARD when a display is available.
"""

import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1] / "OpenFill" / "openfill-photocraft-0.2.7"
sys.path.insert(0, str(ROOT))

from openfill_photocraft import ui  # noqa: E402  (tkinter imports fine headless)


class ClipboardTextTest(unittest.TestCase):
    def test_tk_success_skips_fallback(self) -> None:
        calls = []
        self.assertEqual(
            ui.clipboard_text(lambda: "из буфера", lambda: calls.append(1) or "wayland"),
            "из буфера",
        )
        self.assertEqual(calls, [])

    def test_fallback_when_tk_raises(self) -> None:
        def boom() -> str:
            raise RuntimeError("selection data failed to convert")

        self.assertEqual(ui.clipboard_text(boom, lambda: "wayland"), "wayland")

    def test_fallback_when_tk_empty(self) -> None:
        self.assertEqual(ui.clipboard_text(lambda: "", lambda: "wayland"), "wayland")

    def test_both_empty(self) -> None:
        self.assertEqual(ui.clipboard_text(lambda: "", lambda: ""), "")

    def test_fallback_raises(self) -> None:
        def boom() -> str:
            raise OSError("no wl-paste")

        self.assertEqual(ui.clipboard_text(boom, boom), "")

    def test_no_fallback(self) -> None:
        def boom() -> str:
            raise RuntimeError("x")

        self.assertEqual(ui.clipboard_text(boom), "")


class SourceGuardTest(unittest.TestCase):
    """The bindings must stay wired in the package, not just in tests."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.ui_src = (ROOT / "openfill_photocraft" / "ui.py").read_text()
        cls.bar_src = (ROOT / "openfill_photocraft" / "bar.py").read_text()

    def test_paste_bound_to_handler(self) -> None:
        self.assertIn('t.bind("<<Paste>>", self._paste)', self.ui_src)

    def test_handler_falls_back(self) -> None:
        self.assertIn("_wl_paste_text", self.ui_src)
        self.assertIn('selection_get(selection="CLIPBOARD")', self.ui_src)

    def test_layout_shortcut_still_generates_paste(self) -> None:
        self.assertIn('"\\x16": "<<Paste>>"', self.ui_src)

    def test_layout_shortcut_covers_select_all(self) -> None:
        self.assertIn('t.bind("<KeyPress>", self._layout_shortcut', self.ui_src)
        self.assertIn('event.char == "\\x01"', self.ui_src)
        self.assertIn('tag_add("sel", "1.0", "end-1c")', self.ui_src)

    def test_bar_wires_empty_hint(self) -> None:
        self.assertIn("on_empty_paste=self._paste_empty_hint", self.bar_src)
        self.assertIn("def _paste_empty_hint", self.bar_src)


@unittest.skipUnless(os.environ.get("DISPLAY"), "no X display")
class LiveTkTest(unittest.TestCase):
    """Real Tk + real CLIPBOARD (xwayland-satellite / XWayland): the whole path
    from ``<<Paste>>`` to the Text widget, including the wl-paste fallback."""

    def setUp(self) -> None:
        import tkinter as tk

        if not shutil.which("wl-copy"):
            self.skipTest("no wl-copy")
        self.tk = tk
        self.hints: list[str] = []
        self.box = ui.PromptBox(
            self.root,
            on_submit=lambda: None,
            on_recall=lambda _step: None,
            on_empty_paste=lambda: self.hints.append("empty"),
        )
        self.box.pack()
        self.root.update()

    @classmethod
    def setUpClass(cls) -> None:
        import tkinter as tk

        # one interpreter for the whole class: ui.FONTS caches tkfont.Font objects
        # bound to the root, and a destroyed root poisons the next test
        cls.root = tk.Tk()
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.root.destroy()

    def tearDown(self) -> None:
        self.box.destroy()

    def _copy(self, text: str) -> None:
        subprocess.run(["wl-copy"], input=text.encode(), check=True)
        # let the clipboard owner settle and the bridge answer the first request
        subprocess.run(["wl-paste", "-t", "text/plain"], capture_output=True, timeout=10)

    def test_pastes_text(self) -> None:
        self._copy("Тест вставки: hello 42")
        self.box._paste(None)
        self.root.update()
        self.assertEqual(self.box.get(), "Тест вставки: hello 42")
        self.assertEqual(self.hints, [])

    def test_cyrillic_keysym_inserts_char(self) -> None:
        # ticket 06: xwayland-satellite forwards Cyrillic keysyms capitalised
        # ("Cyrillic_ef"), Tk's keysym->char table is case-sensitive, so
        # event.char arrives empty; _key maps the name back by hand
        self.box._key(SimpleNamespace(keysym="Cyrillic_ef", char="", state=0))
        self.box._key(SimpleNamespace(keysym="Cyrillic_yeru", char="", state=0x1))
        # Shift-held keys arrive with an upper-case name tail too: "Cyrillic_EF"
        self.box._key(SimpleNamespace(keysym="Cyrillic_EF", char="", state=0x1))
        self.root.update()
        self.assertEqual(self.box.get(), "фЫФ")
        # a latin keysym already carries char: the cyr branch must not double it
        self.box._key(SimpleNamespace(keysym="f", char="f", state=0))
        self.root.update()
        self.assertEqual(self.box.get(), "фЫФ")

    # sorts LAST on purpose: <<Copy>> makes the Text widget the X selection
    # owner, and the xwayland-satellite proxy keeps serving that stale owner
    # to later X-side reads, so any test after a copy would read stale text
    def test_zz_ctrl_a_selects_all_then_copies(self) -> None:
        self._copy("будущее")
        self.box._paste(None)
        self.root.update()
        # event_generate cannot carry -char, so drive the bound handler the
        # way <KeyPress> would: control state + the layout-independent char
        self.box._layout_shortcut(SimpleNamespace(state=0x4, char="\x01"))
        self.root.update()
        sel = [str(i) for i in self.box.text.tag_ranges("sel")]
        self.assertEqual(sel, ["1.0", self.box.text.index("end-1c")])
        self.box.text.event_generate("<<Copy>>")
        self.root.update()
        # read the X clipboard natively: after <<Copy>> the owner is the Text
        # widget itself, and it only offers X targets (TK_WINDOW/UTF8_STRING),
        # which wl-paste -t text/plain does not match (and sometimes hangs on)
        out = self.root.selection_get(selection="CLIPBOARD")
        self.assertEqual(out, "будущее")

    def test_image_only_clipboard_hints(self) -> None:
        # a 1x1 png: the owner offers image/png only
        png = bytes.fromhex(
            "89504e470d0a1a0a0000000d4948445200000001000000010802000000907753"
            "de0000000c4944415408d763f8ffffff3f0005fe02fea735d0840000000049454e44ae426082"
        )
        subprocess.run(["wl-copy", "-t", "image/png"], input=png, check=True)
        subprocess.run(["wl-paste", "--list-types"], capture_output=True, timeout=10)
        self.box._paste(None)
        self.root.update()
        self.assertEqual(self.box.get(), "")
        self.assertEqual(self.hints, ["empty"])


if __name__ == "__main__":
    unittest.main(verbosity=2)