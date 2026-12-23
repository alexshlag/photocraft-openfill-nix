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
# The file stays because PhotoCraft.desktop invokes it by absolute path.
DIR=$(cd "$(dirname "$0")" && pwd)

BIN="$(command -v openfill-photocraft 2>/dev/null)"
[ -n "$BIN" ] || BIN="/etc/profiles/per-user/andrew/bin/openfill-photocraft"
if [ ! -x "$BIN" ]; then
    echo "openfill-photocraft not found." >&2
    echo "Build the flake or rebuild the system:  nh os switch" >&2
    exit 1
fi

exec "$BIN" "$@"