#!/bin/bash
# Called on the Apple Silicon Jenkins agent before binding any GitHub credentials.
set -euo pipefail
# Jenkins captures stdout for the SDK path. Keep tool diagnostics on stderr.
exec 3>&1 1>&2
[[ "$(uname -sm)" == "Darwin arm64" ]] || { echo "Expected an Apple Silicon agent" >&2; exit 1; }
case "$1" in
    osx-arm64) sdk_sha=4930fde3d05c805ea811953d18fdad639dc5b06d865a24a5cbfa19552ec136b5cd30795d73c9cac5df4ec7e3f8c9236df154d2edb3ee3adbee0156f674cf4543 ;;
    osx-x64) sdk_sha=7bfabbb3225bf94932bbc22e2bd736b4198c4411845de25e0f20c890acc018d3748932e243110a378d328e4fef46869e484d74078b180fbf596f5ded22db77e5 ;;
    *) exit 2 ;;
esac
tools="$HOME/.cache/vikingr-engine/tools-v1"
mkdir -p "$tools/bin"
tmp="$(mktemp -d "$tools/tmp.XXXXXX")"
trap 'rm -rf -- "$tmp"' EXIT

fetch() {
    curl -fsSL --retry 3 "$1" -o "$tmp/download"
    (cd "$tmp" && echo "$2  download" | shasum -a "$3" -c -)
}

if [[ ! -x "$tools/bin/uv" ]]; then
    fetch https://github.com/astral-sh/uv/releases/download/0.14.0/uv-aarch64-apple-darwin.tar.gz \
        9f29a3f22aff771cb5695eb5e3f77e359177e6d09ea0278b0aa3928ec6b63fb1 256
    tar -xzf "$tmp/download" -C "$tmp"
    mv "$tmp/uv-aarch64-apple-darwin/uv" "$tools/bin/uv"
fi
if [[ ! -x "$tools/bin/gh" ]]; then
    fetch https://github.com/cli/cli/releases/download/v2.108.0/gh_2.108.0_macOS_arm64.zip \
        1d64e18a3b08c9c22109179b4c7e71efee59851afdcf36a67f0dbedbb77dc509 256
    unzip -q "$tmp/download" '*/bin/gh' -d "$tmp"
    mv "$tmp/gh_2.108.0_macOS_arm64/bin/gh" "$tools/bin/gh"
fi

export UV_PYTHON_INSTALL_DIR="$tools/python"
if [[ ! -x "$tools/venv/bin/python3" ]]; then
    "$tools/bin/uv" venv --managed-python --python 3.13 "$tools/venv"
fi
"$tools/bin/uv" pip install --python "$tools/venv/bin/python3" scons==4.11.1 zstandard
"$tools/venv/bin/python3" -m SCons --version
"$tools/bin/gh" --version

sdk="$tools/dotnet-$1"
game_sdk="$HOME/.cache/vikingr-ci/dotnet/10.0"
if [[ "$1" == osx-arm64 && -x "$game_sdk/dotnet" ]] && [[ "$("$game_sdk/dotnet" --version)" == 10.0.405 ]]; then
    sdk="$game_sdk"
elif [[ ! -x "$sdk/dotnet" ]]; then
    fetch "https://builds.dotnet.microsoft.com/dotnet/Sdk/10.0.405/dotnet-sdk-10.0.405-$1.tar.gz" "$sdk_sha" 512
    mkdir "$tmp/sdk"
    tar -xzf "$tmp/download" -C "$tmp/sdk"
    mv "$tmp/sdk" "$sdk"
fi
"$sdk/dotnet" --version
echo "$sdk" >&3
