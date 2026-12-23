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
Ordinary branch pushes skip Godot's full upstream build matrix. The [release workflow](../../.github/workflows/vikingr.yml)
runs on version tags. It builds native Linux and macOS x64 and arm64 editors and Windows x64.
Each job verifies the official .NET ZIP against [base.json](base.json), replaces the editor,
and checks C# registration and the SDFGI method headlessly. Windows also replaces the console
wrapper. macOS uses an ad hoc signature. These are editor builds only.

All five jobs must pass before publication. Download the release's engine.json into the
Vikingr game repository at Code/Tools/Launcher/engine.json, review the repository, tag and
SHA512SUMS, then commit that pin. The workflow only writes to the engine fork.

For local testing with Python 3.11+ and a compiled Linux editor, run from the engine root.

```sh
python3 misc/vikingr/release.py package linux-x64 bin/godot.linuxbsd.editor.x86_64.mono
```

Pass `--archive /path/to/official.zip` to reuse an upstream download. Output goes to dist/.
When upgrading the engine, update the upstream package pins and tag pattern together.
Changes to managed bindings or native interop may require rebuilding the matching assemblies.
