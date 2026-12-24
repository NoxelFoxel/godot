import os
from contextlib import ExitStack
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import build


class BuildTests(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.root = Path(cache.name).resolve()
        self.enterContext(patch.dict(os.environ, {"VIKINGR_ENGINE_CACHE_ROOT": str(self.root),
                                                 "VIKINGR_CACHE_GIB": "9", "VIKINGR_BUILD_JOBS": "3"}))

    def test_persistent_target_caches(self):
        self.assertEqual(set(build.TARGETS), set(build.release.BASE["platforms"]))
        for rid in build.TARGETS:
            cache = build.cache_for(rid)
            args = build.scons_args(rid, cache)
            self.assertIn(f"cache_path={self.root / rid / 'scons'}", args)
            self.assertIn("cache_limit=9", args)
            self.assertIn("-j3", args)
            self.assertIn("module_mono_enabled=yes", args)
            self.assertEqual(cache, build.cache_for(rid))

    def test_all_build_commands(self):
        for rid, (target, arch, _) in build.TARGETS.items():
            system = "Darwin" if target == "macos" else "Linux"
            cpu = "arm64" if system == "Darwin" else "aarch64"
            with self.subTest(rid=rid), ExitStack() as stack:
                stack.enter_context(patch.object(build.platform, "system", return_value=system))
                stack.enter_context(patch.object(build.platform, "machine", return_value=cpu))
                run = stack.enter_context(patch.object(build, "run"))
                stack.enter_context(patch.object(build, "download"))
                stack.enter_context(patch.object(build, "prepare", return_value=[]))
                template = stack.enter_context(patch.object(build.release, "template"))
                stack.enter_context(patch.object(build.shutil, "rmtree"))
                package = stack.enter_context(patch.object(build.release, "package"))
                build.build(rid)
                args = run.call_args.args
                self.assertIn(f"arch={arch}", args)
                self.assertIn(f"platform={target}", args)
                if rid == "win-x64":
                    self.assertIn("use_llvm=yes", args)
                    self.assertTrue(str(package.call_args.args[1]).endswith(".llvm.mono.exe"))
                if rid == "linux-x64":
                    self.assertIn("CXX=x86_64-linux-gnu-g++", args)
                if rid in ("linux-x64", "win-x64"):
                    self.assertEqual([c.args[1] for c in template.call_args_list], ["debug", "release"])
                    self.assertIn("target=template_release", args)
                else:
                    template.assert_not_called()
                if rid == "osx-x64":
                    self.assertIn("metal=no", args)
                self.assertEqual(package.call_args.args[0], rid)

    def test_cached_download_requires_valid_digest(self):
        asset = self.root / "editor.zip"
        asset.write_bytes(b"fixture")
        digest = build.release.digest(asset)
        with patch.object(build, "run", side_effect=RuntimeError("download needed")) as run:
            build.download("unused", asset, "sha512", digest)
            run.assert_not_called()
            asset.write_bytes(b"damaged")
            with self.assertRaisesRegex(RuntimeError, "download needed"):
                build.download("unused", asset, "sha512", digest)

    def test_wrong_agent_rejected(self):
        with patch.object(build.platform, "system", return_value="Darwin"), self.assertRaises(RuntimeError):
            build.build("win-x64")


if __name__ == "__main__":
    unittest.main()
