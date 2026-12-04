# Generic profile

The launcher's path for PSP discs without a specialized profile. The same build steps apply to each disc; no
title-specific code is included. `tools/pspport/pspport.py` drives the build in a port directory created from your
own files:

1. **prepare**: builds `psp_recomp` once for the repository (`.local/pspport/fw`), decrypts your
   `PSP_GAME/SYSDIR/EBOOT.BIN` on your PC (pspdecrypt, downloaded and compiled there; an EBOOT that is already a plain
   ELF is copied), translates it with `psp_recomp --auto` into `build/gen` and fetches FFmpeg 7.1.
2. **compile**: links the translated code with the shared PSP host in `host/` to build `PSPNative.exe`.
3. **play**: `PSPNative.exe build/EBOOT.dec game_files`. Settings: `PSPNative.ini` beside the executable (written
   once, your changes are kept).

By hand, from the repository root, with CMake, Ninja and llvm-mingw (or MSVC) in `PATH`:

```bat
python tools\pspport\pspport.py prepare --port .local\ports\<id>
python tools\pspport\pspport.py compile --port .local\ports\<id>
python tools\pspport\pspport.py play --port .local\ports\<id>
```

Known limits: code overlays loaded from separate files are not translated by the generic path. Widescreen and the
right-stick camera options are disabled by default because they are specific to particular titles.
