# PSPRecomp profile guide

The framework root and `host/` contain reusable Allegrex, ELF/PRX, memory, runtime, code-generation and native PSP host
infrastructure. A specialized profile contains only its additional title-specific behavior and build inputs.

## Recommended layout

```text
profiles/<id>/
  CMakeLists.txt
  README.md
  config/          Profile configuration and analysis inputs
  data/            Redistributable profile data generated from compatible sources
  generated/       AOT C++ generated locally from the user's own executable (git-ignored, never committed)
  host/            Optional profile-specific host additions and patches
  scripts/         Current build, run and benchmark entry points
  tests/           Profile-specific regression tests
  tools/           Profile-specific generation or conversion helpers
  third_party/     Dependencies and their license notices
  progress/        Local development handoffs/history; ignored by Git
```

Do not put commercial executables, disc images, game assets, decrypted EBOOTs, captures made from copyrighted assets, or local analysis dumps in the repository.

## 1. Start from a game executable you are allowed to analyze

Keep local inputs under `profiles/<id>/game` or another ignored directory. PSPRecomp expects an ELF/PRX input that the generic analyzer can read. Decryption/extraction is deliberately outside the framework.

## 2. Analyze the executable

Build the framework tools and run `psp_analyze` against the local executable. Keep function maps and temporary analysis output under the profile's ignored `analysis` directory until they are ready to become stable profile inputs.

## 3. Generate AOT code

Use the root `psp_recomp` when ordinary PSPRecomp lowering is sufficient. If a title needs verified, address-specific lowering, keep that code in a profile tool rather than hardcoding the address in `tools/codegen_main.cpp` or `src/runtime.cpp`.

The generic profile uses the root `psp_recomp` and shared `host/` implementation; specialized profiles can define their
own generators while keeping the root tools game-neutral.

## 4. Implement the host profile

Profile host code owns additional title-specific HLE behavior and compatibility patches. The reusable bootstrap,
display/audio/input integration and renderer remain in `host/`. Register guest replacements through
`Runtime::register_function()` and PSP imports through `Runtime::register_hle()`.

For heavily measured guest leaves, a profile may register a native implementation with `Runtime::register_native_fast_path()`. Generated profile code can enter it through `Runtime::invoke_native_fast_path()`. The native implementation stays in the profile; the reusable runtime contains no game address.

## 5. Add CMake integration

Each specialized profile supplies `profiles/<id>/CMakeLists.txt`. The root build adds only the profile selected through `-DPSPRECOMP_PROFILE=<id>`. A profile may define its own executable, generators, tests, extra dependencies and post-build packaging.

A clean framework build must continue to work with:

```bash
cmake -S . -B out/framework -DPSPRECOMP_PROFILE=""
cmake --build out/framework
```

## 6. Keep generated code reproducible

Generated AOT files are translated game code: they are never checked in (`.gitignore` covers `profiles/*/generated/`). Produce them on the user's machine and document:

- executable identity/hash expected by the profile;
- stable function-map/config inputs;
- exact profile generator command;
- any deterministic post-generation optimization passes.

Generated C++ may contain game addresses because it belongs to the profile. Reusable root code should not.

## 7. Keep progress material out of the public tree

Use `profiles/<id>/progress` for handoffs, one-off benchmark notes and old stage reports. The root `.gitignore` excludes every profile's `progress` directory. Current build/run scripts should have stable names instead of accumulating stage-numbered copies.

## 8. Translation-time patches and native entry hooks

Optional profile lists are read by `psp_recomp --auto` before control-flow analysis:

```toml
[[patches]]
address = 0x08804000
original = 0x24080000
replace = 0x2408002A
name = "example instruction change"
enabled_by = "Timing.FrameRate>30"

[[hooks]]
guest_function = 0x08804100
host_symbol = "host_replacement"
```

Keep the patch and hook arrays in separate `profiles/<id>/patches.toml` and
`profiles/<id>/hooks.toml` files. Addresses are runtime guest addresses. The patch applier checks each enabled
entry's `original` word against the decrypted executable and stops translation on a mismatch. Successful replacements
are applied to the loaded analysis memory before translation, so the generated code decodes the replacement.
Only aligned, mapped instruction words are accepted.

`enabled_by` can be `always`, a truthy `Section.Key`, or a comparison such as `Timing.FrameRate>30` (`>`, `>=`, `<`,
`<=`, `=`, `==` and `!=` are supported; equality is numeric when both sides are numeric and otherwise compares text).
For patches, the generator
reads the unique INI in `build/native/bin/` when present, otherwise the profile's unique `config/*Native.ini`. The
launcher translation step passes this INI. Settings are resolved at build time rather than branching in generated
code. `pspport` keeps the inputs of the last translation in `build/profile_codegen_inputs.json`: the hashes of the
lists and the addresses of the patches the settings switch on (`enabled_patches()`, the same rule as
`setting_condition()` in `tools/codegen_main.cpp`), so a change of resolution or volume does not retranslate the game.
`pspport play` compares them before starting: a list that changed (the launcher's Patches window writes the port's
`patches.toml`) or a setting that switches a patch on or off translates and compiles the game again first. The new
translation replaces only the units whose text changed (`replace_keeping_unchanged()`), so ninja recompiles those.

A hook address must be a discovered function entry. The generated unit declares and calls `host_symbol` at that entry,
then returns without executing the guest body. Implement the replacement in `profiles/<id>/host/` as
`void host_replacement(psprecomp::Runtime &, psprecomp::AllegrexContext &)`, in namespace `psprecomp`, and include
its source in the profile executable. The replacement owns guest return behavior and must update the context
accordingly. No list is required for profiles that use neither feature; an absent or empty list leaves generated
source unchanged.

## 9. License boundaries

Keep third-party notices with the host or profile component that needs them. Do not copy source from a project whose license is incompatible with the intended distribution model. Behavioral observations, hardware specifications and independently written implementations should be documented separately from copied third-party source.
