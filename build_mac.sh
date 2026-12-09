#!/bin/bash
# Builds "Pointer Buddy.app" and a .dmg installer. Run on a Mac:  bash build_mac.sh
cd "$(dirname "$0")"
for PY in /Library/Frameworks/Python.framework/Versions/3.*/bin/python3 python3; do
  if command -v "$PY" >/dev/null 2>&1; then
    exec "$PY" build_mac.py
  fi
done
echo "Python isn't installed. Get the macOS installer from https://www.python.org/downloads/"
exit 1
