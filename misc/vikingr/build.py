"""Build one .NET editor on a persistent Jenkins agent, then smoke test it."""

import argparse
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import release

MVK_VERSION = "v1.4.2"
MVK_SHA256 = "f95765a6229cb7b915990a2890ce12ebe36a730b021545d3d52ae69ce4c4024e"
TARGETS = {
    "linux-x64": ("linuxbsd", "x86_64", []),
    "linux-arm64": ("linuxbsd", "arm64", []),
    "win-x64": ("windows", "x86_64", ["msvc_version=14.5"]),
    "osx-x64": ("macos", "x86_64", ["metal=no"]),
    "osx-arm64": ("macos", "arm64", []),
}


def run(*args):
    subprocess.run(args, check=True)


def cache_for(rid):
    root = Path(os.getenv("VIKINGR_ENGINE_CACHE_ROOT", "~/.cache/vikingr-engine")).expanduser().resolve()
    if root.is_relative_to(Path.cwd().resolve()):
        raise ValueError("Set VIKINGR_ENGINE_CACHE_ROOT outside the checkout")
    cache = root / rid
    cache.mkdir(parents=True, exist_ok=True)
    return cache


def download(url, output, algorithm, expected):
    def valid(path):
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, algorithm).hexdigest() == expected

    if output.is_file() and valid(output):
        return
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        part = Path(tmp) / output.name
        run("curl", "-fsSL", "--retry", "3", "-o", part, url)
        if not valid(part):
            raise ValueError(f"Checksum mismatch for {output.name}")
        part.replace(output)


def moltenvk(cache):
    archive = cache / f"MoltenVK-{MVK_VERSION}.tar"
    download(f"https://github.com/KhronosGroup/MoltenVK/releases/download/{MVK_VERSION}/MoltenVK-macos.tar",
             archive, "sha256", MVK_SHA256)
    folder = Path("bin/build_deps")
    folder.mkdir(parents=True, exist_ok=True)
    run("tar", "-xf", archive, "-C", folder)
    sdk = folder.resolve() / "MoltenVK/MoltenVK/static/MoltenVK.xcframework"
    run("lipo", sdk / "macos-arm64_x86_64/libMoltenVK.a", "-verify_arch", "x86_64", "arm64")
    return f"vulkan_sdk_path={sdk}"


def scons_args(rid, cache):
    target, arch, flags = TARGETS[rid]
    limit = int(os.getenv("VIKINGR_CACHE_GIB", "12"))
    if limit < 1:
        raise ValueError("VIKINGR_CACHE_GIB must be positive")
    args = [
        f"platform={target}", f"arch={arch}", "target=editor", "module_mono_enabled=yes",
        "optimize=speed_trace", "debug_symbols=no", *flags,
        f"cache_path={cache / 'scons'}", f"cache_limit={limit}",
    ]
    if os.getenv("VIKINGR_BUILD_JOBS"):
        jobs = int(os.environ["VIKINGR_BUILD_JOBS"])
        if jobs < 1:
            raise ValueError("VIKINGR_BUILD_JOBS must be positive")
        args.append(f"-j{jobs}")
    return args


def build(rid):
    target, arch, _ = TARGETS[rid]
    system = {"linuxbsd": "Linux", "macos": "Darwin", "windows": "Windows"}[target]
    cpu = {"amd64": "x86_64", "aarch64": "arm64"}.get(platform.machine().lower(), platform.machine().lower())
    if platform.system() != system or (cpu != arch and (rid, cpu) != ("osx-x64", "arm64")):
        raise RuntimeError(f"Cannot build and test {rid} on {platform.system()} {cpu}")
    if rid == "osx-x64" and cpu == "arm64":
        run("arch", "-x86_64", "/usr/bin/true")  # Check Rosetta before compiling.
    run("dotnet", "--version")
    cache = cache_for(rid)
    args = scons_args(rid, cache)
    os.environ.update(BUILD_NAME="vikingr", PYTHONIOENCODING="utf8")
    if target == "windows":
        os.environ["SCONS_CACHE_MSVC_CONFIG"] = "true"
        run(sys.executable, "misc/scripts/install_d3d12_sdk_windows.py")
    if target == "macos":
        args.extend(["vulkan=yes", moltenvk(cache)])
    if target != "linuxbsd":
        run(sys.executable, "misc/scripts/install_angle.py")
    run(sys.executable, "misc/scripts/install_accesskit.py")
    run(sys.executable, "-m", "SCons", *args)

    spec = release.BASE["platforms"][rid]
    archive = cache / spec["asset"]
    url = f"https://github.com/{release.BASE['repository']}/releases/download/{release.BASE['tag']}/{archive.name}"
    download(url, archive, "sha512", spec["sha512"])
    ext = ".exe" if target == "windows" else ""
    release.package(rid, Path(f"bin/godot.{target}.editor.{arch}.mono{ext}"), archive)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rid", choices=TARGETS)
    build(parser.parse_args().rid)
