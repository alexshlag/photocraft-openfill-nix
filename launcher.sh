#!/bin/sh
# PhotoCraft with OpenFill — starts the system PhotoCraft through the OpenFill companion
# (control channel + OpenFill panel), using the private Python from this folder.
#
# Deviation from setup.md: no HOME/XDG redirection — the system PhotoCraft keeps its real
# settings (~/.config/photocraft) and OpenFill uses its documented profile
# (~/.config/openfill-photocraft). The OpenFill package and the Python runtime stay in ROOT.
DIR=$(cd "$(dirname "$0")" && pwd)

# The system PhotoCraft: stable home-manager per-user profile path, with a PATH fallback.
PC="/etc/profiles/per-user/andrew/bin/photocraft"
[ -x "$PC" ] || PC="$(command -v photocraft 2>/dev/null)"
[ -n "$PC" ] && export PHOTOCRAFT_BIN="$PC"

export PYTHONPATH="$DIR/OpenFill/openfill-photocraft-0.2.7"
export PYTHONNOUSERSITE=1

# The private Python is a relocated Nixpkgs tree: its OpenSSL finds no default CA
# bundle on NixOS (/etc/ssl/cert.pem does not exist, /etc/ssl/certs has no hashed
# links), so every TLS download from the task worker (Hugging Face, GitHub, Civitai)
# failed with CERTIFICATE_VERIFY_FAILED. Point OpenSSL at the system CA bundle;
# the companion and the task worker inherit this via os.environ.
if [ -z "${SSL_CERT_FILE:-}" ] && [ -r /etc/ssl/certs/ca-bundle.crt ]; then
    export SSL_CERT_FILE=/etc/ssl/certs/ca-bundle.crt
fi

exec "$DIR/python/bin/python3" -s -m openfill_photocraft "$@"