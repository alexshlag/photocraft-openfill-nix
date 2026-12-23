# setup.md — portable PhotoCraft + OpenFill (Windows, Linux, macOS)

`ROOT` is the folder that contains this file. Build everything inside `ROOT`; create no app
data outside it. The optional Linux `.desktop` shortcut is the only external file (section 5).
Do not download ComfyUI or models, and do not launch the app at the end.

The result is one self-contained folder: PhotoCraft, OpenFill, a private CPython 3.12 with
Pillow and Tk, a private profile, and a pinnable launcher. No system Python, no system
packages, no app data in the real APPDATA / XDG directories / Library.

## 1. Platform

Match the OS and architecture to one row:

| OS | arch | Python triple | PhotoCraft asset |
|---|---|---|---|
| Windows | x64 | `x86_64-pc-windows-msvc` | `*-windows-x64-portable.zip` |
| Windows | arm64 | `aarch64-pc-windows-msvc` | `*-windows-arm64-portable.zip` |
| Linux | x86_64 | `x86_64-unknown-linux-gnu` | `*-linux-x86_64.AppImage` |
| Linux | aarch64 | `aarch64-unknown-linux-gnu` | `*-linux-aarch64.AppImage` |
| macOS | Intel | `x86_64-apple-darwin` | `*-macos-universal.dmg` |
| macOS | Apple Silicon | `aarch64-apple-darwin` | `*-macos-universal.dmg` |

On Linux use the glibc build. If the machine does not match any row, stop and report.

## 2. PhotoCraft

Download the newest release asset for this row from
`https://github.com/storytold/photocraft/releases/latest` into `ROOT/PhotoCraft/`.

- **Windows:** unzip it; `PhotoCraft/photocraft.exe` must exist. Delete the zip.
- **Linux:** `chmod +x` the AppImage, then extract it without FUSE:
  `cd ROOT/PhotoCraft && ./*.AppImage --appimage-extract`.
  The editor is `PhotoCraft/squashfs-root/AppRun`. Delete the AppImage. If
  `squashfs-root/*.png` or `squashfs-root/.DirIcon` exists, copy it to
  `PhotoCraft/icon.png`.
- **macOS:** `mkdir -p ROOT/profile/Temp/dmg`, mount the DMG read-only there
  (`hdiutil attach -nobrowse -readonly -mountpoint ...`), copy `PhotoCraft.app` into
  `ROOT/PhotoCraft/`, detach, then run
  `xattr -dr com.apple.quarantine ROOT/PhotoCraft/PhotoCraft.app`. Delete the DMG.

## 3. OpenFill

From `https://github.com/beckettharriman/openfill/releases` take the newest release whose tag
starts with `photocraft-v`; its asset is `openfill-photocraft-<ver>.zip`. Extract it into
`ROOT/OpenFill/` and keep the versioned folder (`openfill-photocraft-<ver>/`). Do not run its
install scripts: the companion adds its PhotoCraft menu when it starts.

## 4. Private Python

> **On NixOS, skip this section and §5.** The repo is a flake: `flake.nix` builds the
> interpreter (CPython 3.14 with Pillow and Tk) and the `openfill-photocraft` launcher,
> and there is no private `ROOT/python/` tree and no `SSL_CERT_FILE` workaround to apply.
> See the NixOS section of `readme.md`. What follows is the non-Nix path.

Download the newest CPython **3.12** `install_only` archive for this row from
`https://github.com/astral-sh/python-build-standalone/releases/latest`:
asset `cpython-3.12.*-<Python triple>-install_only.tar.gz` (never `freethreaded`). If 3.12 is
absent, use 3.13. Extract it into `ROOT`; the archive creates `ROOT/python/`.

- Windows interpreter: `ROOT\python\python.exe`
- Linux/macOS interpreter: `ROOT/python/bin/python3`

Install Pillow into it, with no user site and no pip cache:

- **Windows:** in one shell: `set "PYTHONNOUSERSITE=1"` and then
  `ROOT\python\python.exe -m pip install --no-cache-dir --disable-pip-version-check pillow`
- **Linux/macOS:**
  `PYTHONNOUSERSITE=1 ROOT/python/bin/python3 -m pip install --no-cache-dir --disable-pip-version-check pillow`

Check it: `... -c "import tkinter, PIL; print('python ok')"`. If Tk is missing, stop and
report: the panel and the Reference select need it.

