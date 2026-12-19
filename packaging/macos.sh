#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
sign=(--force --sign -)
mode=adhoc
output=dist
if [[ ${1:-} == --release || ${1:-} == --sign-only ]]; then
    mode=$1
    shift
    profile=${NOTARY_PROFILE:-ArtStationDownloader}
    # Resolve a single valid certificate and private key before starting a build.
    identity=$(security find-identity -v -p codesigning |
        awk -v id="${DEVELOPER_ID_SHA1:-}" '/"Developer ID Application: / && (!id || $2 == id) {print $2}')
    if [[ ! $identity =~ ^[A-F0-9a-f]{40}$ ]]; then
        echo "Expected one valid Developer ID Application identity. Check security find-identity -v -p codesigning and set DEVELOPER_ID_SHA1 if needed." >&2
        exit 1
    fi
    if [[ $mode == --release ]]; then
        xcrun notarytool history --keychain-profile "$profile" >/dev/null
    else
        output=dist/pending-notarization
    fi
    sign=(--force --sign "$identity" --timestamp)
fi
if [[ $# -gt 1 || ${1:-} == -* ]]; then
    echo "Usage: $0 [--release | --sign-only] [path/to/ArtStationDownloader.app]" >&2
    exit 2
fi
if [[ $# == 0 ]]; then
    python -m PyInstaller --noconfirm packaging/desktop.spec
fi
app="${1:-dist/ArtStationDownloader.app}"
binary="$app/Contents/MacOS/ArtStationDownloader"
arch=$(lipo -archs "$binary")
case "$arch" in
    arm64) platform=arm64 ;;
    x86_64) platform=x64 ;;
    *) exit 1 ;;
esac
# Sign the Python extensions, Qt plug-ins and frameworks before the main app.
find "$app/Contents/Frameworks" -depth \( \
    -type f \( -name '*.so' -o -name '*.dylib' \) -o \
    -type d -name '*.framework' \) -print0 |
    while IFS= read -r -d '' item; do
        codesign "${sign[@]}" "$item"
    done
if [[ $mode != adhoc ]]; then
    codesign "${sign[@]}" --options runtime "$app"
else
    codesign "${sign[@]}" "$app"
fi
codesign --verify --deep --strict "$app"
if [[ $arch == "$(uname -m)" ]]; then
    QT_QPA_PLATFORM=offscreen "$binary" --self-test
else
    echo "Cross-signing $arch on $(uname -m). Run the self-test on a $arch Mac." >&2
fi
du -sh "$app"
mkdir -p "$output"
work=$(mktemp -d dist/.macos.XXXXXX)
trap 'rm -rf "$work"' EXIT
stage="$work/stage"
mkdir "$stage"
ditto "$app" "$stage/ArtStationDownloader.app"
ln -s /Applications "$stage/Applications"
image="$work/ArtStationDownloader-macOS-$platform.dmg"
hdiutil create -quiet -ov -volname "ArtStation Downloader" -srcfolder "$stage" -fs HFS+ -format ULMO "$image"
if [[ $mode != adhoc ]]; then
    codesign "${sign[@]}" "$image"
    codesign --verify --strict "$image"
fi
if [[ $mode == --release ]]; then
    NOTARY_PROFILE="$profile" bash packaging/notarize.sh "$image"
else
    hdiutil verify -quiet "$image"
fi
mv -f "$image" "$output/"
ls -lh "$output/${image##*/}"
