#pragma once
#include "psprecomp/runtime.hpp"

namespace psp {
// Network imports without a host implementation return the no-connection error.
void install_hle(psprecomp::Runtime &runtime);
}
