#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/.." && pwd)"
build="${BUILD_DIR:-$root/build/posix}"
cmake -S "$root" -B "$build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DPSPRECOMP_PROFILE= -DPSPRECOMP_BUILD_NATIVE_HOST=ON "$@"
# JOBS, else PORT_JOBS (the launcher's setup). Under its worker monitor (PORT_WORKERS_AUTO=1 and a jobserver in
# MAKEFLAGS) no jobs option is given: Ninja takes its jobs from the jobserver. See docs/BUILD-WORKERS.md.
parallel="--parallel ${JOBS:-${PORT_JOBS:-2}}"
if [ "${PORT_WORKERS_AUTO:-}" = 1 ] && [ -n "${MAKEFLAGS:-}" ]; then parallel=""; fi
cmake --build "$build" $parallel ${NINJA_KEEP_GOING:+-- -k 0}
