#!/usr/bin/env bash
# Rebuild dist/data from data/Inhabitants-of-Toril.json.
# Works with node OR python3; both builders produce byte-identical output.
set -euo pipefail
cd "$(dirname "$0")"
if command -v node >/dev/null 2>&1; then
  exec node scripts/build.mjs
elif command -v python3 >/dev/null 2>&1; then
  exec python3 scripts/build.py
else
  echo "build.sh needs node or python3 installed." >&2
  exit 1
fi
