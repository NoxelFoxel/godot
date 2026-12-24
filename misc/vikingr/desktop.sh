#!/bin/bash
# Called on the single Apple Silicon executor. No GitHub token enters the guest.
set -euo pipefail
export LIMA_HOME="$HOME/.vkr-lima"
vm=vikingr-noble
tools="$HOME/.cache/vikingr-engine/lima-2.3.1"
if [[ ! -x "$tools/bin/limactl" ]]; then
    tmp="$(mktemp -d)"
    trap 'rm -rf -- "$tmp"' EXIT
    curl -fsSL --retry 3 https://github.com/lima-vm/lima/releases/download/v2.3.1/lima-2.3.1-Darwin-arm64.tar.gz -o "$tmp/lima.tar.gz"
    (cd "$tmp" && echo '79d2b6c357cfd1c4a93ead440d7f545c5b5e159d1c2090c4a2b418cfa4198bc1  lima.tar.gz' | shasum -a 256 -c -)
    mkdir -p "$tools"
    tar -xzf "$tmp/lima.tar.gz" -C "$tools"
    rm -rf -- "$tmp"
    trap - EXIT
fi
export PATH="$tools/bin:$PATH"
if [[ ! -f "$LIMA_HOME/$vm/lima.yaml" ]]; then
    limactl create --tty=false --name="$vm" misc/vikingr/linux.yaml
fi
trap 'limactl stop "$vm" || true' EXIT
limactl start --tty=false "$vm"
guest() { limactl shell --workdir=/ "$vm" "$@"; }
# Do not mount the Mac home, Jenkins workspace, or host credentials.
guest bash -ec 'mkdir -p "$HOME/engine"; cd "$HOME/engine"; rm -rf -- source; mkdir source'
git archive HEAD | guest bash -ec 'tar -xf - -C "$HOME/engine/source"'
guest bash -ec 'cd "$HOME/engine/source"; bash misc/vikingr/guest.sh'
mkdir -p dist
for file in linux-arm64.zip linux-x64.zip win-x64.zip templates.zip; do
    guest bash -ec 'cat "$HOME/engine/source/dist/$1"' _ "$file" > "dist/$file"
done
