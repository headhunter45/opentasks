"""Tests for running the requested / configured Open Tasks version (6c3bcb)."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from release_helpers import build_marked_zipapp, publish_release  # noqa: E402

from ot.launcher import requested_version  # noqa: E402


class TestRequestedVersionParsing(unittest.TestCase):
    def test_parses_init_and_upgrade_versions(self):
        self.assertEqual(requested_version(["init", "--version", "0.2.0"]), "0.2.0")
        self.assertEqual(requested_version(["-C", "p", "upgrade", "-v", "v1.0.0"]), "1.0.0")
        self.assertEqual(requested_version(["--width", "80", "upgrade", "--version=1.2.3"]), "1.2.3")
        self.assertIsNone(requested_version(["init"]))
        self.assertIsNone(requested_version(["task", "list", "--version", "1.0.0"]))
        self.assertIsNone(requested_version(["--version"]))


class _ReleaseTestBase(unittest.TestCase):
    """Simulated GitHub Releases, isolated ~/.ot, and a 0.1.0 global launcher."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.releases = self.tmp / "releases"
        publish_release(self.releases, "0.2.0")
        self.global_ot = self.tmp / "global-bin" / "ot"
        build_marked_zipapp(self.global_ot, "0.1.0")
        self.env = dict(os.environ)
        self.env.pop("PYTHONPATH", None)
        self.env["OT_USER_HOME"] = str(self.tmp / "home")
        self.env["OT_RELEASE_BASE_URL"] = self.releases.as_uri()
        self.env["OT_DISABLE_SOURCE_FALLBACK"] = "1"
        # Never let a test touch the real ~/.local/bin/ot.
        self.env["OT_LAUNCHER_PATH"] = str(self.global_ot)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_cmd(self, argv, cwd):
        return subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True, env=self.env)

    def ot(self, *args, cwd=None):
        return self.run_cmd([sys.executable, str(self.global_ot), *args], cwd or self.tmp)

    def init_project(self, name="proj"):
        proj = self.tmp / name
        proj.mkdir()
        res = self.ot("init", str(proj), cwd=proj)
        self.assertEqual(res.returncode, 0, res.stderr)
        return proj

    def set_config_version(self, proj, version):
        cfg_file = proj / ".ot" / "config.json"
        cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
        cfg["system"]["toolVersion"] = version
        cfg_file.write_text(json.dumps(cfg, indent=2), encoding="utf-8")


