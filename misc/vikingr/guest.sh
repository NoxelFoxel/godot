#!/bin/bash
# Runs only inside the dedicated Lima guest.
set -euo pipefail
[[ "$(uname -sm)" == "Linux aarch64" ]]
root="$HOME/engine"
if [[ ! -e "$root/provisioned-v1" ]]; then
    sudo apt-get update
    sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        build-essential g++-x86-64-linux-gnu pkg-config libwayland-bin libxkbcommon-dev libfontconfig1-dev \
        qemu-user python3-venv curl ca-certificates xz-utils libicu74 libssl3t64
    python3 -m venv "$root/venv"
    "$root/venv/bin/python" -m pip install scons==4.11.1 zstandard
    touch "$root/provisioned-v1"
fi
export PATH="$root/venv/bin:$PATH"
export VIKINGR_BUILD_JOBS=4 VIKINGR_CACHE_GIB=6
# The engine uses vendored headers and loads desktop libraries at runtime.
python misc/scripts/install_accesskit.py
for rid in linux-arm64 linux-x64 win-x64; do
    python misc/vikingr/build.py "$rid"
done
