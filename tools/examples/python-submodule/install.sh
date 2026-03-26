#!/bin/bash
# Install example Python submodule tool
# Usage: bash install.sh
set -euo pipefail

cd "$(dirname "$0")"
pip install -e .
