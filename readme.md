# PhotoCraft OpenFill Setup

This repository holds three independent agent instructions for a portable, self-contained PhotoCraft + OpenFill bundle on Windows, Linux, and macOS. `setup.md` is the installer; `path.md` adds the optional Reference layer; `rufix.md` fixes copy/paste in the prompt with a non-Latin keyboard layout.

## Clone

```
git clone https://github.com/wdmcourses/photocraft-openfill-setup . && rm -rf .git readme.md
```

## Files

- **`setup.md`** — installs the portable bundle from scratch into an empty folder. This is all most users need.
- **`path.md`** — optional: patches an existing OpenFill package to add the Reference layer select. It changes exactly eight files and keeps a backup for rollback.
- **`rufix.md`** — optional: patches the OpenFill prompt so Ctrl+C/V work with a Russian or other non-Latin layout.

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
