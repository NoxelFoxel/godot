"""Package a native editor with the checksum-pinned Godot 4.8 .NET distribution."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

BASE = json.loads(Path(__file__).with_name("base.json").read_text())
DIST = Path("dist")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha512").hexdigest()


def smoke(editor):
    with tempfile.TemporaryDirectory() as project:
        Path(project, "project.godot").write_text("config_version=5\n")
        Path(project, "check.gd").write_text("""extends SceneTree

func _initialize():
    var method = &"viewport_set_sdfgi_origin_offset"
    if not ClassDB.class_exists("CSharpScript") or not RenderingServer.has_method(method):
        quit(1)
        return
    RenderingServer.call(method, root.get_viewport_rid(), Vector3(2048, 0, 0))
    FileAccess.open("res://success", FileAccess.WRITE).close()
    quit()
""")
        result = subprocess.run(
            [editor, "--headless", "--log-file", str(Path(project, "log.txt")), "--path", project, "--script", "res://check.gd"],
            capture_output=True, timeout=90,
        )
        print(result.stdout.decode(errors="replace"), result.stderr.decode(errors="replace"))
        result.check_returncode()
        if not Path(project, "success").exists():
            raise RuntimeError("Editor did not complete the SDFGI smoke test")


def package(rid, native, archive):
    spec = BASE["platforms"][rid]
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        if archive is None:
            archive = root / "base.zip"
            url = f"https://github.com/{BASE['repository']}/releases/download/{BASE['tag']}/{spec['asset']}"
            subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", archive, url], check=True)
        if digest(archive) != spec["sha512"]:
            raise ValueError(f"Incorrect upstream archive for {rid}")

        editor = root / spec["executable"]
        folder = Path(spec["executable"]).parts[0]
        if rid.startswith("osx"):
            subprocess.run(["ditto", "-x", "-k", archive, root], check=True)
        else:
            shutil.unpack_archive(archive, root)
        if not editor.is_file() or not list(root.rglob("GodotSharp.dll")):
            raise ValueError("Unexpected upstream .NET package layout")
        editor.unlink()  # Replace the inode as well as the bytes for macOS code signing.
        shutil.copy2(native, editor)
        if rid.startswith("win"):
            shutil.copy2(native.with_suffix(".console.exe"), editor.with_name(editor.stem + "_console.exe"))
        if rid.startswith("osx"):
            subprocess.run(["codesign", "--force", "--deep", "--sign", "-", root / folder], check=True)
        smoke(editor)
        DIST.mkdir(exist_ok=True)
        shutil.make_archive(str(DIST / rid), "zip", root, folder)


def manifest(tag, repository):
    match = re.fullmatch(r"4\.8-stable-vikingr\.[1-9][0-9]*(?:-(osx-x64|osx-arm64))?", tag)
    if not match:
        raise ValueError("Expected a release tag such as 4.8-stable-vikingr.1")
    release = {"repository": repository, "tag": tag, "platforms": {}}
    sums = []
    mac = match.group(1)
    targets = (mac,) if mac else ("linux-x64", "linux-arm64", "win-x64")
    if {p.stem for p in DIST.glob("*.zip")} != set(targets):
        raise ValueError(f"Expected exactly these editor archives for {tag}: {targets}")
    for rid in targets:
        spec = BASE["platforms"][rid]
        archive = DIST / f"{rid}.zip"
        with zipfile.ZipFile(archive) as package_zip:
            package_zip.getinfo(spec["executable"])
        checksum = digest(archive)
        release["platforms"][rid] = dict(asset=archive.name, executable=spec["executable"], sha512=checksum)
        sums.append(f"{checksum}  {archive.name}\n")
    (DIST / "SHA512SUMS").write_text("".join(sums))
    pin = f"engine-{mac}.json" if mac else "engine.json"
    (DIST / pin).write_text(json.dumps(release, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    build = commands.add_parser("package")
    build.add_argument("rid", choices=BASE["platforms"])
    build.add_argument("native", type=Path)
    build.add_argument("--archive", type=Path)
    build.set_defaults(func=package)
    publish = commands.add_parser("manifest")
    publish.add_argument("tag")
    publish.add_argument("repository")
    publish.set_defaults(func=manifest)
    args = vars(parser.parse_args())
    args.pop("func")(**args)
