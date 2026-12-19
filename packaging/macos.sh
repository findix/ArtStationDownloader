#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $# == 0 ]]; then
    python -m PyInstaller --noconfirm packaging/desktop.spec
fi
app="${1:-dist/ArtStationDownloader.app}"
binary="$app/Contents/MacOS/ArtStationDownloader"
arch=$(uname -m)
case "$arch" in
    arm64) platform=arm64 ;;
    x86_64) platform=x64 ;;
    *) exit 1 ;;
esac
lipo "$binary" -verify_arch "$arch"
codesign --force --deep --sign - "$app"
codesign --verify --deep --strict "$app"
QT_QPA_PLATFORM=offscreen "$binary" --self-test
du -sh "$app"
mkdir -p dist
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
ditto "$app" "$stage/ArtStationDownloader.app"
ln -s /Applications "$stage/Applications"
image="dist/ArtStationDownloader-macOS-$platform.dmg"
hdiutil create -quiet -ov -volname "ArtStation Downloader" -srcfolder "$stage" -fs HFS+ -format ULMO "$image"
hdiutil verify -quiet "$image"
ls -lh "$image"
