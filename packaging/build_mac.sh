#!/bin/bash
set -e
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"
python3 -m venv --clear "$ROOT_DIR/.venv-build"
source "$ROOT_DIR/.venv-build/bin/activate"
pip install -r "$ROOT_DIR/requirements.txt"
pyinstaller --noconfirm --clean "$ROOT_DIR/packaging/macos.spec"
rm -f "$ROOT_DIR/dist/WriteProof.dmg"
STAGING_DIR="$(mktemp -d)"
cp -R "$ROOT_DIR/dist/WriteProof.app" "$STAGING_DIR/WriteProof.app"
ln -s /Applications "$STAGING_DIR/Applications"
hdiutil create \
  -volname "WriteProof" \
  -srcfolder "$STAGING_DIR" \
  -ov \
  -format UDZO \
  "$ROOT_DIR/dist/WriteProof.dmg"
rm -rf "$STAGING_DIR"
echo "Output: dist/WriteProof.app"
echo "Output: dist/WriteProof.dmg"