## 5. Launchers

Every launcher sets these variables to absolute paths inside `ROOT`:

- `PHOTOCRAFT_BIN`
  - Windows: `ROOT/PhotoCraft/photocraft.exe`
  - Linux: `ROOT/PhotoCraft/squashfs-root/AppRun`
  - macOS: the executable inside `ROOT/PhotoCraft/PhotoCraft.app/Contents/MacOS` (use its
    real name; current builds use `PhotoCraft`)
- `PYTHONPATH=ROOT/OpenFill/openfill-photocraft-<ver>`
- `PYTHONNOUSERSITE=1`
- Profile redirection:
  - **Windows:** `APPDATA=ROOT/profile/AppData/Roaming`,
    `LOCALAPPDATA=ROOT/profile/AppData/Local`, `TEMP=TMP=ROOT/profile/Temp`
  - **Linux:** `HOME=ROOT/profile/home`, `XDG_CONFIG_HOME=ROOT/profile/config`,
    `XDG_DATA_HOME=ROOT/profile/data`, `XDG_CACHE_HOME=ROOT/profile/cache`,
    `XDG_RUNTIME_DIR=ROOT/profile/run` (mode 700), `TMPDIR=ROOT/profile/tmp`
  - **macOS:** `HOME=ROOT/profile/home`, `CFFIXED_USER_HOME=ROOT/profile/home`, the same
    `XDG_*`, `TMPDIR`

Create the profile directories before starting.

Also create the OpenFill settings file before starting:
`<profile>/openfill/config.json` containing `{"request_timeout": 86400}`
(create the folder if missing; if the file exists, add only that key and keep the rest;
OpenFill fills in the remaining settings).

- Windows: `ROOT/profile/AppData/Roaming/OpenFill for PhotoCraft/openfill/config.json`
- Linux: `ROOT/profile/config/openfill-photocraft/openfill/config.json`
- macOS: `ROOT/profile/home/Library/Application Support/OpenFill for PhotoCraft/openfill/config.json`

Run the companion:

- **Windows:** `ROOT\python\pythonw.exe -s -m openfill_photocraft`
- **Linux/macOS:** `ROOT/python/bin/python3 -s -m openfill_photocraft`

### Windows

Write `launcher.cmd` using `%~dp0` (so the folder can move) and the variables above. Create
`PhotoCraft.lnk` with target `launcher.cmd`, working directory `ROOT`, icon
`PhotoCraft\photocraft.exe,0` (PowerShell `WScript.Shell`).

### Linux

Write `launcher.sh` with `DIR=$(cd "$(dirname "$0")" && pwd)` and `exec` the private Python;
`chmod +x` it. Write `PhotoCraft.desktop`:

```
[Desktop Entry]
Type=Application
Name=PhotoCraft
Exec="<abs>/launcher.sh"
Path=<abs>
Icon=<abs>/PhotoCraft/icon.png
Terminal=false
Categories=Graphics;
```

Use `Icon=applications-graphics` when no icon was extracted. For pinning, copy the `.desktop`
to `~/.local/share/applications/` (a shortcut only) and pin it from the app menu. It holds
absolute paths; recreate it if the folder moves.

### macOS

Write executable `PhotoCraft.command` that sets the same environment and `exec`s the private
Python. For the Dock, create `PhotoCraft.app`:

- `Contents/Info.plist` with `CFBundleExecutable=PhotoCraft`,
  `CFBundleIdentifier=local.openfill.photocraft`,
  `CFBundleName=PhotoCraft`, `CFBundlePackageType=APPL`,
  `CFBundleVersion=1.0`; if you copied an `.icns` from
  `ROOT/PhotoCraft/PhotoCraft.app/Contents/Resources` to `Contents/Resources/AppIcon.icns`,
  also set `CFBundleIconFile=AppIcon`.
- `Contents/MacOS/PhotoCraft` (executable) runs
  `exec "$(cd "$(dirname "$0")/../../.." && pwd)/PhotoCraft.command"`.
- `xattr -dr com.apple.quarantine` on the wrapper.

## 6. Verify

- The private Python imports `tkinter` and `PIL`.
- Expanding the launcher variables keeps every path inside `ROOT`.
- The shortcut / `.desktop` / `.app` target exists and points at the launcher.
- No file was created outside `ROOT` (the optional Linux `.desktop` copy is the only shortcut).

