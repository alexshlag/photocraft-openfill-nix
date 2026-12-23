{
  description = "PhotoCraft with OpenFill — python3.14 runtime and the openfill-photocraft launcher";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs }:
    let
      lib = nixpkgs.lib;

      systems = [ "x86_64-linux" "aarch64-linux" ];
      forAllSystems = f: lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});

      # The interpreter: exactly Pillow (the pixel pipeline in openfill_photocraft/bridge.py)
      # and tkinter (the panel, bar and Reference select). The openfill/ core imports neither,
      # and gi/GTK is not needed — openfill/ui_expand.py guards that import and falls back to
      # Gtk = None, which is all the companion uses (the margin maths).
      mkPython = pkgs: pkgs.python314.withPackages (ps: [ ps.pillow ps.tkinter ]);

      # Only the source the wrapper needs. .scratch/.superpowers are working notes and
      # qt-panel a frozen experiment; the remaining entries guard against retired trees
      # (the private python/ runtime, a pre-patch .BACKUP copy) reappearing.
      # Excluded here rather than left to git: a local `nix build` evaluates the working tree,
      # where a git+file:// input would not carry them, and the two must not differ.
      excludedDirs = [
        "python" ".git" "__pycache__" ".scratch" ".superpowers" "qt-panel"
        "openfill-photocraft-0.2.7.BACKUP" ".pytest_cache" ".venv" "result"
      ];
      mkSrc = pkgs: pkgs.lib.cleanSourceWith {
        src = ./.;
        filter = path: type:
          let n = baseNameOf path;
          in (type != "directory" || !lib.elem n excludedDirs)
             && !(type == "regular" && lib.hasSuffix ".pyc" n);
      };

      # The package directory inside the source tree.
      packageDir = "OpenFill/openfill-photocraft-0.2.7";

      # Where this repo lives on the machine, for the desktop entry's Exec line.
      # It cannot be derived: when the flake is consumed as a git+file input the
      # build sees a store snapshot, not this checkout, and a launcher.sh taken
      # from that snapshot would point OPENFILL_SRC back at the frozen copy —
      # defeating the whole point. Same absolute path the hand-written entry used.
      repoRoot = "/home/andrew/projects/photocraft-openfill-setup-main";
      launcherSh = "${repoRoot}/launcher.sh";

      mkWrapper = pkgs:
        let
          src = mkSrc pkgs;
          python = mkPython pkgs;
        in
        pkgs.writeShellScriptBin "openfill-photocraft" ''
          # Start PhotoCraft through the OpenFill companion: the control channel plus
          # the OpenFill panel, on the python3.14 this flake builds.
          #
          # No SSL_CERT_FILE here on purpose. The retired private runtime had
          # ssl.get_default_verify_paths().cafile == None, so every TLS download failed
          # and needed the system bundle exported by hand. A nix build carries a correct
          # CA bundle (verified: HTTPS 200 to huggingface.co with the variable unset),
          # so exporting one would only hide a real CA regression.
          # PYTHONPATH: prefer a working copy the caller names (OPENFILL_SRC),
          # else the frozen snapshot in this derivation's source. launcher.sh sets
          # it, because the repo's workflow is "patch OpenFill/openfill-photocraft-
          # <ver> and run that copy" — a bare snapshot would silently drop every
          # patch. Anyone running the wrapper on its own gets the store copy.
          export PYTHONPATH="''${OPENFILL_SRC:-${src}/${packageDir}}''${PYTHONPATH:+:$PYTHONPATH}"
          export PYTHONNOUSERSITE=1

          # The system PhotoCraft: the home-manager per-user profile first, PATH as fallback.
          # $(id -un) rather than a fixed name: /etc/profiles is world-readable, so a
          # hardcoded user would hand another account on this machine someone else's build.
          PC="/etc/profiles/per-user/$(id -un)/bin/photocraft"
          [ -x "$PC" ] || PC="$(command -v photocraft 2>/dev/null)"
          [ -n "$PC" ] && export PHOTOCRAFT_BIN="$PC"

          exec "${python}/bin/python3" -s -m openfill_photocraft "$@"
        '';
    in
    {
      packages = forAllSystems (pkgs: {
        default = mkWrapper pkgs;

        # A second launcher entry, deliberately NOT named "PhotoCraft": the plain
        # entry from nixpkgs must keep starting plain PhotoCraft. Package
        # share/applications is picked up by the launcher, which is where the
        # nixpkgs photocraft entry already shows up from.
        desktop = pkgs.makeDesktopItem {
          name = "photocraft-openfill";
          desktopName = "OpenFill + PhotoCraft";
          comment = "PhotoCraft with the OpenFill companion: control channel, panel, ComfyUI bridge, model downloads";
          # Through launcher.sh, not the bare wrapper: launcher.sh knows its own
          # location and exports OPENFILL_SRC at the working copy, so a patch
          # under OpenFill/ is live the next time the icon is clicked. The bare
          # wrapper would run this derivation's frozen source snapshot instead.
          exec = "${ launcherSh } %F";
          icon = "ai.storyteller.photocraft";
          # Same application, two launch modes: sharing the WM class keeps the
          # compositor grouping their windows instead of showing a stray icon.
          startupWMClass = "ai.storyteller.photocraft";
          categories = [ "Graphics" ];
          type = "Application";
          mimeTypes = [
            "application/x-photocraft" "image/x-paintnet" "image/openraster"
            "image/x-krita" "image/vnd.adobe.photoshop" "image/x-psd"
            "image/x-psb" "image/png" "image/jpeg" "image/tiff" "image/webp"
            "image/gif" "image/bmp" "image/x-tga" "image/x-icon"
            "image/vnd.microsoft.icon" "image/x-portable-bitmap"
            "image/x-portable-graymap" "image/x-portable-pixmap"
            "image/x-portable-anymap" "image/x-exr" "image/avif"
          ];
        };
      });

      # Development: the same interpreter, but PYTHONPATH on the working copy so an
      # edit under OpenFill/ applies without a rebuild. The test suites already put
      # the package on sys.path themselves; this is for manual runs.
      devShells = forAllSystems (pkgs: {
        default = pkgs.mkShell {
          packages = [ (mkPython pkgs) ];

          # The working copy when there is one, the flake snapshot otherwise.
          # git rev-parse runs in the user's cwd, so `nix develop` from anywhere
          # else would otherwise hand out a PYTHONPATH into an unrelated repo.
          shellHook =
            let
              root = "\$(git rev-parse --show-toplevel 2>/dev/null || echo '${self}')";
            in
            ''
              export PYTHONNOUSERSITE=1
              if [ -d "${root}/${packageDir}" ]; then
                export PYTHONPATH="${root}/${packageDir}''${PYTHONPATH:+:$PYTHONPATH}"
                echo "openfill devShell: $(${mkPython pkgs}/bin/python3 -V) on the working copy ${root}"
              else
                export PYTHONPATH="${self}/${packageDir}''${PYTHONPATH:+:$PYTHONPATH}"
                echo "openfill devShell: $(${mkPython pkgs}/bin/python3 -V) on the flake snapshot (no working copy at ${root})"
              fi
            '';
        };
      });
    };
}