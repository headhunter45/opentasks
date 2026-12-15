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

    def test_upgrade_outside_project_updates_launcher_not_a_project(self):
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



class TestHighestLocalVersion(_ReleaseTestBase):
    """4c6380: outside a project, run the highest locally available version."""

    def seed_cache(self, version):
        build_marked_zipapp(self.tmp / "home" / "versions" / version / "ot.zipapp", version)

    def test_requested_version_includes_completion(self):
        self.assertEqual(requested_version(["completion", "bash", "--version", "0.4.1"]), "0.4.1")
        self.assertEqual(requested_version(["completion", "-v", "v0.5.0", "zsh"]), "0.5.0")

    def test_cached_versions_sorted_by_semver_precedence(self):
        from unittest import mock
        from ot.launcher import cached_versions

        for v in ("0.4.2", "0.5.0-rc.1", "0.10.0", "0.5.0", "banana"):
            (self.tmp / "home" / "versions" / v).mkdir(parents=True)
            (self.tmp / "home" / "versions" / v / "ot.zipapp").write_bytes(b"")
        (self.tmp / "home" / "versions" / "0.9.0").mkdir()  # no zipapp: ignored
        with mock.patch.dict(os.environ, {"OT_USER_HOME": str(self.tmp / "home")}):
            self.assertEqual(
                [v for v, _ in cached_versions()],
                ["0.10.0", "0.5.0", "0.5.0-rc.1", "0.4.2"],
            )

    def test_init_without_version_uses_highest_cached_version(self):
        self.seed_cache("0.2.0")
        self.seed_cache("0.3.0")
        proj = self.init_project()
        self.assertIn("# built-by 0.3.0", (proj / "oat").read_text(encoding="utf-8"))
        cfg = json.loads((proj / ".ot" / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg["system"]["toolVersion"], "0.3.0")

    def test_init_without_version_never_downloads(self):
        # 0.2.0 is published but not cached: the 0.1.0 launcher runs itself.
        proj = self.init_project()
        self.assertIn("# built-by 0.1.0", (proj / "oat").read_text(encoding="utf-8"))
        self.assertFalse((self.tmp / "home" / "versions").exists())

    def test_launcher_newer_than_cache_runs_itself(self):
        self.seed_cache("0.0.5")
        proj = self.init_project()
        self.assertIn("# built-by 0.1.0", (proj / "oat").read_text(encoding="utf-8"))

    def test_version_outside_project_shows_default(self):
        self.seed_cache("0.3.0")
        res = self.ot("version")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("Default version:    0.3.0", res.stdout)

    def test_completion_version_downloads_and_runs_it(self):
        publish_release(self.releases, "0.4.1")
        res = self.ot("completion", "bash", "--version", "0.4.1")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("complete -F _ot_completion", res.stdout)
        self.assertTrue((self.tmp / "home" / "versions" / "0.4.1" / "ot.zipapp").is_file())

    def test_completion_version_unavailable_or_too_old_fails(self):
        for version, expected in (("0.9.9", "0.9.9"), ("0.2.0", "requires Open Tasks 0.4.1")):
            res = self.ot("completion", "bash", "--version", version)
            self.assertEqual(res.returncode, 1, f"{res.stdout}\n{res.stderr}")
            self.assertIn(expected, res.stderr)
            self.assertNotIn("Traceback", res.stderr)


class TestGlobalDefaultVersion(_ReleaseTestBase):
    """fd30b0: system.toolVersion in ~/.ot/config.json picks the version outside a project."""

    def set_global_default(self, version):
        home = self.tmp / "home"
        home.mkdir(exist_ok=True)
        (home / "config.json").write_text(json.dumps({"system": {"toolVersion": version}}), encoding="utf-8")

    def seed_cache(self, version):
        build_marked_zipapp(self.tmp / "home" / "versions" / version / "ot.zipapp", version)

    def test_global_default_is_downloaded_and_used_for_init(self):
        self.set_global_default("0.2.0")
        proj = self.init_project()
        self.assertIn("# built-by 0.2.0", (proj / "oat").read_text(encoding="utf-8"))
        self.assertTrue((self.tmp / "home" / "versions" / "0.2.0" / "ot.zipapp").is_file())

    def test_global_default_beats_higher_cached_version(self):
        self.seed_cache("0.3.0")
        self.set_global_default("0.2.0")
        proj = self.init_project()
        self.assertIn("# built-by 0.2.0", (proj / "oat").read_text(encoding="utf-8"))

    def test_unavailable_or_invalid_default_warns_and_falls_back(self):
        self.seed_cache("0.3.0")
        for bad, expected in (("0.9.9", "0.9.9"), ("banana", "invalid default version")):
            self.set_global_default(bad)
            proj = self.tmp / f"proj-{bad}"
            proj.mkdir()
            res = self.ot("init", str(proj), cwd=proj)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("Warning:", res.stderr)
            self.assertIn(expected, res.stderr)
            self.assertIn("# built-by 0.3.0", (proj / "oat").read_text(encoding="utf-8"))

    def test_explicit_version_beats_global_default(self):
        publish_release(self.releases, "0.3.0")
        self.set_global_default("0.2.0")
        proj = self.tmp / "proj"
        proj.mkdir()
        res = self.ot("init", str(proj), "--version", "0.3.0", cwd=proj)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("# built-by 0.3.0", (proj / "oat").read_text(encoding="utf-8"))

    def test_global_default_is_ignored_inside_a_project(self):
        proj = self.init_project()  # 0.1.0, nothing cached
        self.set_global_default("0.2.0")
        res = self.ot("task", "list", cwd=proj)
        self.assertEqual(res.returncode, 0, res.stderr)
        res = self.ot("config", "get", "system.toolVersion", cwd=proj)
        self.assertIn("0.1.0", res.stdout)
        self.assertFalse((self.tmp / "home" / "versions" / "0.2.0").exists())

    def test_version_outside_project_shows_global_default(self):
        self.set_global_default("0.2.0")
        res = self.ot("version")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("Default version:    0.2.0 (system.toolVersion in", res.stdout)

    def test_default_too_old_for_completion_falls_back(self):
        self.set_global_default("0.2.0")
        res = self.ot("completion", "bash")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("complete -F _ot_completion", res.stdout)
        self.assertIn("requires Open Tasks 0.4.1", res.stderr)


class TestUpgradeGlobalDefault(_ReleaseTestBase):
    """c21256: `ot upgrade --version X` outside a project sets the global default version."""

    def global_config(self):
        path = self.tmp / "home" / "config.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None

    def outside(self):
        d = self.tmp / "outside"
        d.mkdir(exist_ok=True)
        return d

    def test_sets_default_downloads_and_updates_launcher(self):
        res = self.ot("upgrade", "--version", "0.2.0", cwd=self.outside())
        self.assertEqual(res.returncode, 0, f"{res.stdout}\n{res.stderr}")
        self.assertIn("Default version set to 0.2.0", res.stdout)
        self.assertEqual(self.global_config(), {"system": {"toolVersion": "0.2.0"}})
        self.assertTrue((self.tmp / "home" / "versions" / "0.2.0" / "ot.zipapp").is_file())
        from ot.packaging import read_zipapp_version
        self.assertEqual(read_zipapp_version(self.global_ot), "0.2.0")

        res = self.ot("upgrade", "--version", "0.2.0", cwd=self.outside())
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("already 0.2.0", res.stdout)

    def test_no_launcher_still_sets_default(self):
        res = self.ot("upgrade", "--version", "0.2.0", "--no-launcher", cwd=self.outside())
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.global_config(), {"system": {"toolVersion": "0.2.0"}})
        from ot.packaging import read_zipapp_version
        self.assertEqual(read_zipapp_version(self.global_ot), "0.1.0")

    def test_dry_run_writes_nothing(self):
        res = self.ot("upgrade", "--version", "0.2.0", "--dry-run", cwd=self.outside())
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("Would set the default version to 0.2.0", res.stdout)
        self.assertIsNone(self.global_config())
        from ot.packaging import read_zipapp_version
        self.assertEqual(read_zipapp_version(self.global_ot), "0.1.0")

    def test_unavailable_version_changes_nothing(self):
        res = self.ot("upgrade", "--version", "0.9.9", cwd=self.outside())
        self.assertEqual(res.returncode, 1)
        self.assertIn("0.9.9", res.stderr)
        self.assertIsNone(self.global_config())

    def test_downgrade_requires_force(self):
        publish_release(self.releases, "0.3.0")
        self.assertEqual(self.ot("upgrade", "--version", "0.3.0", "--no-launcher", cwd=self.outside()).returncode, 0)
        res = self.ot("upgrade", "--version", "0.2.0", "--no-launcher", cwd=self.outside())
        self.assertEqual(res.returncode, 1)
        self.assertIn("Pass --force", res.stderr)
        self.assertEqual(self.global_config()["system"]["toolVersion"], "0.3.0")

        res = self.ot("upgrade", "--version", "0.2.0", "--no-launcher", "--force", cwd=self.outside())
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.global_config()["system"]["toolVersion"], "0.2.0")

    def test_inside_project_leaves_global_default_alone(self):
        proj = self.init_project()
        res = self.ot("upgrade", "--version", "0.2.0", cwd=proj)
        self.assertEqual(res.returncode, 0, res.stderr)
        cfg = json.loads((proj / ".ot" / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg["system"]["toolVersion"], "0.2.0")
        self.assertIsNone(self.global_config())


class TestResolveVersionSpec(unittest.TestCase):
    """595718: partial versions and `latest` resolve to the newest stable release."""

    RELEASES = ["0.3.0", "0.4.0", "0.4.2", "0.4.10", "0.5.0-rc.1", "1.0.0-dev", "1.0.0-rc.2"]

    def setUp(self):
        from unittest import mock

        self.tmp = Path(tempfile.mkdtemp())
        index = self.tmp / "releases.json"
        index.write_text(json.dumps(self.RELEASES), encoding="utf-8")
        patcher = mock.patch.dict(os.environ, {
            "OT_RELEASES_INDEX_URL": index.as_uri(),
            "OT_USER_HOME": str(self.tmp / "home"),
        })
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def resolve(self, spec, **kw):
        from ot.upgrade import resolve_version_spec
        return resolve_version_spec(spec, **kw)

    def test_partial_and_latest_pick_newest_stable(self):
        self.assertEqual(self.resolve("0")[0], "0.4.10")
        self.assertEqual(self.resolve("0.4")[0], "0.4.10")
        self.assertEqual(self.resolve("v0.3")[0], "0.3.0")
        self.assertEqual(self.resolve("latest")[0], "0.4.10")

    def test_full_versions_are_used_exactly(self):
        self.assertEqual(self.resolve("0.5.0-rc.1"), ("0.5.0-rc.1", None))
        self.assertEqual(self.resolve("9.9.9"), ("9.9.9", None))

    def test_prerelease_only_series_and_no_match_fail(self):
        from ot.upgrade import UpgradeError
        for spec in ("0.5", "1", "2"):
            with self.assertRaises(UpgradeError):
                self.resolve(spec)
        with self.assertRaises(UpgradeError):
            self.resolve("banana")

    def test_github_release_objects_and_drafts(self):
        index = self.tmp / "gh.json"
        index.write_text(json.dumps([
            {"tag_name": "v0.6.0", "draft": True},
            {"tag_name": "v0.5.1", "draft": False, "prerelease": False},
            {"tag_name": "v0.5.2-rc.1", "prerelease": True},
        ]), encoding="utf-8")
        os.environ["OT_RELEASES_INDEX_URL"] = index.as_uri()
        self.assertEqual(self.resolve("latest")[0], "0.5.1")

    def test_unreachable_list_falls_back_to_cache(self):
        from ot.upgrade import UpgradeError
        os.environ["OT_RELEASES_INDEX_URL"] = (self.tmp / "missing.json").as_uri()
        with self.assertRaises(UpgradeError) as cm:
            self.resolve("0.4")
        self.assertIn("no versions are cached", str(cm.exception))

        for v in ("0.4.1", "0.4.3-rc.1"):
            (self.tmp / "home" / "versions" / v).mkdir(parents=True)
            (self.tmp / "home" / "versions" / v / "ot.zipapp").write_bytes(b"")
        version, note = self.resolve("0.4")
        self.assertEqual(version, "0.4.1")
        self.assertIn("already downloaded", note)

    def test_mirror_versions_are_candidates(self):
        mirror = self.tmp / "mirror"
        mirror.mkdir()
        (mirror / "ot-0.4.11.zipapp").write_bytes(b"")
        self.assertEqual(self.resolve("0.4", mirror_dir=mirror)[0], "0.4.11")


class TestUpgradePartialVersions(_ReleaseTestBase):
    """595718 end to end: `ot upgrade --version X.Y` / `--latest`, in and out of a project."""

    def setUp(self):
        super().setUp()
        publish_release(self.releases, "0.3.0")
        publish_release(self.releases, "0.3.1")
        index = self.tmp / "releases.json"
        index.write_text(json.dumps(["0.2.0", "0.3.0", "0.3.1", "0.4.0-rc.1"]), encoding="utf-8")
        self.env["OT_RELEASES_INDEX_URL"] = index.as_uri()

    def config_version(self, path):
        return json.loads(path.read_text(encoding="utf-8"))["system"]["toolVersion"]

    def test_partial_version_in_a_project(self):
        proj = self.init_project()
        res = self.ot("upgrade", "--version", "0.3", "--no-launcher", cwd=proj)
        self.assertEqual(res.returncode, 0, f"{res.stdout}\n{res.stderr}")
        self.assertIn("Resolved 0.3 -> 0.3.1", res.stderr)
        self.assertEqual(self.config_version(proj / ".ot" / "config.json"), "0.3.1")
        self.assertIn("# built-by 0.3.1", (proj / "oat").read_text(encoding="utf-8"))

    def test_latest_via_oat_skips_prereleases(self):
        proj = self.init_project()
        res = self.run_cmd([str(proj / "oat"), "upgrade", "--latest", "--no-launcher"], proj)
        self.assertEqual(res.returncode, 0, f"{res.stdout}\n{res.stderr}")
        self.assertIn("Resolved --latest -> 0.3.1", res.stderr)
        self.assertEqual(self.config_version(proj / ".ot" / "config.json"), "0.3.1")

    def test_latest_outside_a_project_sets_global_default(self):
        outside = self.tmp / "outside"
        outside.mkdir()
        res = self.ot("upgrade", "--latest", cwd=outside)
        self.assertEqual(res.returncode, 0, f"{res.stdout}\n{res.stderr}")
        self.assertEqual(self.config_version(self.tmp / "home" / "config.json"), "0.3.1")
        from ot.packaging import read_zipapp_version
        self.assertEqual(read_zipapp_version(self.global_ot), "0.3.1")

    def test_init_accepts_partial_version(self):
        proj = self.tmp / "fresh"
        proj.mkdir()
        res = self.ot("init", str(proj), "--version", "0.2", cwd=proj)
        self.assertEqual(res.returncode, 0, f"{res.stdout}\n{res.stderr}")
        self.assertIn("# built-by 0.2.0", (proj / "oat").read_text(encoding="utf-8"))

    def test_errors(self):
        for argv, expected in (
            (("upgrade", "--version", "0.9"), "No stable release matching '0.9'"),
            (("upgrade", "--version", "0.4"), "No stable release matching '0.4'"),
            (("upgrade", "--latest", "--version", "0.3.1"), "not allowed with"),
            (("upgrade",), "one of the arguments"),
        ):
            res = self.ot(*argv)
            self.assertNotEqual(res.returncode, 0, argv)
            self.assertIn(expected, res.stderr, argv)
            self.assertNotIn("Traceback", res.stderr)


if __name__ == "__main__":
    unittest.main()
