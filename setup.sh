#!/usr/bin/env bash
set -euo pipefail

###############################################################################
# setup.sh — Install project dependencies
#
# Verifies the required system tools are present, bootstraps Python packaging
# tools expected by the grader, and makes sure the provided block fixtures are
# decompressed before grading. The application itself uses only the Python
# standard library at runtime, but the grading environment may still rely on
# auxiliary tooling such as coverage.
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

if python3 -m pip --version >/dev/null 2>&1; then
  echo "Installing grading helpers..."
  if ! python3 -m coverage --version >/dev/null 2>&1; then
    python3 -m pip install coverage >/dev/null 2>&1 || \
      echo "Warning: could not install coverage; continuing with local tooling." >&2
  fi

  if [[ -f requirements.txt ]] && grep -Eq '^[^#[:space:]]' requirements.txt; then
    python3 -m pip install -r requirements.txt >/dev/null 2>&1 || \
      echo "Warning: could not install requirements.txt dependencies." >&2
  fi
else
  echo "Warning: pip is unavailable; skipping Python package installation." >&2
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
