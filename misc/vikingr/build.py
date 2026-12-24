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
    "linux-x64": ("linuxbsd", "x86_64", ["CC=x86_64-linux-gnu-gcc", "CXX=x86_64-linux-gnu-g++", "LINK=x86_64-linux-gnu-g++"]),
    "linux-arm64": ("linuxbsd", "arm64", []),
    "win-x64": ("windows", "x86_64", ["use_mingw=yes", "use_llvm=yes", "d3d12=yes"]),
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


def scons_args(rid, cache, kind="editor"):
    target, arch, flags = TARGETS[rid]
    limit = int(os.getenv("VIKINGR_CACHE_GIB", "12"))
    if limit < 1:
        raise ValueError("VIKINGR_CACHE_GIB must be positive")
    args = [
        f"platform={target}", f"arch={arch}", f"target={kind}", "module_mono_enabled=yes",
        "optimize=speed_trace", "debug_symbols=no", *flags,
        f"cache_path={cache / 'scons'}", f"cache_limit={limit}",
    ]
    if os.getenv("VIKINGR_BUILD_JOBS"):
        jobs = int(os.environ["VIKINGR_BUILD_JOBS"])
        if jobs < 1:
            raise ValueError("VIKINGR_BUILD_JOBS must be positive")
        args.append(f"-j{jobs}")
    return args


def toolchain(cache, name, url, algorithm, checksum):
    root = cache / name
    if not root.is_dir():
        archive = cache / url.rsplit("/", 1)[1]
        download(url, archive, algorithm, checksum)
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            args = ["tar", "-xf", archive, "-C", tmp]
            if name.startswith("llvm"):
                args.append("--strip-components=1")
            run(*args)
            Path(tmp).rename(root)
    return root


def prepare(rid, cache):
    if rid.startswith("osx"):
        if rid == "osx-x64":
            run("arch", "-x86_64", "/usr/bin/true")
        run("dotnet", "--version")
        for dep in ("angle", "accesskit"):
            run(sys.executable, f"misc/scripts/install_{dep}.py")
        return ["vulkan=yes", moltenvk(cache)]
    if rid == "win-x64":
        sdk = toolchain(cache, "llvm-mingw-20261215",
                        "https://github.com/mstorsjo/llvm-mingw/releases/download/20261215/"
                        "llvm-mingw-20261215-ucrt-ubuntu-22.04-aarch64.tar.xz", "sha256",
                        "8285046ceb5fb848bcdb8db2bdaef075725453b128ab339f8d4498140dd62eb5")
        os.environ["PATH"] = f"{sdk}/bin:" + os.environ["PATH"]
        os.environ["MINGW_PREFIX"] = str(sdk)
        run("x86_64-w64-mingw32-clang", "--version")
        for dep in ("d3d12_sdk_windows", "angle"):
            run(sys.executable, f"misc/scripts/install_{dep}.py")
        return [f"mingw_prefix={sdk}"]
    if rid == "linux-arm64":
        sdk = toolchain(cache, "dotnet-10.0.405",
                        "https://builds.dotnet.microsoft.com/dotnet/Sdk/10.0.405/dotnet-sdk-10.0.405-linux-arm64.tar.gz",
                        "sha512", "edd11c67120c01ca567547f5eaf018fbff6dad7f3bf09b2528b81f4e52c99aec"
                        "931be3a486552578b988937ef3fabf7a097e9d9fdc91473c79503ae3cee8d7bb")
        os.environ["DOTNET_ROOT"] = str(sdk)
        os.environ["PATH"] = f"{sdk}:" + os.environ["PATH"]
        run("dotnet", "--version")
    else:
        tools = cache / "cross-bin"
        tools.mkdir(exist_ok=True)
        for name in ("as", "ar", "ranlib", "objcopy", "strip"):
            if not (tools / name).exists():
                (tools / name).symlink_to(f"/usr/bin/x86_64-linux-gnu-{name}")
        os.environ["PATH"] = f"{tools}:" + os.environ["PATH"]
        run("x86_64-linux-gnu-g++", "--version")
    return []


def build(rid):
    target, arch, _ = TARGETS[rid]
    host = "Darwin" if target == "macos" else "Linux"
    if platform.system() != host or platform.machine() not in ("arm64", "aarch64"):
        raise RuntimeError(f"{rid} requires {host} on ARM64")
    cache = cache_for(rid)
    os.environ.update(BUILD_NAME="vikingr", PYTHONIOENCODING="utf8")
    extra = prepare(rid, cache)
    suffix = "llvm.mono.exe" if target == "windows" else "mono"
    kinds = ["editor"]
    if rid in ("linux-x64", "win-x64"):
        kinds += ["template_debug", "template_release"]
    for kind in kinds:
        print(f"Building {rid} {kind}", flush=True)
        run(sys.executable, "-m", "SCons", *scons_args(rid, cache, kind), *extra)
        native = Path(f"bin/godot.{target}.{kind}.{arch}.{suffix}")
        if kind == "editor":
            spec = release.BASE["platforms"][rid]
            archive = cache / spec["asset"]
            url = f"https://github.com/{release.BASE['repository']}/releases/download/{release.BASE['tag']}/{archive.name}"
            download(url, archive, "sha512", spec["sha512"])
            release.package(rid, native, archive)
        else:
            release.template(rid, kind.removeprefix("template_"), native)
        # Keep the SCons cache outside the disposable object tree.
        if Path("bin/obj").is_dir():
            shutil.rmtree("bin/obj")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rid", choices=TARGETS)
    build(parser.parse_args().rid)
