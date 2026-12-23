"""Build the flake's packages on demand for tests_flake.

The tests used to read `result` / `result-desktop`, symlinks a human refreshes by
hand — so the suite could pass against a build of an older flake.nix and report
green for code that is no longer there. Building here removes that class of
problem instead of merely detecting it. `nix build` is cached, so a warm run
costs about a second.
"""

import functools
import os
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# An explicit override still wins, for running against a specific derivation.
_OVERRIDES = {"default": "OPENFILL_WRAPPER", "desktop": "OPENFILL_DESKTOP"}


@functools.lru_cache(maxsize=None)
def package(attr: str) -> Path:
    """Store path of `.#<attr>`, built if necessary."""
    override = os.environ.get(_OVERRIDES.get(attr, ""))
    if override:
        return Path(override)
    proc = subprocess.run(
        ["nix", "build", "--no-link", "--print-out-paths", f".#{attr}"],
        cwd=REPO, capture_output=True, text=True, timeout=1800,
    )
    if proc.returncode != 0:
        raise AssertionError(f"`nix build .#{attr}` failed:\n{proc.stderr[-800:]}")
    return Path(proc.stdout.strip())


def wrapper() -> Path:
    return package("default") / "bin" / "openfill-photocraft"


def desktop_dir() -> Path:
    return package("desktop")