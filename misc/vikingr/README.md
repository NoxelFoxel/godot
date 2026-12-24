# Vikingr editor releases

The `vikingr` branch starts at Godot `4.8-stable` (6b1d9928daae3867beddb1110a99468b4b09cf34).
Its rendering server exposes `viewport_set_sdfgi_origin_offset`. Vikingr calls it by name so
the project can keep using the official 4.8 GodotSharp assemblies and NuGet packages.

Enable Actions in the fork before pushing a new release tag. Push the branch, then tag
the exact commit to ship. For example, for the first release run the following from this checkout.

```sh
git push -u origin vikingr
git tag 4.8-stable-vikingr.1 vikingr
git push origin refs/tags/4.8-stable-vikingr.1
```

Increment the final number for each release. Keep published tags and assets immutable.
Ordinary branch pushes skip Godot's full upstream build matrix. The [Windows and Linux workflow](../../.github/workflows/vikingr.yml)
and [macOS workflow](../../.github/workflows/vikingr-macos.yml) start independently on the same numbered tag.
Both use the [shared build and publish workflow](../../.github/workflows/vikingr-release.yml).
Each job verifies the official .NET ZIP against [base.json](base.json), replaces the editor,
and checks C# registration and the SDFGI method headlessly. Windows also replaces the console
wrapper. macOS uses an ad hoc signature. These are editor builds only.

Windows x64 and both Linux architectures publish together under the numbered tag with
`engine.json`. Each Mac publishes independently using a tag created automatically at the
same commit with an `-osx-x64` or `-osx-arm64` suffix and a corresponding
`engine-osx-x64.json` or `engine-osx-arm64.json` manifest. The Mac releases leave
GitHub's latest release selection to Windows and Linux.

Review each release's manifest and SHA512SUMS, then copy the manifest to the same filename
under Code/Tools/Launcher in Vikingr and commit it. Leave pins for unavailable releases
unchanged. Retry failed Mac jobs in the macOS workflow without retagging the main release.

For local testing with Python 3.11+ and a compiled Linux editor, run from the engine root.

```sh
python3 misc/vikingr/release.py package linux-x64 bin/godot.linuxbsd.editor.x86_64.mono
```

Pass `--archive /path/to/official.zip` to reuse an upstream download. Output goes to dist/.
When upgrading the engine, update the upstream package pins and tag pattern together.
Changes to managed bindings or native interop may require rebuilding the matching assemblies.