Do not start the app.

## Report

OS and architecture, PhotoCraft and OpenFill versions, Python version, folder layout, launcher
path, the exact start command, and how to pin (taskbar / app menu / Dock).

## Expected layout

```
ROOT/
  PhotoCraft/                    editor (exe / squashfs-root/AppRun / PhotoCraft.app)
  OpenFill/
    openfill-photocraft-<ver>/
  python/                        private CPython 3.12 + Pillow + Tk
  profile/                       APPDATA / XDG / Library / temp
  launcher.cmd                   Windows
  PhotoCraft.lnk                 Windows
  launcher.sh                    Linux
  PhotoCraft.desktop             Linux
  PhotoCraft.command             macOS
  PhotoCraft.app                 macOS (Dock)
```

## Fixes applied (this install)

### 2026-12-15 — model downloads failed: CERTIFICATE_VERIFY_FAILED

**Symptom:** every model download (FLUX.2 [klein], LaMa) aborted after a second with
"Could not reach huggingface.co: [SSL: CERTIFICATE_VERIFY_FAILED] unable to get local issuer certificate".

**Root cause:** the private Python (`python/`, a relocated Nixpkgs tree) has `cafile=None` and its
OpenSSL looks for `/etc/ssl/cert.pem` (absent on NixOS) and hashed links in `/etc/ssl/certs`
(only `ca-bundle.crt` / `ca-certificates.crt` live there). Every TLS connection from the task
worker therefore failed; the network itself was fine (system curl → 200).

**Fix:** `launcher.sh` exports `SSL_CERT_FILE=/etc/ssl/certs/ca-bundle.crt` (unless already set).
The companion and the task worker inherit it via `os.environ`. No OpenFill code changed.

> **Superseded on NixOS.** `launcher.sh` no longer does this: the flake runs Nixpkgs Python,
> whose OpenSSL is patched to the real NixOS CA path (see "Why this happens" below), so the
> variable is not needed and exporting it would only hide a genuine CA regression. The note
> stays as the record of why the private tree failed.

**Verified:** OpenFill's own `download_file()` against the real FLUX.2-klein URL — without the var:
fails in 0.1 s; with it: ~11 MB/s streamed. A restart of PhotoCraft via the launcher is required
for a running instance to pick this up.

**Why this happens on NixOS (verified 2026-12-15):** NixOS deliberately has no FHS-style
`/etc/ssl/cert.pem`; the CA bundles live at `/etc/ssl/certs/ca-bundle.crt` /
`ca-certificates.crt`. Stock Nixpkgs Python (3.14 + OpenSSL 3.5.9 here) is *patched* so its
default cafile points at the real NixOS path and works out of the box; the private Python 3.12
tree was built without that patch (`cafile=None`, default `/etc/ssl/cert.pem`) — hence the failure.
ComfyUI's python-build-standalone base has the same weakness, but OpenFill's supervisor inherits
the environment, so this launcher fix covers ComfyUI too (its venv also carries certifi+requests).
Rule of thumb: any non-Nix binary that assumes the Debian-style default must be given
`SSL_CERT_FILE`, or be built with Nix so its defaults are patched.

**System-level fix (permanent, NixOS config, 2026-12-15):** the `launcher.sh` export only covers
processes started through the launcher. To also cover ComfyUI — or any other non-Nix program —
launched directly from the user session, `SSL_CERT_FILE` was added to `environment.sessionVariables`
in the NixOS config (`~/.config/nixos/system.nix`):

```nix
environment.sessionVariables = {
  SSL_CERT_FILE = "/etc/ssl/certs/ca-bundle.crt";
};
```

- **Scope:** set via PAM at login, so every new login session (terminal *and* graphical) inherits it —
  this is what makes a standalone ComfyUI run work without per-launch wiring.
- **Caveats:** applies only after re-login (existing sessions don't pick it up); does *not* reach
  systemd services (those need their own `Environment=` in the unit). The Nix-packaged ComfyUI
  (`comfyui` / `systemctl --user start comfyui`) needs none of this — its python314 is patched.
- **Verified:** `nix eval …config.environment.sessionVariables` merges cleanly with the existing
  `CUDA_VISIBLE_DEVICES` (from `nvidia.nix`); red→green on the failing standalone Python —
  without the var: `FAIL`, with it: `OK 200`. Requires a `nixos-rebuild switch` to take effect.
