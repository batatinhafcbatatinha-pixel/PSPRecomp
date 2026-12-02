# PSPRecomp (fork with game ports)

**English** | [Português (Brasil)](docs/README.pt-BR.md)

**Download:** [Windows](https://github.com/batatinhafcbatatinha-pixel/PSPRecomp/releases/latest/download/PSPRecomp-windows.zip) (source + `Launcher.exe`: unzip, open `Launcher.exe`) · [Linux](https://github.com/batatinhafcbatatinha-pixel/PSPRecomp/releases/latest/download/PSPRecomp-linux.zip) · [macOS](https://github.com/batatinhafcbatatinha-pixel/PSPRecomp/releases/latest/download/PSPRecomp-macos.zip) (source only, LF line endings, no launcher: build as [docs/LINUX_MACOS.md](docs/LINUX_MACOS.md) says; untested).

Fork of [jessicanataliagta/PSPRecomp](https://github.com/jessicanataliagta/PSPRecomp) with game profiles in
[`profiles/`](profiles/) and a launcher that builds and starts them from **your own disc**. No game content (disc image,
executable, data or generated code) is in this repository.

## How to play a game

Windows 10/11 x64. About 15 GB free and 30-90 minutes for the first build.

1. Get this repository, either way:
   - `git clone --recurse-submodules https://github.com/batatinhafcbatatinha-pixel/PSPRecomp.git`, or
   - **Code > Download ZIP** and unpack it.
2. Run **`Launcher.cmd`** (it downloads `Launcher.exe` from the
   [port-installer releases](https://github.com/batatinhafcbatatinha-pixel/port-installer/releases) the first time).
3. Click **CHOOSE ISO...** and pick your UMD image (`.iso`). The game is recognised from the disc.
4. Confirm **Install**. The launcher installs what is missing (Python, llvm-mingw, CMake, Ninja),
   copies and checks the game files, decrypts your `EBOOT.BIN` on your PC (it downloads and compiles
   [pspdecrypt](https://github.com/John-K/pspdecrypt) for that; nothing of it is in this repository), translates the game
   code and its code overlays, fetches FFmpeg 7.1 and compiles. Finished steps are skipped next time. Log: **Install** tab and
   `profiles/<game>/setup-log.txt`.
5. **PLAY**.

| Game | Disc | State |
| --- | --- | --- |
| Grand Theft Auto: Chinatown Wars ([`profiles/ctw`](profiles/ctw/)) | PSP, USA (ULUS-10490) | reaches gameplay (intro, first mission, driving) in the development build; the launcher now runs the same steps, but a full launcher install has not been tested yet |

This exact disc has a profile (checked by SHA-256, see `profiles/ctw/installer.json`).

**Any other PSP disc** goes through the generic path ([`profiles/generic`](profiles/generic/README.md),
[`tools/pspport`](tools/pspport/pspport.py)): the launcher shows it as **BUILD (GENERIC)**, decrypts your EBOOT on your
PC, translates it and compiles it with the PSP host the ctw profile uses, with no game-specific code. Games without a
profile may not work or may stop somewhere; games that load code overlays from their own files (as Chinatown Wars does)
need more than the generic path does yet. Tested so far: GTA: Liberty City Stories (ULUS-10041) translates and compiles.

Chinatown Wars keeps most of its game code in overlays (`OVERLAYS.PAK`) that it loads on demand. The launcher
translates them ahead of time with `psp_recomp --overlay` (`profiles/ctw/tools/make_ctw_overlays.py` writes them to
`build/overlays`, `regen_overlays.py` translates them into `build/ovlgen`, `build-native.cmd` compiles them in). Known
gaps: the PSP stencil buffer is not emulated (street-lamp light pools
can look wrong), bloom is skipped on DirectX 12, a one-off pause of about two seconds after the logos, short hitches
while a new part of the city streams in (the game inflates map sections on its main thread; a native inflate
written from RFC 1951 is still to be done, see `docs/SOURCE_PROVENANCE.md`), and no in-game settings menu.

## Differences from upstream

- `profiles/ctw`: GTA: Chinatown Wars profile (host, HLE, DX12 renderer, config), setup steps and play script
- launcher + one-click install/build/play (`Launcher.cmd`, [port-installer](https://github.com/batatinhafcbatatinha-pixel/port-installer) submodule in `tools/port-installer`)
- analysis seeds for ELFs without relocations: unrelocated code pointers and jump tables
- codegen fixes: JAL to import stubs, sparse dispatch locals
- `addi` decode, semaphore and event-flag timeouts
- guest memory dump on runtime exceptions; overlay ELF helper (`profiles/ctw/tools/make_overlay_elf.py`)
- static recompilation of code overlays: `psp_recomp <ELF> --overlay <dir> <tag>`, `Runtime::register_overlay` with
  fingerprint routing of the overlay windows, extra analysis seeds (`PSPRECOMP_EXTRA_SEEDS`)
- CTW on DirectX 12: general PSP blend modes, hardware back-face culling, timing at the stock 30 fps, kernel callback
  and VBLANK interrupt delivery, headless input and frame capture for unattended tests

## Building

Windows: Visual Studio 2022 (or Build Tools) with the C++ workload, CMake 3.20+, Ninja, Python 3.11+.

Framework and tools:

```bat
git clone --recurse-submodules https://github.com/batatinhafcbatatinha-pixel/PSPRecomp.git
cd PSPRecomp
cmake -S . -B out/framework -G Ninja -DCMAKE_BUILD_TYPE=Release -DPSPRECOMP_PROFILE=""
cmake --build out/framework
```

One game, without the launcher (`-Source` is your disc image):

```bat
powershell -ExecutionPolicy Bypass -File tools\port-installer\setup\setup.ps1 -GameDir profiles\ctw -ToolsDir .local\tools -Source "D:\ISO\your-umd.iso"
```

Or step by step in `profiles/ctw/` (from an "x64 Native Tools" prompt, disc files in `game_files/`): `build-tools.cmd`,
`python scripts/decrypt_eboot.py`,
`python tools/make_ctw_overlays.py game_files/PSP_GAME/USRDIR/WAD/OVERLAY/CTW_PSP_UMD_MASTER_SCEA/OVERLAYS.PAK build/EBOOT.dec build/overlays`,
`translate.cmd`, `python tools/regen_overlays.py build/fw/psp_recomp.exe build/overlays build/ovlgen`,
`python scripts/fetch_ffmpeg.py`, `build-native.cmd`, then `Play-CTW.cmd`.

## Screenshots

One framed picture per game, at the furthest point captured so far.

![Grand Theft Auto: Chinatown Wars](docs/screenshots/gta-chinatown-wars.jpg)

*Grand Theft Auto: Chinatown Wars* (DirectX 12 backend, start of the first mission)

## Upstream

This repository is a fork of [jessicanataliagta/PSPRecomp](https://github.com/jessicanataliagta/PSPRecomp); its documentation (pipeline, runtime, tools) is
in that project's README and in `docs/`. The original license and credits apply unchanged.
