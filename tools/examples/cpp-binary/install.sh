#!/bin/bash
# Validate that the prebuilt binary exists and is executable.
# Usage: bash install.sh
set -euo pipefail

EXECUTABLE="/usr/bin/wc"

if [ ! -x "$EXECUTABLE" ]; then
    echo "ERROR: $EXECUTABLE not found or not executable" >&2
    exit 1
fi

echo "OK: $EXECUTABLE is available"
"$EXECUTABLE" --version 2>/dev/null || true
