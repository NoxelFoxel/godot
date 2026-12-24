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


def check_binary(path, windows, engine=True):
    with path.open("rb") as stream:
        header = stream.read(64)
        if windows:
            stream.seek(int.from_bytes(header[60:64], "little"))
            valid = header.startswith(b"MZ") and stream.read(6) == b"PE\0\0\x64\x86"
        else:
            valid = header.startswith(b"\x7fELF\x02\x01") and header[18:20] == b"\x3e\0"
    if not valid:
        raise ValueError(f"Wrong executable architecture: {path}")
    if engine:
        data = path.read_bytes()
        if b"viewport_set_sdfgi_origin_offset" not in data or b"CSharpScript" not in data:
            raise ValueError(f"Missing Vikingr .NET engine symbols: {path}")


DLLS = ("D3D12Core", "d3d12SDKLayers")


def template(rid, mode, native):
    windows = rid == "win-x64"
    check_binary(native, windows)
    name = f"windows_{mode}_x86_64.exe" if windows else f"linux_{mode}.x86_64"
    with zipfile.ZipFile(DIST / "templates.zip", "a", zipfile.ZIP_DEFLATED, compresslevel=2) as bundle:
        bundle.write(native, name)
        if windows:
            wrapper = native.with_suffix(".console.exe")
            check_binary(wrapper, True, False)
            bundle.write(wrapper, f"windows_{mode}_x86_64.console.exe")
            if mode == "debug":
                for dll in DLLS:
                    bundle.write(native.parent / f"{dll}.dll", f"{dll}.x86_64.dll")


def check_bundle(archive):
    expected = [f"{dll}.x86_64.dll" for dll in DLLS]
    for mode in ("debug", "release"):
        expected.extend([f"linux_{mode}.x86_64", f"windows_{mode}_x86_64.exe",
                         f"windows_{mode}_x86_64.console.exe"])
    with zipfile.ZipFile(archive) as bundle:
        if sorted(bundle.namelist()) != sorted(expected) or bundle.testzip():
            raise ValueError("Invalid export template archive")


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
        if rid in ("linux-x64", "win-x64"):
            check_binary(editor, rid == "win-x64")
            if rid == "linux-x64":
                subprocess.run(["qemu-x86_64", "-L", "/usr/x86_64-linux-gnu", editor, "--version"],
                               check=True, timeout=90)
            else:
                check_binary(native.with_suffix(".console.exe"), True, False)
        else:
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
    expected = set(targets)
    if not mac:
        expected.add("templates")
        archive = DIST / "templates.zip"
        if not archive.is_file():
            raise ValueError("Missing patched export templates")
        check_bundle(archive)
        checksum = digest(archive)
        release["templates"] = dict(asset=archive.name, sha512=checksum)
        sums.append(f"{checksum}  {archive.name}\n")
    if {p.stem for p in DIST.glob("*.zip")} != expected:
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
