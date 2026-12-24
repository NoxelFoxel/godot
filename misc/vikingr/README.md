# Vikingr editor releases on Jenkins

The `vikingr` branch starts at Godot `4.8-stable` (6b1d9928daae3867beddb1110a99468b4b09cf34).
Its rendering server exposes `viewport_set_sdfgi_origin_offset`. Vikingr calls it by name so
the project can use the official 4.8 GodotSharp assemblies and NuGet packages.

## One-time setup

Use a standalone **Pipeline** named `Vikingr-Engine` for the job-level Stages view
and per-run Pipeline Overview. [Jenkinsfile](../../Jenkinsfile) checks out the selected
tag and loads [jenkins.groovy](jenkins.groovy) on the Mac. Use a public read-only
checkout of this fork. The live job also has a temporary archive promotion path for
the first release. Its default action verifies the existing archives without compilation.
The archived ZIPs from the trial are retained in engine run 1 and on the Mac under
`~/.cache/vikingr-engine/imports/4.8-stable-vikingr.5/`. Never wipe this cache as
part of a workspace cleanup. The Intel ZIP is retained only for archival purposes.

Only trusted maintainers should be allowed to create release tags. The pipeline executes
the tagged source. Restrict the job and agent to trusted maintainers. Bind a
**Secret text** credential with ID `godot-custom` for GitHub CLI,
limited to this fork with Contents read/write. Keep the token out of Git and agent
environment settings. Only the publication steps bind it. Use one numbered tag per release. The tag input rejects suffixed tags.

## Single Apple Silicon executor

On the Apple Silicon agent [mac-tools.sh](mac-tools.sh) installs checksum-verified uv
and GitHub CLI in `~/.cache/vikingr-engine/tools-v1`, provisions Python 3.13 and SCons,
and selects an ARM64 .NET 10.0.405 SDK. It reuses the game pipeline's
ARM64 SDK when available. It downloads missing SDKs with SHA-512 verification. Keep one
Mac executor for this cache. The engine job sets its own PATH without changing other jobs.

Label the sole executor `vikingr-macos`. It needs Git, Xcode, Apple Virtualization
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
The ARM64 Linux editor and the Apple Silicon editor run the SDFGI smoke project. Linux x64
runs a version check under QEMU. Both cross targets get architecture and symbol
checks. Test Windows on Windows before rollout.

## Release

Push the pipeline changes to this fork before creating a new numbered tag.
Use **Build with Parameters**, select **Build new tag** and enter the tag as
`ENGINE_TAG` (starting with `4.8-stable-vikingr.6`). The standalone job is manual.
Tag creation alone does not schedule compilation. Version .5 is reserved for the
existing M1 trial binaries. The trial commit and fork revision `024040b4d5`
have identical Git trees.
Jenkins archives each group as it finishes. After all four editors and the export
templates pass verification, one publish stage creates the GitHub release with
one `engine.json` and one `SHA512SUMS` for the five ZIPs. A failed build blocks publication.
Never move an existing release tag.

After publication, the game job can consume templates.zip and engine.json in
`~/.cache/vikingr-engine/releases/<tag>/`. Use a new tag for replacement builds.
