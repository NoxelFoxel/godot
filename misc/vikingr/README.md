# Vikingr editor releases on Jenkins

The `vikingr` branch starts at Godot `4.8-stable` (6b1d9928daae3867beddb1110a99468b4b09cf34).
Its rendering server exposes `viewport_set_sdfgi_origin_offset`. Vikingr calls it by name so
the project can use the official 4.8 GodotSharp assemblies and NuGet packages.

## One-time setup

Use a **separate Multibranch Pipeline** with the GitHub source `https://github.com/NoxelFoxel/godot`.
Use the [root Jenkinsfile](../../Jenkinsfile) and a public read-only checkout. Enable tag
discovery only, with the regular expression filter `^4\.8-stable-vikingr\.[1-9][0-9]*$`.
Disable branch, fork and pull request discovery. Use the **Tags** strategy from
[Basic Branch Build Strategies](https://plugins.jenkins.io/basic-branch-build-strategies/)
and periodic scans (every 15 minutes) or a GitHub webhook. Enable shallow agent
checkouts with depth one and fetching tags. Older tags
without the Jenkinsfile will be skipped.

Only trusted maintainers should be allowed to create release tags. The pipeline executes
the tagged source. Restrict its Jenkins folder and agents to trusted jobs. Bind a
folder-scoped **Secret text** credential with ID `vikingr-engine-releases` for GitHub CLI,
limited to this fork with Contents read/write. Keep the token out of Git and agent
environment settings. Only the publication steps bind it. A Mac release creates its own
tag at the original commit. These suffixed tags do not match the discovery filter.

## Single Apple Silicon executor

On the Apple Silicon agent [mac-tools.sh](mac-tools.sh) installs checksum-verified uv
and GitHub CLI in `~/.cache/vikingr-engine/tools-v1`, provisions Python 3.13 and SCons,
and selects an architecture-specific .NET 10.0.405 SDK. It reuses the game pipeline's
ARM64 SDK when available. It downloads missing SDKs with SHA-512 verification. Keep one
Mac executor for this cache. The engine job sets its own PATH without changing other jobs.

Label the sole executor `vikingr-macos`. It needs Git, Xcode, Rosetta, Apple Virtualization
support, curl and free space for the VM, native builds and artifacts. The M1 has 16 GiB
of RAM. Keep the 8 GiB VM and Mac compilers sequential. Start with 80 GiB of free disk
and monitor usage. Jenkins retains archives per tag. Retire obsolete tag jobs and
release caches deliberately, preserving the game pipeline's pinned templates.

[desktop.sh](desktop.sh) verifies and unpacks Lima 2.3.1, then creates or resumes
`vikingr-noble` under `LIMA_HOME=$HOME/.vkr-lima`. The [VM](linux.yaml) has a 40 GiB
sparse disk and no host mounts. It receives a Git archive of the tag via SSH.
[guest.sh](guest.sh) provisions Ubuntu 24.04 ARM64 and builds the Linux ARM64 editor,
Linux x64 with cross GCC and Windows x64 with LLVM-MinGW. Both x64 targets include
debug and release .NET export templates. The VM shuts down before the native builds.
Changes to the VM definition apply on first creation. Recreating it loses guest caches.

[build.py](build.py) limits SCons to four guest or five Mac jobs and the Jenkins
scripts set a 6 GiB cache limit per architecture in `~/.cache/vikingr-engine/<rid>/scons`
on the corresponding host. The generated object tree is disposable.
The ARM64 Linux editor and both Mac editors run the SDFGI smoke project. Linux x64
runs a version check under QEMU. Both cross targets get architecture and symbol
checks. Test Windows on Windows before rollout.

## Release

Push the commit to this fork and create a fresh numbered tag on that commit.
The desktop stage archives the three editors, templates.zip, engine.json and SHA512SUMS.
The Mac stages each publish a separate editor and pin with an architecture suffix.
A failed stage leaves the remaining stages eligible to run. Check stage results before
updating launcher pins. Never move an existing release tag.

The game job can consume the local copy of templates.zip and engine.json in
`~/.cache/vikingr-engine/releases/<tag>/` even if GitHub publication fails.
This directory is populated once per tag. Use a new tag for replacement builds.
