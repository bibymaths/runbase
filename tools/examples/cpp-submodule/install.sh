#!/bin/bash
# Build example C++ submodule tool
# Usage: bash install.sh
set -euo pipefail

cd "$(dirname "$0")"
mkdir -p build && cd build
cmake .. && make
