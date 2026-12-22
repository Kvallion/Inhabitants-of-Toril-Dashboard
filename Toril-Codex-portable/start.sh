#!/usr/bin/env bash
# Serve the dashboard on http://localhost:3000 (needs node OR python3)
cd "$(dirname "$0")"
PORT="${PORT:-3000}"
if command -v node >/dev/null 2>&1; then
  exec env PORT="$PORT" node server.mjs
elif command -v python3 >/dev/null 2>&1; then
  exec env PORT="$PORT" python3 server.py
else
  echo "Need node or python3 to serve; open dist/index.html in a browser instead." >&2
  exit 1
fi
