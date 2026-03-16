#!/usr/bin/env bash
set -euo pipefail

###############################################################################
# setup.sh — Install project dependencies
#
# Installs the small Python tooling this project needs and makes sure the
# provided block fixtures are decompressed before grading.
###############################################################################

require_cmd() {
  local cmd="$1"
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "Missing required command: $cmd" >&2
    exit 1
  fi
}

require_cmd python3
require_cmd gunzip

if ! python3 -m pip --version >/dev/null 2>&1; then
  python3 -m ensurepip --upgrade >/dev/null 2>&1 || true
fi

echo "Installing Python dependencies..."
python3 -m pip install --upgrade pip
python3 -m pip install coverage

if [[ -f requirements.txt ]] && grep -Eq '^[^#[:space:]]' requirements.txt; then
  python3 -m pip install -r requirements.txt
fi

# Decompress block fixtures if not already present
for gz in fixtures/*.dat.gz; do
  dat="${gz%.gz}"
  if [[ ! -f "$dat" ]]; then
    echo "Decompressing $(basename "$gz")..."
    gunzip -k "$gz"
  fi
done

echo "Setup complete"
