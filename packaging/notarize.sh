#!/bin/bash
# Submit one Developer ID-signed disk image and attach the ticket in place.
set -euo pipefail
if [[ $# != 1 || $1 != *.dmg || ! -f $1 ]]; then
    echo "Usage: $0 path/to/signed.dmg" >&2
    exit 2
fi
image=$1
profile=${NOTARY_PROFILE:-ArtStationDownloader}
codesign --verify --strict -R='anchor apple generic and certificate leaf[field.1.2.840.113635.100.6.1.13] exists' "$image"
result=$(mktemp)
trap 'rm -f "$result"' EXIT
xcrun notarytool submit "$image" --keychain-profile "$profile" --wait \
    --output-format plist | tee "$result"
if [[ $(plutil -extract status raw "$result") != Accepted ]]; then
    echo "Notarization failed. Inspect the submission ID above with xcrun notarytool log." >&2
    exit 1
fi
xcrun stapler staple "$image"
xcrun stapler validate "$image"
codesign --verify --strict "$image"
spctl --assess --type open --context context:primary-signature --verbose "$image"
hdiutil verify -quiet "$image"
