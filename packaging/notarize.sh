#!/bin/bash
# Deliberate release step only. No private keys or passwords in this file.
set -euo pipefail
: "${IB_NOTARY_PROFILE:?Supply a notarytool keychain profile}"
: "${IB_DEVELOPER_ID:?Supply a Developer ID Application certificate SHA-1}"
[[ "$IB_DEVELOPER_ID" =~ ^[[:xdigit:]]{40}$ ]]
build=${1:?Supply a macos build directory}
out=${2:?Supply a fresh output directory}
app="$build/dist/InputBridge.app"
version=$(plutil -extract InputBridgeVersion raw "$app/Contents/Info.plist")
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
[[ "$(plutil -extract CFBundleIdentifier raw "$app/Contents/Info.plist")" = org.inputbridge.desktop ]]
mkdir "$out"
out=$(cd "$out" && pwd)
stage=$(mktemp -d "$out/stage.XXXXXX")
ditto "$app" "$stage/InputBridge.app"
app="$stage/InputBridge.app"
codesign --verify --deep --strict "$app"
codesign -dv --verbose=4 "$app" 2>&1 | grep '^Authority=Developer ID Application:'
codesign -dv --verbose=4 "$app" 2>&1 | grep 'flags=.*runtime'
codesign --verify -R="certificate leaf = H\"$IB_DEVELOPER_ID\"" "$app"
ditto -c -k --keepParent "$app" "$out/submission.zip"
submit() {
  xcrun notarytool submit "$1" --keychain-profile "$IB_NOTARY_PROFILE" --wait --output-format json > "$2"
  [[ "$(plutil -extract status raw "$2")" = Accepted ]]
}
submit "$out/submission.zip" "$out/app-notary.json"
xcrun stapler staple "$app"
xcrun stapler validate "$app"
spctl --assess -t execute "$app"
ln -s /Applications "$stage/Applications"
name="InputBridge-$version-macos-arm64.dmg"
hdiutil create -fs HFS+ -format UDZO -volname InputBridge -srcfolder "$stage" "$out/$name"
cd "$out"
codesign --timestamp --sign "$IB_DEVELOPER_ID" "$name"
submit "$name" dmg-notary.json
xcrun stapler staple "$name"
xcrun stapler validate "$name"
hdiutil verify "$name"
spctl --assess --type open --context context:primary-signature "$name"
shasum -a 256 "$name" > SHA256SUMS
