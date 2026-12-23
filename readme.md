# PhotoCraft OpenFill Setup

This repository holds three independent agent instructions for a portable, self-contained PhotoCraft + OpenFill bundle on Windows, Linux, and macOS. `setup.md` is the installer; `path.md` adds the optional Reference layer; `rufix.md` fixes copy/paste in the prompt with a non-Latin keyboard layout.

On NixOS there is a shorter path that needs no private Python — see [NixOS](#nixos) below.

## NixOS

The repo is a flake. It builds the runtime the app needs — CPython 3.14 with Pillow and Tk — and a launcher for it.

```sh
nix run .#            # start PhotoCraft with OpenFill right now
nix develop           # a shell with that interpreter, for the test suites
```

To install it into your home profile, add the repo as a flake input and put the package in `home.packages`:

```nix
photocraft-openfill = {
  url = "git+file:///path/to/this/repo";
  inputs.nixpkgs.follows = "nixpkgs";
};
# …
inputs.photocraft-openfill.packages.${pkgs.stdenv.hostPlatform.system}.default  # the launcher
inputs.photocraft-openfill.packages.${pkgs.stdenv.hostPlatform.system}.desktop  # "OpenFill + PhotoCraft" entry
```

Two launchers, deliberately:

- **`openfill-photocraft`** — runs the package copy baked into the flake build. Reproducible, and independent of where this repo sits.
- **`launcher.sh`** — runs the package **in this checkout**, by exporting `OPENFILL_SRC` at its own location. Use this one (or the `OpenFill + PhotoCraft` desktop entry, which calls it) when you are editing anything under `OpenFill/openfill-photocraft-0.2.7/`: `path.md` treats that copy as the thing to patch, and a frozen snapshot would silently ignore every edit.

Tests:

```sh
for d in tests_flake tests_local tests_paste tests_reference; do
  nix develop -c python -s -m unittest discover -s $d
done
```

The suites build the flake themselves, so there is nothing to compile by hand first.

## Clone

```
git clone https://github.com/wdmcourses/photocraft-openfill-setup . && rm -rf .git readme.md
```

## Files

- **`setup.md`** — installs the portable bundle from scratch into an empty folder. This is all most users need on Windows, Linux or macOS **without** Nix; on NixOS prefer the flake above.
- **`path.md`** — optional: patches an existing OpenFill package to add the Reference layer select. It changes exactly eight files and keeps a backup for rollback.
- **`rufix.md`** — optional: patches the OpenFill prompt so Ctrl+C/V work with a Russian or other non-Latin layout.
- **`flake.nix`** — NixOS: the CPython 3.14 runtime, the `openfill-photocraft` launcher and its desktop entry.

## Usage

For the portable app alone, put `setup.md` in the empty target folder and mention it:

```text
@setup.md
```

Only if you also want the Reference layer, place `path.md` in the portable folder next to `OpenFill/` after setup and mention it:

```text
@path.md
```

Only if the prompt ignores Ctrl+C/V under a Russian or other non-Latin layout, place `rufix.md` in the portable folder next to `OpenFill/` after setup and mention it:

```text
@rufix.md
```
