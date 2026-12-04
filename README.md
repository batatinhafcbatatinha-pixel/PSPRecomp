# PSPRecomp

**Download:** [Windows](https://github.com/batatinhafcbatatinha-pixel/PSPRecomp/releases/latest/download/PSPRecomp-windows.zip) (source + `Launcher.exe`: unzip, open `Launcher.exe`) · [Linux](https://github.com/batatinhafcbatatinha-pixel/PSPRecomp/releases/latest/download/PSPRecomp-linux.zip) · [macOS](https://github.com/batatinhafcbatatinha-pixel/PSPRecomp/releases/latest/download/PSPRecomp-macos.zip) (source only; build as [docs/LINUX_MACOS.md](docs/LINUX_MACOS.md) says).

This fork adds a launcher and a generic PSP build path to the
[upstream project](https://github.com/jessicanataliagta/PSPRecomp). It works from files extracted from your own disc;
no disc images, executables, game data or generated code are included.

## Build from your disc

Windows 10/11 x64. Allow about 15 GB of free space and 30-90 minutes for the first build.

1. Clone with submodules or download and unpack the repository.
2. Run `Launcher.cmd`; it downloads `Launcher.exe` the first time.
3. Choose your PSP disc image and confirm **Install**. The launcher checks and copies the files, decrypts and translates
   the executable on your PC, fetches FFmpeg and builds the generic host.
4. Select **PLAY** when the build finishes.

The generic path is not a compatibility guarantee: some titles may not work, and executable overlays stored in separate
disc files are not translated by this path.

## What changed from upstream

- Generic launcher build using the reusable PSP host in `host/` and `profiles/generic/`
- Generic translate, compile and play steps in `tools/pspport/`
- Recompiler analysis seeds for stripped executables and code-generation fixes
- Runtime diagnostics, controller support, renderer/audio integration and native host tooling
- Optional specialized profile sources remain separate from the generic build

## Building

Requirements: Visual Studio 2022 (or Build Tools) with the C++ workload, CMake 3.20+, Ninja and Python 3.11+.

Build the framework, generator and tests:

```bat
cmake -S . -B out\framework -G Ninja -DCMAKE_BUILD_TYPE=Release -DPSPRECOMP_PROFILE=""
cmake --build out\framework
ctest --test-dir out\framework --output-on-failure
```

To prepare and compile the generic host for your own files, place the extracted disc under `game_files/` in a port
directory, then run:

```bat
python tools\pspport\pspport.py prepare --port .local\ports\<id>
python tools\pspport\pspport.py compile --port .local\ports\<id>
python tools\pspport\settings_check.py --port .local\ports\<id>   # do the PC settings reach the running game?
```

See [`profiles/generic/README.md`](profiles/generic/README.md) and
[`docs/LINUX_MACOS.md`](docs/LINUX_MACOS.md) for the generic build details and native-platform notes.

## Upstream

This repository is a fork of [PSPRecomp](https://github.com/jessicanataliagta/PSPRecomp); the original license and credits
apply unchanged.
