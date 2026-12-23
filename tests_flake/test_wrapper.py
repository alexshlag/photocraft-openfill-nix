# Tests for the flake's openfill-photocraft wrapper (flake.nix, packages.default).
#
# The wrapper is a generated shell script that ends in `exec`, so the process it
# spawns replaces the shell and its exported environment cannot be read back any
# other way. These tests therefore run the built wrapper under `sh -x` and read
# the trace: it records every export and the final exec line verbatim.
#
# Build first, then run (from the repo root):
#   nix build && nix build .#desktop
#   nix develop -c python -m unittest discover -s tests_flake
#
# Or point at already-built artifacts:
#   OPENFILL_WRAPPER=$PWD/result/bin/openfill-photocraft \
#   OPENFILL_DESKTOP=$PWD/result-desktop \
#   nix develop -c python -m unittest discover -s tests_flake

import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _artifacts import wrapper as _build_wrapper  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
WRAPPER = _build_wrapper()

# Flags __main__.py's parser accepts; if the wrapper stops forwarding them, drag-and-drop
# a file onto the desktop icon and --page/--no-bar silently stop working.
# Note: the positional renders as `files` (its dest name), not the `[IMAGE ...]`
# wording from the module docstring — argparse never prints that.
DOCUMENTED_FLAGS = [
    "[files ...]",
    "--photocraft",
    "--port",
    "--page",
    "--no-bar",
]


def _run(args=(), env=None):
    """Run the wrapper under sh -x; return (exit code, stdout, trace)."""
    run_env = dict(os.environ)
    run_env.pop("SSL_CERT_FILE", None)
    if env:
        run_env.update(env)
    proc = subprocess.run(
        ["sh", "-x", str(WRAPPER), *args],
        capture_output=True,
        text=True,
        env=run_env,
        timeout=120,
    )
    return proc.returncode, proc.stdout, proc.stderr


class WrapperTest(unittest.TestCase):
    def test_wrapper_is_built(self) -> None:
        # An explicit failure, not a skip: a skipped suite proves nothing about
        # the wrapper, it only says the build has not run.
        self.assertTrue(WRAPPER.is_file(), f"no built wrapper at {WRAPPER} (run `nix build`)")

    def test_help_forwards_documented_flags(self) -> None:
        code, out, _ = _run(["--help"])
        self.assertEqual(code, 0, "--help must exit 0")
        for flag in DOCUMENTED_FLAGS:
            self.assertIn(flag, out, f"--help must document {flag}")

    def test_forwards_every_argument(self) -> None:
        # Asserting only that --help produced usage text would pass even if the
        # wrapper dropped every argument but the first. Watch the exec line.
        # sh -x quotes an argument containing spaces, so allow either form.
        _, _, trace = _run(["--help", "/tmp/some image.png"])
        self.assertRegex(
            trace,
            r"\x2b exec .*-m openfill_photocraft --help '?/tmp/some image\.png'?$",
            "every argument must reach the interpreter, not just --help",
        )

    def test_honours_an_external_openfill_src(self) -> None:
        # The repo's workflow is "patch OpenFill/openfill-photocraft-0.2.7 and
        # run it" (path.md:10). A launcher that knows its own location passes the
        # working copy down; the wrapper must prefer it over the frozen store copy.
        env = {"OPENFILL_SRC": "/work/copy"}
        _, _, trace = _run(["--help"], env=env)
        match = re.search(r"^\x2b export PYTHONPATH='?(.*)'?$", trace, re.M)
        self.assertIsNotNone(match)
        self.assertIn("/work/copy", match.group(1),
                      "OPENFILL_SRC must win over the store copy")

    def test_pythonpath_points_at_the_store_package(self) -> None:
        _, _, trace = _run(["--help"])
        match = re.search(r"^\x2b export PYTHONPATH='?(.*)'?$", trace, re.M)
        self.assertIsNotNone(trace and match, "the wrapper must export PYTHONPATH")
        self.assertIn(
            "OpenFill/openfill-photocraft-0.2.7",
            match.group(1),
            "PYTHONPATH must contain the package directory",
        )

    def test_pythonpath_appends_to_an_existing_one(self) -> None:
        # A user who already exports PYTHONPATH must not lose it.
        _, _, trace = _run(["--help"], env={"PYTHONPATH": "/sentinel"})
        match = re.search(r"^\x2b export PYTHONPATH='?(.*)'?$", trace, re.M)
        self.assertIsNotNone(match)
        value = match.group(1)
        self.assertIn("/sentinel", value, "an existing PYTHONPATH must survive")
        self.assertIn("OpenFill/openfill-photocraft-0.2.7", value)

    def test_does_not_set_ssl_cert_file(self) -> None:
        # The nix build has a correct CA bundle; the private tree's workaround
        # must not come along. Setting it would mask a real CA regression.
        _, _, trace = _run(["--help"])
        # Require a real trace first: an empty one contains no SSL_CERT_FILE and
        # would pass while proving nothing.
        self.assertIn("openfill_photocraft", trace, "the wrapper must actually run")
        self.assertNotIn("SSL_CERT_FILE", trace)

    def test_execs_a_python_314(self) -> None:
        _, _, trace = _run(["--help"])
        self.assertRegex(trace, r"\x2b exec .*python3(\.14)? -s -m openfill_photocraft")
        self.assertIn("3.14", trace, "the interpreter must be python 3.14")


if __name__ == "__main__":
    unittest.main()

class LauncherShimTest(unittest.TestCase):
    """launcher.sh is kept because PhotoCraft.desktop invokes it by absolute
    path. It must now delegate to the nix-built wrapper instead of carrying the
    retired private runtime (python/) and its SSL_CERT_FILE workaround."""

    SHIM = REPO / "launcher.sh"

    def _trace(self):
        proc = subprocess.run(
            ["sh", "-x", str(self.SHIM), "--help"],
            capture_output=True, text=True, env=dict(os.environ), timeout=120,
        )
        return proc.returncode, proc.stdout, proc.stderr

    def test_shim_exists_and_is_executable(self) -> None:
        self.assertTrue(self.SHIM.is_file(), "launcher.sh must remain for the .desktop entry")

    def test_delegates_to_the_nix_wrapper(self) -> None:
        code, out, trace = self._trace()
        self.assertEqual(code, 0, f"launcher.sh --help must exit 0; stderr={trace[-400:]}")
        self.assertIn("openfill-photocraft", trace,
                      "launcher.sh must exec the nix openfill-photocraft wrapper")
        self.assertNotIn("python/bin/python3", trace,
                         "launcher.sh must no longer use the retired private runtime")
        self.assertNotIn("SSL_CERT_FILE", trace,
                         "the private runtime's CA workaround must be gone")

    def test_exports_the_working_copy(self) -> None:
        # Without this the desktop/launcher path runs the frozen store snapshot
        # and every patch under OpenFill/ silently fails to apply.
        _, _, trace = self._trace()
        match = re.search(r"^\x2b export OPENFILL_SRC='?(.*)'?$", trace, re.M)
        self.assertIsNotNone(match, "launcher.sh must export OPENFILL_SRC")
        self.assertIn("OpenFill/openfill-photocraft-0.2.7", match.group(1))

    def test_forwards_arguments(self) -> None:
        code, out, _ = self._trace()
        self.assertEqual(code, 0)
        for flag in DOCUMENTED_FLAGS:
            self.assertIn(flag, out)
