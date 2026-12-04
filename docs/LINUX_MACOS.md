# Linux and macOS

Native build and play, no Wine and no emulator. **Untested**: this was written without running anything on Linux or
macOS. Expect compile errors and runtime bugs; please report them.

## What is supported

- The framework and tools (`psp_recomp`, `psp_analyze`, `dump_function`) and the tests: plain CMake, no extra libraries.
- The generic profile (`profiles/generic`, `tools/pspport`): decrypt, translate, compile and play from your own disc files.
  The launcher uses the `linux` / `macos` blocks of `launcher.json`.
- The optional upstream profile has separate build instructions in its own directory and is not installed by the launcher.

## How it differs from Windows

- Rendering is the software rasterizer. The Direct3D 12 renderer, the Vulkan option and the HDR shaders are Windows only
  (the non-Windows stubs in the host report "software").
- The window, keyboard/pad input and audio come from SDL2 (`tools/native/`), replacing the Win32 window and audio files.
  Window and sound can be switched off with `PSPRECOMP_WINDOW=0` and `PSPRECOMP_AUDIO=0`.
- The game thread runs on a 64 MiB stack thread; the main thread keeps the window (required on macOS).
- FFmpeg comes from the system (pkg-config; versioned FFmpeg 7 sonames as fallback), not from the bundled headers.
- Keys: arrows = D-pad, W A S D = stick, I/J/K/L = triangle/square/cross/circle, Q/E = shoulders, Enter = Start,
  Backspace = Select, Esc = quit. A game controller works too.
- The in-game settings page of the launcher is not offered (its options are for the Windows renderers).

## Build

Packages: a C++20 compiler (clang or g++ 11+), CMake 3.20+, Ninja, pkg-config, SDL2 and FFmpeg development files.

- Debian/Ubuntu: `sudo apt install clang ninja-build cmake pkg-config libsdl2-dev libavcodec-dev libavformat-dev libavutil-dev libswscale-dev libswresample-dev`
- macOS: `xcode-select --install`, then `brew install cmake ninja pkg-config sdl2 ffmpeg`

```
bash tools/build-posix.sh            # tools, tests and shared host libraries, no game content
python3 tools/pspport/pspport.py prepare --port .local/ports/<id>
python3 tools/pspport/pspport.py compile --port .local/ports/<id>
python3 tools/pspport/pspport.py play --port .local/ports/<id>
```

CMake option `PSPRECOMP_BUILD_NATIVE_HOST=ON` (Linux/macOS only, default OFF) compiles the shared host and optional profile
host libraries without generated code; CI uses it.

## Known not to work

- Direct3D 12 / Vulkan renderers, `SimulateHDR`, the GPU backend options, DXGI card choice.
- Windows-only profile scripts (`.cmd`, `.bat`) and the helper that downloads Windows FFmpeg builds.
- No game install has been tried through the launcher on either system; macOS Intel and Apple silicon are both unchecked.
- Speed is unknown: the software renderer is much slower than the Direct3D 12 path.
