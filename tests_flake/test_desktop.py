# Tests for the "OpenFill + PhotoCraft" desktop entry (flake.nix, packages.desktop).
#
# Why a separate entry at all: the plain PhotoCraft shortcut must keep launching
# plain PhotoCraft. Until now the only "PhotoCraft" entry in the launcher was a
# hand-placed file in ~/.local/share/applications that shadowed the nixpkgs one
# and ran PhotoCraft *through* OpenFill, leaving no plain mode reachable.
#
# Build first, then run:
#   nix build .#desktop
#   OPENFILL_DESKTOP=$PWD/result-desktop python3 -m unittest discover -s tests_flake

import subprocess
import sys
import unittest
from configparser import ConfigParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _artifacts import desktop_dir as _build_desktop  # noqa: E402

# makeDesktopItem writes into <out>/share/applications/<desktopName>.desktop
DESKTOP_DIR = _build_desktop()


def _read_desktop() -> tuple[ConfigParser, Path]:
    files = sorted(DESKTOP_DIR.glob("share/applications/*.desktop"))
    if not files:
        raise AssertionError(
            f"no .desktop under {DESKTOP_DIR}/share/applications (run `nix build .#desktop`)"
        )
    path = files[0]
    # .desktop files are not valid INI (bare keys, no section); give them one.
    parser = ConfigParser(delimiters=("=",), strict=False, interpolation=None)
    parser.optionxform = str
    parser.read_string("[Desktop Entry]\n" + path.read_text(encoding="utf-8"))
    return parser, path


class DesktopEntryTest(unittest.TestCase):
    def test_entry_exists(self) -> None:
        _read_desktop()

    def test_is_distinct_from_plain_photocraft(self) -> None:
        # The whole point: a second entry, not a replacement for the first.
        parser, path = _read_desktop()
        entry = parser["Desktop Entry"]
        self.assertNotEqual(
            entry.get("Name"), "PhotoCraft",
            "must not reuse the plain PhotoCraft name — that entry stays plain",
        )
        self.assertIn("OpenFill", entry.get("Name", ""))

    def test_launches_the_working_copy_not_the_frozen_snapshot(self) -> None:
        # The repo's workflow is patching OpenFill/openfill-photocraft-<ver> and
        # running that copy (path.md:10). launcher.sh is what names the working
        # copy (it exports OPENFILL_SRC from its own location), so the entry has
        # to go through it; the bare wrapper would run the store snapshot and
        # every patch would silently fail to apply.
        parser, _ = _read_desktop()
        entry = parser["Desktop Entry"]
        exec_line = entry.get("Exec", "")
        self.assertIn("launcher.sh", exec_line,
                      "the entry must go through launcher.sh, which selects the working copy")
        self.assertIn("%F", exec_line, "must accept dropped files")

    def test_groups_with_photocraft_windows(self) -> None:
        # Same application, two launch modes: sharing the WM class keeps DMS
        # grouping them together rather than showing an ungrouped icon.
        parser, _ = _read_desktop()
        entry = parser["Desktop Entry"]
        self.assertEqual(entry.get("StartupWMClass"), "ai.storyteller.photocraft")
        self.assertIn("Graphics", entry.get("Categories", ""))

    def test_type_is_application(self) -> None:
        parser, _ = _read_desktop()
        self.assertEqual(parser["Desktop Entry"].get("Type"), "Application")


if __name__ == "__main__":
    unittest.main()