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

    def test_complete_release(self):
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
        tag = "4.8-stable-vikingr.5"
        with self.assertRaisesRegex(ValueError, "Expected exactly"):
            release.manifest(tag, "NoxelFoxel/godot")
        self.build("osx-arm64")
        release.manifest(tag, "NoxelFoxel/godot")
        pin = json.loads((self.dist / "engine.json").read_text())
        self.assertEqual(pin["tag"], tag)
        self.assertEqual(set(pin["platforms"]), {"linux-x64", "linux-arm64", "win-x64", "osx-arm64"})
        sums = (self.dist / "SHA512SUMS").read_text().splitlines()
        self.assertEqual(len(sums), 5)
        for rid in [*release.BASE["platforms"], "templates"]:
            checksum = release.digest(self.dist / f"{rid}.zip")
            package = pin["templates"] if rid == "templates" else pin["platforms"][rid]
            self.assertEqual(package["sha512"], checksum)
            self.assertIn(f"{checksum}  {rid}.zip", sums)

    def test_reject_platform_tag(self):
        with self.assertRaisesRegex(ValueError, "Expected a release tag"):
            release.manifest("4.8-stable-vikingr.5-osx-arm64", "NoxelFoxel/godot")


if __name__ == "__main__":
    unittest.main()