class TestVersionDispatch(_ReleaseTestBase):
    def test_init_version_outside_project_runs_requested_version(self):
        proj = self.tmp / "fresh"
        proj.mkdir()
        res = self.ot("init", str(proj), "--version", "0.2.0", cwd=proj)
        self.assertEqual(res.returncode, 0, f"{res.stdout}\n{res.stderr}")
        # The 0.2.0 release itself wrote the wrappers.
        self.assertIn("# built-by 0.2.0", (proj / "oat").read_text(encoding="utf-8"))
        self.assertIn("rem built-by 0.2.0", (proj / "oat.bat").read_text(encoding="utf-8"))
        self.assertTrue((self.tmp / "home" / "versions" / "0.2.0" / "ot.zipapp").is_file())

    def test_init_with_unavailable_version_fails(self):
        proj = self.tmp / "fresh"
        proj.mkdir()
        res = self.ot("init", str(proj), "--version", "0.9.9", cwd=proj)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("0.9.9", res.stderr)
        self.assertFalse((proj / ".ot").exists())

        res = self.ot("init", str(proj), "--version", "banana", cwd=proj)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("not a valid", res.stderr)

    def test_missing_configured_version_is_downloaded_and_run(self):
        proj = self.init_project()
        self.set_config_version(proj, "0.2.0")
        for argv in ([sys.executable, str(self.global_ot), "version"], [str(proj / "oat"), "version"]):
            shutil.rmtree(proj / ".ot" / "bin" / "0.2.0", ignore_errors=True)
            res = self.run_cmd(argv, proj)
            self.assertEqual(res.returncode, 0, res.stderr)
        res = self.ot("task", "list", cwd=proj)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertTrue((proj / ".ot" / "bin" / "0.2.0" / "ot.zipapp").is_file())

    def test_unavailable_or_invalid_configured_version_fails_consistently(self):
        proj = self.init_project()
        for bad, expected in (("0.9.9", "0.9.9"), ("banana", "not a valid version")):
            self.set_config_version(proj, bad)
            for argv in (
                [sys.executable, str(self.global_ot), "task", "list"],
                [str(proj / "oat"), "task", "list"],
            ):
                res = self.run_cmd(argv, proj)
                self.assertEqual(res.returncode, 1, f"{argv}: {res.stdout}\n{res.stderr}")
                self.assertIn(expected, res.stderr)
                self.assertNotIn("Traceback", res.stderr)
            # The global launcher still reports versions so the project can be diagnosed.
            self.assertEqual(self.ot("version", cwd=proj).returncode, 0)

    def test_upgrade_repairs_invalid_configured_version(self):
        proj = self.init_project()
        self.set_config_version(proj, "banana")
        res = self.ot("upgrade", "--version", "0.2.0", cwd=proj)
        self.assertEqual(res.returncode, 0, f"{res.stdout}\n{res.stderr}")
        self.assertEqual(self.ot("task", "list", cwd=proj).returncode, 0)

    def test_upgrade_writes_target_versions_wrappers(self):
        """afeaba: a project upgraded via ./oat gets the *target* release's oat / oat.bat."""
        publish_release(self.releases, "0.3.0")
        proj = self.tmp / "proj"
        proj.mkdir()
        self.assertEqual(self.ot("init", str(proj), "--version", "0.2.0", cwd=proj).returncode, 0)
        (proj / "otw").write_text("#!/bin/sh\n", encoding="utf-8")
        self.assertIn("# built-by 0.2.0", (proj / "oat").read_text(encoding="utf-8"))

        res = self.run_cmd([str(proj / "oat"), "upgrade", "--version", "0.3.0"], proj)
        self.assertEqual(res.returncode, 0, f"{res.stdout}\n{res.stderr}")
        self.assertIn("# built-by 0.3.0", (proj / "oat").read_text(encoding="utf-8"))
        self.assertIn("rem built-by 0.3.0", (proj / "oat.bat").read_text(encoding="utf-8"))
        self.assertFalse((proj / "otw").exists())
        cfg = json.loads((proj / ".ot" / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg["system"]["toolVersion"], "0.3.0")

        # Re-running at the same version repairs missing wrappers and binary.
        (proj / "oat.bat").unlink()
        shutil.rmtree(proj / ".ot" / "bin" / "0.3.0")
        res = self.ot("upgrade", "--version", "0.3.0", cwd=proj)
        self.assertEqual(res.returncode, 0, f"{res.stdout}\n{res.stderr}")
        self.assertIn("already on version 0.3.0", res.stdout)
        self.assertIn("rem built-by 0.3.0", (proj / "oat.bat").read_text(encoding="utf-8"))
        self.assertTrue((proj / ".ot" / "bin" / "0.3.0" / "ot.zipapp").is_file())

    def test_upgrade_with_unavailable_version_fails(self):
        proj = self.init_project()
        res = self.ot("upgrade", "--version", "0.9.9", cwd=proj)
        self.assertEqual(res.returncode, 1)
        self.assertIn("0.9.9", res.stderr)


class TestGlobalLauncherUpgrade(_ReleaseTestBase):
    """54dbcc: `ot upgrade` updates the global launcher (never downgrading it)."""

    def launcher_version(self):
        from ot.packaging import read_zipapp_version
        return read_zipapp_version(self.global_ot)

    def test_project_upgrade_updates_global_launcher(self):
        proj = self.init_project()
        res = self.ot("upgrade", "--version", "0.2.0", cwd=proj)
        self.assertEqual(res.returncode, 0, f"{res.stdout}\n{res.stderr}")
        self.assertEqual(self.launcher_version(), "0.2.0")
        self.assertIn("Updated global launcher", res.stdout)
        self.assertTrue(os.access(self.global_ot, os.X_OK))

    def test_no_launcher_flag_skips_update(self):
        proj = self.init_project()
        res = self.ot("upgrade", "--version", "0.2.0", "--no-launcher", cwd=proj)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.launcher_version(), "0.1.0")

    def test_upgrade_outside_project_updates_only_launcher(self):
        outside = self.tmp / "outside"
        outside.mkdir()
        res = self.ot("upgrade", "--version", "0.2.0", cwd=outside)
        self.assertEqual(res.returncode, 0, f"{res.stdout}\n{res.stderr}")
        self.assertEqual(self.launcher_version(), "0.2.0")
        self.assertFalse((outside / ".ot").exists())

        res = self.ot("upgrade", "--version", "0.2.0", "--dry-run", cwd=outside)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("already v0.2.0", res.stdout)

    def test_never_downgrades_launcher(self):
        proj = self.init_project()
        build_marked_zipapp(self.global_ot, "0.3.0")
        res = self.ot("upgrade", "--version", "0.2.0", cwd=proj)
        self.assertEqual(res.returncode, 0, f"{res.stdout}\n{res.stderr}")
        self.assertEqual(self.launcher_version(), "0.3.0")
        self.assertIn("newer v0.3.0", res.stdout)

    def test_non_zipapp_launcher_left_alone(self):
        proj = self.init_project()
        script = self.tmp / "pip-bin" / "ot"
        script.parent.mkdir()
        script.write_text("#!/bin/sh\nexec python3 -m ot \"$@\"\n", encoding="utf-8")
        self.env["OT_LAUNCHER_PATH"] = str(script)
        res = self.ot("upgrade", "--version", "0.2.0", cwd=proj)
        self.assertEqual(res.returncode, 0, f"{res.stdout}\n{res.stderr}")
        self.assertIn("not an Open Tasks zipapp", res.stdout)
        self.assertTrue(script.read_text(encoding="utf-8").startswith("#!/bin/sh"))


if __name__ == "__main__":
    unittest.main()
