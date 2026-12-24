import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import release


class ManifestTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dist = Path(temp.name)
        self.enterContext(patch.object(release, "DIST", self.dist))

    def build(self, *rids):
        for rid in rids:
            with zipfile.ZipFile(self.dist / f"{rid}.zip", "w") as archive:
                archive.writestr(release.BASE["platforms"][rid]["executable"], b"editor")

    def verify(self, suffix, targets):
        tag = "4.8-stable-vikingr.5" + suffix
        release.manifest(tag, "NoxelFoxel/godot")
        pin = json.loads((self.dist / f"engine{suffix}.json").read_text())
        self.assertEqual(pin["tag"], tag)
        self.assertEqual(set(pin["platforms"]), set(targets))
        sums = (self.dist / "SHA512SUMS").read_text().splitlines()
        self.assertEqual(len(sums), len(targets) + int(not suffix))
        if not suffix:
            self.assertEqual(pin["templates"]["sha512"], release.digest(self.dist / "templates.zip"))
        for rid in targets:
            checksum = release.digest(self.dist / f"{rid}.zip")
            self.assertEqual(pin["platforms"][rid]["sha512"], checksum)
            self.assertIn(f"{checksum}  {rid}.zip", sums)

    def test_desktop_requires_windows_and_linux_only(self):
        self.build("linux-x64", "linux-arm64")
        with self.assertRaises(ValueError):
            release.manifest("4.8-stable-vikingr.5", "NoxelFoxel/godot")
        self.build("win-x64")
        with self.assertRaisesRegex(ValueError, "Missing patched"):
            release.manifest("4.8-stable-vikingr.5", "NoxelFoxel/godot")
        linux = self.dist / "linux"
        win = self.dist / "win.exe"
        symbols = b"CSharpScript viewport_set_sdfgi_origin_offset"
        linux.write_bytes(b"\x7fELF\x02\x01" + bytes(12) + b"\x3e\0" + symbols)
        win.write_bytes(b"MZ" + bytes(58) + bytes([64, 0, 0, 0]) + b"PE\0\0\x64\x86" + symbols)
        win.with_suffix(".console.exe").write_bytes(win.read_bytes())
        for dll in release.DLLS:
            (self.dist / f"{dll}.dll").write_bytes(b"dll")
        for mode in ("debug", "release"):
            release.template("win-x64", mode, win)
            release.template("linux-x64", mode, linux)
        self.verify("", ["win-x64", "linux-x64", "linux-arm64"])

    def test_intel_mac_alone(self):
        self.build("osx-x64")
        self.verify("-osx-x64", ["osx-x64"])

    def test_apple_silicon_alone(self):
        self.build("osx-arm64")
        with self.assertRaises(ValueError):
            release.manifest("4.8-stable-vikingr.5-osx-x64", "NoxelFoxel/godot")
        self.verify("-osx-arm64", ["osx-arm64"])


if __name__ == "__main__":
    unittest.main()
