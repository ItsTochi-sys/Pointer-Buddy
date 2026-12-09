#!/bin/bash
# Builds "Pointer Buddy.app" and a .dmg installer. Run on a Mac:  bash build_mac.sh
set -e
cd "$(dirname "$0")"
PY=python3
if ! command -v $PY >/dev/null; then
  echo "Python isn't installed. Get the macOS installer from https://www.python.org/downloads/"
  exit 1
fi
VERSION=$($PY -c "import re;print(re.search(r'VERSION = \"(.+?)\"', open('pointer_buddy_mac.py').read()).group(1))")
echo "Building Pointer Buddy $VERSION for Mac..."
$PY -m pip install --upgrade --quiet pyinstaller
$PY -m PyInstaller --noconfirm --clean --windowed --name "Pointer Buddy" \
    --icon buddy.icns --add-data "sounds:sounds" --add-data "buddy.png:." \
    --osx-bundle-identifier com.pointerbuddy.puppy pointer_buddy_mac.py
mkdir -p installer
DMG="installer/PointerBuddy-$VERSION.dmg"
STAGE=$(mktemp -d)
cp -R "dist/Pointer Buddy.app" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
hdiutil create -volname "Pointer Buddy" -srcfolder "$STAGE" -ov -format UDZO "$DMG"
rm -r "$STAGE"
echo
echo "Done! Your installer is: $DMG"
echo "Friends open it and drag Pointer Buddy into Applications."
echo "It isn't signed by Apple, so the first time they open it: right-click the app > Open > Open."
open installer
