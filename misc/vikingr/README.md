# Vikingr editor releases on Jenkins

The `vikingr` branch starts at Godot `4.8-stable` (6b1d9928daae3867beddb1110a99468b4b09cf34).
Its rendering server exposes `viewport_set_sdfgi_origin_offset`. Vikingr calls it by name so
the project can use the official 4.8 GodotSharp assemblies and NuGet packages.

## One-time setup

Use a **separate Multibranch Pipeline** for `https://github.com/NoxelFoxel/godot.git`.
Use the [root Jenkinsfile](../../Jenkinsfile) and a public read-only checkout. Enable tag
discovery only, with the regular expression filter `^4\.8-stable-vikingr\.[1-9][0-9]*$`.
Disable branch, fork and pull request discovery. Use the **Tags** strategy from
[Basic Branch Build Strategies](https://plugins.jenkins.io/basic-branch-build-strategies/)
and periodic scans (for example every 5 minutes) or a GitHub webhook. Older tags
without the Jenkinsfile will be skipped. Use a short Windows workspace path.

Only trusted maintainers should be allowed to create release tags. The pipeline executes
the tagged source. Restrict its Jenkins folder and agents to trusted jobs. Bind a
folder-scoped **Secret text** credential with ID `vikingr-engine-releases` for GitHub CLI,
limited to this fork with Contents read/write. Keep the token out of Git and agent
environment settings. Only the publication steps bind it. A Mac release creates its own
tag at the original commit. These suffixed tags do not match the discovery filter.

## Agents

Provide Git, curl, Python 3.11+ with SCons 4.11.1 and .NET 10 SDK on each node.
Use `python3` on Unix and `python` on Windows. Use a dedicated Python environment on
the service account's PATH. Install its build dependencies once with
`python -m pip install scons==4.11.1 "zstandard; python_version < '3.14'"`.
Install GitHub CLI on Linux x64 and the Macs. Stashes transfer three large ZIPs for
the Windows/Linux publication step. Size the Jenkins artifact storage accordingly.

| Default Jenkins label | Editors | Additional prerequisites |
| --- | --- | --- |
| `vikingr-macos` | Apple Silicon and Intel | Apple Silicon Mac with Xcode, macOS SDK, accepted Xcode license, Rosetta 2 and x64 .NET for Intel testing |
| `vikingr-win-x64` | Windows x64 | Visual Studio 2026 C++ tools, MSVC 14.5 and Windows SDK for the prebuilt ANGLE libraries |
| `vikingr-linux-x64` | Linux x64 | Native Linux with GCC, G++, pkg-config, Wayland scanner, libxkbcommon and fontconfig development headers |
| `vikingr-linux-arm64` | Linux arm64 | Same Linux prerequisites in an ARM64 VM or on ARM64 hardware |

One M1 executor can build both Macs sequentially. A Linux ARM64 VM needs its own
Jenkins agent. Windows and Linux x64 jobs need matching agents for native smoke tests.
To reuse existing labels set global Jenkins variables `VIKINGR_OSX_X64_LABEL`,
`VIKINGR_OSX_ARM64_LABEL`, `VIKINGR_WIN_X64_LABEL`, `VIKINGR_LINUX_X64_LABEL` or
`VIKINGR_LINUX_ARM64_LABEL`. Assign one executor per build machine to avoid concurrent
changes to shared SDK installations. Keep the normal game export pipeline separate.

## Persistent caches

[build.py](build.py) passes Godot's `cache_path` and `cache_limit` to SCons on every
platform. The default cache is `~/.cache/vikingr-engine/<rid>/scons` on the agent
under its service account. It survives clean checkouts and new tag workspaces.
Set `VIKINGR_ENGINE_CACHE_ROOT` to a persistent local volume outside the checkout.
Keep separate volumes for distinct machines and toolchains. Change the root after a
compiler or SDK upgrade to force a cold build. `VIKINGR_CACHE_GIB` sets the SCons
limit per architecture (default 12 GiB). Reserve extra space for working files,
verified upstream archives and MoltenVK. `VIKINGR_BUILD_JOBS` can cap compilation
parallelism, otherwise Godot selects it. No cache directories go into releases.

## Shipping

Push the branch first, then create and push a new tag such as `4.8-stable-vikingr.5`
on the desired commit. Keep tags immutable. Jenkins checks out the same revision on
each agent. [release.py](release.py) replaces the native editor in the matching
[checksum-pinned .NET ZIP](base.json), signs the Mac app ad hoc, and smoke tests
C# registration and the SDFGI method. Windows also replaces the console wrapper.

Windows x64 and both Linux architectures publish together on GitHub under the numbered
tag with `engine.json`. Each Mac publishes independently with an `-osx-x64` or
`-osx-arm64` suffix and a corresponding `engine-osx-x64.json` or `engine-osx-arm64.json`.
A Mac failure can mark the Jenkins run failed but does not prevent the desktop release.
Rebuilding the tag preserves published releases. For a changed commit use a new number.

Review SHA512SUMS and the corresponding manifest on GitHub, then copy that manifest to
the same filename under Code/Tools/Launcher in Vikingr and commit it. Leave pins for
unavailable releases unchanged. These are editor builds only.

Run `python3 -m unittest discover -s misc/vikingr` for offline checks or
`python3 misc/vikingr/build.py linux-x64` from the engine root for a local Linux build.
