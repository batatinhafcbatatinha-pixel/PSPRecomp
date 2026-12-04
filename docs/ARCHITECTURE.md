# PSPRecomp architecture

PSPRecomp has a reusable PSP execution framework, a shared native host, and optional specialized profiles.

## Framework

`psprecomp_core` provides:

- Allegrex/MIPS instruction decoding and architectural state;
- PSP ELF/PRX loading and relocation support;
- guest memory and EDRAM address handling;
- NID/import registration;
- generated-function registration and dispatch;
- bounded generated-unit chaining;
- scheduler visibility boundaries;
- AOT hot-register and fast-memory support.

The root tools provide executable analysis and generic C++ generation. Nothing in the framework is supposed to require a specific game address or game asset.

## Shared host

`host/` supplies the PSP HLE, bootstrap, renderer, audio, input and native guest-leaf implementations used by the generic build. The generic profile links translated guest code with this shared host; it does not bind the framework to a particular disc.

## Profiles

Optional specialized profiles add generated guest code, address-specific compatibility behavior and build packaging. The profile boundary keeps optimizations that depend on a measured address, ABI or data layout out of the reusable framework.

## Generated execution

Guest functions are emitted ahead of time as C++ and registered at their guest addresses. Generated units may chain directly when the runtime can prove that the target has not been replaced by an import/HLE/host override. Visibility boundaries materialize cached architectural state before host code or scheduling can inspect or replace the guest context.

## Native fast paths

`Runtime::register_native_fast_path(address, callback)` is the extension point for a specialized profile to replace a measured guest leaf without adding address-specific code to `psprecomp_core`. Profile-generated code enters through `Runtime::invoke_native_fast_path()` and falls back to the generated function if no profile callback is registered.
