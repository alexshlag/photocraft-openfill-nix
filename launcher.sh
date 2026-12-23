#!/bin/sh
# PhotoCraft with OpenFill — start the system PhotoCraft through the OpenFill
# companion (control channel + OpenFill panel).
#
# This is now a thin shim. The runtime moved into flake.nix: it builds python3.14
# with Pillow and Tk and the `openfill-photocraft` wrapper, which sets PYTHONPATH
# and picks PHOTOCRAFT_BIN itself.
#
# What this file used to do and no longer needs to:
#   - point PYTHONPATH at OpenFill/ by hand        (the wrapper does it)
#   - run the private CPython under ./python/      (retired; that tree carried no
#                                                   CA bundle, which is why the
#                                                   SSL_CERT_FILE export below
#                                                   existed at all — a nix build
#                                                   has a correct one)
#   - resolve PHOTOCRAFT_BIN                       (the wrapper does it)
#
# The file stays because the flake's "OpenFill + PhotoCraft" desktop entry
# invokes it by absolute path (flake.nix: repoRoot).
DIR=$(cd "$(dirname "$0")" && pwd)

# Run the package in THIS checkout, not the frozen snapshot the flake built.
# The repo's whole workflow is patching OpenFill/openfill-photocraft-<ver> and
# running that copy; without this the edit would never be seen.
# The bare `openfill-photocraft` binary still defaults to the store copy.
export OPENFILL_SRC="${OPENFILL_SRC:-$DIR/OpenFill/openfill-photocraft-0.2.7}"

BIN="$(command -v openfill-photocraft 2>/dev/null)"
[ -n "$BIN" ] || BIN="/etc/profiles/per-user/$(id -un)/bin/openfill-photocraft"
if [ ! -x "$BIN" ]; then
    echo "openfill-photocraft not found." >&2
    echo "Build the flake or rebuild the system:  nh os switch" >&2
    exit 1
fi

exec "$BIN" "$@"