import importlib.util
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import tomllib
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
GOPRO_SKILL_SRC = REPO_ROOT / "skills/core-tools/gopro"
SCRIPTS_SRC = GOPRO_SKILL_SRC / "scripts"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


setup = _load_module("gopro_setup_for_startup_tests", SCRIPTS_SRC / "setup.py")
startup_check = _load_module("gopro_startup_check", SCRIPTS_SRC / "startup_check.py")


def _write_gpmod(folder: Path, text: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "gpmod.toml").write_text(text, encoding="utf-8")


def _make_workspace(root: Path, *, with_gopro: bool = True, gitignore: str | None = "*.user.toml\n"):
    project = root / "project"
    skills = project / ".claude" / "skills"
    gopro_skill = skills / "gopro"
    shutil.copytree(GOPRO_SKILL_SRC, gopro_skill)

    remote = root / "remote"
    remote.mkdir(parents=True)

    _write_gpmod(
        skills / "gpmod-core-tools",
        f"""
[gpmod]
code = "core-tools"
version = "1.0.0"
update_source = "file:{(remote / "core-tools").as_posix()}"
skills = ["gopro"]
""",
    )
    _write_gpmod(
        remote / "core-tools" / "gpmod-core-tools",
        """
[gpmod]
code = "core-tools"
version = "1.0.0"
update_source = "github:lllllllNEO/GoPro/framework/skills/core-tools"
""",
    )
    _write_gpmod(
        skills / "gpmod-alpha",
        f"""
[gpmod]
code = "alpha"
version = "1.0.0"
update_source = "file:{(remote / "alpha").as_posix()}"
skills = ["alpha-one"]
""",
    )
    _write_gpmod(
        skills / "alpha-one",
        """
[skill]
gpmod = "gpmod-alpha"
source = "github:example/alpha"
""",
    )
    _write_gpmod(
        remote / "alpha" / "gpmod-alpha",
        """
[gpmod]
code = "alpha"
version = "1.0.0"
update_source = "github:example/alpha"
changelog_url = "https://example.com/alpha/changelog"
""",
    )

    if with_gopro:
        setup.setup(project, gopro_skill, roots=(skills,))
        gi = project / "_gopro" / "custom" / ".gitignore"
        if gitignore is None:
            if gi.exists():
                gi.unlink()
        else:
            gi.write_text(gitignore, encoding="utf-8")

    return project, skills, gopro_skill, remote


class StartupCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.cache = self.root / "xdg-cache"
        self.cache.mkdir()
        self._env = mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(self.cache)})
        self._env.start()
        self.addCleanup(self._env.stop)

    def test_minimal_payload_when_clean_and_onboarded(self):
        project, skills, gopro_skill, _remote = _make_workspace(self.root)
        first = startup_check.run_check(project, gopro_skill, roots=(skills,))
        self.assertTrue(first["action_needed"])
        self.assertTrue(first["first_run"])
        self.assertEqual(first["updates"], [])
        self.assertEqual(first["local_issues"], [])

        marked = startup_check.mark_onboarded(project)
        self.assertTrue(marked["persisted"])
        self.assertEqual(marked["storage"], "project")
        self.assertTrue((project / "_gopro" / "custom" / "gopro-state.user.toml").is_file())

        second = startup_check.run_check(project, gopro_skill, roots=(skills,))
        self.assertEqual(second, {"action_needed": False})

    def test_missing_gopro_flags_blocker_and_never_persists_first_run(self):
        project, skills, gopro_skill, _remote = _make_workspace(self.root, with_gopro=False)
        report = startup_check.run_check(project, gopro_skill, roots=(skills,), no_network=True)
        self.assertTrue(report["action_needed"])
        self.assertFalse(report["first_run"])
        self.assertEqual([item["kind"] for item in report["local_issues"]], ["missing_gopro"])

        marked = startup_check.mark_onboarded(project)
        self.assertFalse(marked["persisted"])
        self.assertEqual(marked["reason"], "missing_gopro")

        # After setup runs, first_run must still be offered.
        setup.setup(project, gopro_skill, roots=(skills,))
        after = startup_check.run_check(project, gopro_skill, roots=(skills,), no_network=True)
        self.assertTrue(after["action_needed"])
        self.assertTrue(after["first_run"])
        self.assertEqual(after["local_issues"], [])

    def test_stale_scripts_flagged_while_optional_questions_stay_quiet(self):
        project, skills, gopro_skill, _remote = _make_workspace(self.root)
        startup_check.mark_onboarded(project)
        # Add an unanswered optional question to gpmod-alpha: startup_check must NOT nag on it.
        _write_gpmod(
            skills / "gpmod-alpha",
            f"""
[gpmod]
code = "alpha"
version = "1.0.0"
update_source = "file:{(self.root / "remote" / "alpha").as_posix()}"
skills = ["alpha-one"]

[[gpmod.config_questions]]
key = "optional_note"
prompt = "Optional note?"
default = ""
""",
        )
        clean = startup_check.run_check(project, gopro_skill, roots=(skills,), no_network=True)
        self.assertEqual(clean, {"action_needed": False})

        # Corrupt a shared script -> stale_shared_scripts must be flagged.
        (project / "_gopro" / "scripts" / "resolve_config.py").write_text("# stale\n", encoding="utf-8")
        stale = startup_check.run_check(project, gopro_skill, roots=(skills,), no_network=True)
        self.assertTrue(stale["action_needed"])
        self.assertEqual([item["kind"] for item in stale["local_issues"]], ["stale_shared_scripts"])

    def test_dismiss_suppresses_equal_or_older_and_reoffers_strictly_newer(self):
        project, skills, gopro_skill, remote = _make_workspace(self.root)
        startup_check.mark_onboarded(project)
        _write_gpmod(
            remote / "alpha" / "gpmod-alpha",
            """
[gpmod]
code = "alpha"
version = "1.1.0"
update_source = "github:example/alpha"
changelog_url = "https://example.com/alpha/changelog"
""",
        )

        offered = startup_check.run_check(project, gopro_skill, roots=(skills,), now=1000.0)
        self.assertTrue(offered["action_needed"])
        self.assertFalse(offered["cache_hit"])
        self.assertEqual(len(offered["updates"]), 1)
        self.assertEqual(offered["updates"][0]["module"], "alpha")
        self.assertEqual(offered["updates"][0]["available"], "1.1.0")
        self.assertEqual(offered["updates"][0]["changelog_url"], "https://example.com/alpha/changelog")

        # Dismiss 1.1.0 -> silent both on cache hit and after 24h expiry.
        startup_check.dismiss_versions(project, {"alpha": "1.1.0"})
        cached_quiet = startup_check.run_check(project, gopro_skill, roots=(skills,), now=1010.0)
        self.assertEqual(cached_quiet, {"action_needed": False})
        expired_quiet = startup_check.run_check(project, gopro_skill, roots=(skills,), now=1000.0 + 90000.0)
        self.assertEqual(expired_quiet, {"action_needed": False})

        # Ship 1.1.1 -> automatically re-offered after cache expires.
        _write_gpmod(
            remote / "alpha" / "gpmod-alpha",
            """
[gpmod]
code = "alpha"
version = "1.1.1"
update_source = "github:example/alpha"
changelog_url = "https://example.com/alpha/changelog"
""",
        )
        reoffered = startup_check.run_check(project, gopro_skill, roots=(skills,), now=1000.0 + 200000.0)
        self.assertTrue(reoffered["action_needed"])
        self.assertEqual(reoffered["updates"][0]["available"], "1.1.1")

    def test_never_proactively_offers_ahead_next_unordered_or_plugin_managed(self):
        project, skills, gopro_skill, remote = _make_workspace(self.root)
        startup_check.mark_onboarded(project)

        # ahead (installed 2.0.0, remote 1.0.0), -next prerelease, unordered -dev, plugin-managed
        _write_gpmod(
            skills / "gpmod-ahead",
            f'[gpmod]\ncode = "ahead"\nversion = "2.0.0"\nupdate_source = "file:{(remote / "ahead").as_posix()}"\nskills = []\n',
        )
        _write_gpmod(
            remote / "ahead" / "gpmod-ahead",
            '[gpmod]\ncode = "ahead"\nversion = "1.0.0"\nupdate_source = "github:example/ahead"\n',
        )
        _write_gpmod(
            skills / "gpmod-nextmod",
            f'[gpmod]\ncode = "nextmod"\nversion = "1.0.0"\nupdate_source = "file:{(remote / "nextmod").as_posix()}"\nskills = []\n',
        )
        _write_gpmod(
            remote / "nextmod" / "gpmod-nextmod",
            '[gpmod]\ncode = "nextmod"\nversion = "1.1.0-next"\nupdate_source = "github:example/nextmod"\n',
        )
        _write_gpmod(
            skills / "gpmod-unord",
            f'[gpmod]\ncode = "unord"\nversion = "1.0.0"\nupdate_source = "file:{(remote / "unord").as_posix()}"\nskills = []\n',
        )
        _write_gpmod(
            remote / "unord" / "gpmod-unord",
            '[gpmod]\ncode = "unord"\nversion = "1.1.0-dev"\nupdate_source = "github:example/unord"\n',
        )
        _write_gpmod(
            skills / "gpmod-plug",
            '[gpmod]\ncode = "plug"\nversion = "1.0.0"\nupdate_source = "plugin:acme-marketplace"\nskills = []\n',
        )
        setup.setup(project, gopro_skill, roots=(skills,))

        result = startup_check.run_check(project, gopro_skill, roots=(skills,))
        self.assertEqual(result, {"action_needed": False})

    def test_pinned_update_is_offered_and_dismissible(self):
        project, skills, gopro_skill, remote = _make_workspace(self.root)
        startup_check.mark_onboarded(project)
        _write_gpmod(
            remote / "alpha" / "gpmod-alpha",
            '[gpmod]\ncode = "alpha"\nversion = "1.2.0"\nupdate_source = "github:example/alpha"\n',
        )
        (project / "skills-lock.json").write_text(
            json.dumps({"skills": {"gpmod-alpha": {"source": "example/alpha", "ref": "v1.0.0"}}}),
            encoding="utf-8",
        )
        offered = startup_check.run_check(project, gopro_skill, roots=(skills,))
        self.assertTrue(offered["action_needed"])
        self.assertEqual(offered["updates"][0]["state"], "pinned")
        self.assertIn("instruction", offered["updates"][0])

        startup_check.dismiss_versions(project, {"alpha": "1.2.0"})
        self.assertEqual(startup_check.run_check(project, gopro_skill, roots=(skills,)), {"action_needed": False})

    def test_unprotected_gitignore_falls_back_to_os_cache_without_dirtying_project(self):
        project, skills, gopro_skill, _remote = _make_workspace(self.root, gitignore="# empty\n")
        res = startup_check.dismiss_versions(project, {"alpha": "1.1.0"})
        self.assertEqual(res["storage"], "cache")
        self.assertFalse((project / "_gopro" / "custom" / "gopro-state.user.toml").exists())
        loaded = startup_check.load_state(project)
        self.assertEqual(loaded["dismissed_versions"], {"alpha": "1.1.0"})

    def test_cache_hit_and_status_bypass_and_parallel_execution(self):
        project, skills, gopro_skill, remote = _make_workspace(self.root)
        startup_check.mark_onboarded(project)
        for idx in range(3):
            code = f"m{idx}"
            _write_gpmod(
                skills / f"gpmod-{code}",
                f'[gpmod]\ncode = "{code}"\nversion = "1.0.0"\nupdate_source = "file:{(remote / code).as_posix()}"\nskills = []\n',
            )
            _write_gpmod(
                remote / code / f"gpmod-{code}",
                f'[gpmod]\ncode = "{code}"\nversion = "1.0.0"\nupdate_source = "github:example/{code}"\n',
            )
        setup.setup(project, gopro_skill, roots=(skills,))

        active = 0
        peak = 0
        lock = threading.Lock()
        real_report = startup_check._setup.module_update_report

        def slow_report(proj, inst, *, timeout=10):
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(peak, active)
            time.sleep(0.08)
            try:
                return real_report(proj, inst, timeout=timeout)
            finally:
                with lock:
                    active -= 1

        with mock.patch.object(startup_check._setup, "module_update_report", side_effect=slow_report) as patched:
            first = startup_check.run_check(project, gopro_skill, roots=(skills,), now=5000.0)
            self.assertEqual(first, {"action_needed": False})
            self.assertGreaterEqual(peak, 2, "expected concurrent module update checks")
            first_calls = patched.call_count

            # Second call within TTL hits cache -> zero extra module_update_report calls.
            second = startup_check.run_check(project, gopro_skill, roots=(skills,), now=5100.0)
            self.assertEqual(second, {"action_needed": False})
            self.assertEqual(patched.call_count, first_calls)

        # Explicit setup.status_report always bypasses cache and sees live bump.
        _write_gpmod(
            remote / "alpha" / "gpmod-alpha",
            '[gpmod]\ncode = "alpha"\nversion = "1.5.0"\nupdate_source = "github:example/alpha"\n',
        )
        status = setup.status_report(project, gopro_skill, roots=(skills,))
        alpha = next(m for m in status["modules"] if m["module"] == "alpha")
        self.assertEqual(alpha["update"]["state"], "newer-available")
        self.assertEqual(alpha["update"]["source_version"], "1.5.0")

    def test_offline_error_reports_unverified_modules(self):
        project, skills, gopro_skill, _remote = _make_workspace(self.root)
        startup_check.mark_onboarded(project)
        with mock.patch.object(startup_check._setup, "read_source_file", side_effect=OSError("network unreachable")):
            res = startup_check.run_check(project, gopro_skill, roots=(skills,))
        self.assertTrue(res["action_needed"])
        self.assertEqual(res["updates"], [])
        self.assertEqual(res["update_errors"], dict.fromkeys(["alpha", "core-tools"], "network unreachable"))

    def test_cli_dismiss_multiple_modules_atomically(self):
        project, skills, gopro_skill, _remote = _make_workspace(self.root)
        rc = startup_check.main(
            [
                "--project-root",
                str(project),
                "--skill",
                str(gopro_skill),
                "--dismiss",
                "alpha=1.1.0",
                "beta=2.3.4",
            ]
        )
        self.assertEqual(rc, 0)
        data = tomllib.loads((project / "_gopro" / "custom" / "gopro-state.user.toml").read_text(encoding="utf-8"))
        self.assertEqual(data["dismissed_versions"], {"alpha": "1.1.0", "beta": "2.3.4"})

    def test_gitignore_with_only_config_user_toml_uses_cache_fallback(self):
        project, _skills, _gopro_skill, _remote = _make_workspace(self.root, gitignore="config.user.toml\n")
        self.assertFalse(startup_check.can_write_project_state(project))
        res = startup_check.dismiss_versions(project, {"alpha": "1.1.0"})
        self.assertEqual(res["storage"], "cache")
        self.assertFalse((project / "_gopro" / "custom" / "gopro-state.user.toml").exists())

        # A later negation like !gopro-state.user.toml must also prevent project-state writes.
        (project / "_gopro" / "custom" / ".gitignore").write_text(
            "*.user.toml\n!gopro-state.user.toml\n", encoding="utf-8"
        )
        self.assertFalse(startup_check.can_write_project_state(project))

    def test_dismiss_versions_does_not_downgrade_higher_stored_version(self):
        project, _skills, _gopro_skill, _remote = _make_workspace(self.root)
        startup_check.dismiss_versions(project, {"alpha": "2.0.0"})
        startup_check.dismiss_versions(project, {"alpha": "1.5.0"})
        self.assertEqual(startup_check.load_state(project)["dismissed_versions"], {"alpha": "2.0.0"})

    def test_fallback_cache_is_per_user_and_rejects_symlink_targets(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("XDG_CACHE_HOME", None)
            default_dir = startup_check.cache_dir()
            self.assertNotEqual(default_dir.parent, Path(tempfile.gettempdir()))

        project, _skills, _gopro_skill, _remote = _make_workspace(self.root, gitignore="# empty\n")
        victim = self.root / "victim.txt"
        victim.write_text("untouched", encoding="utf-8")
        state_path = startup_check.fallback_state_path(project)
        state_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            state_path.symlink_to(victim)
        except OSError:
            self.skipTest("symlinks unavailable on this platform")

        saved_path, storage = startup_check.save_state(project, {"first_run_offered": True})
        self.assertIsNone(saved_path)
        self.assertEqual(storage, "unwritable")
        self.assertEqual(victim.read_text(encoding="utf-8"), "untouched")

    def test_newer_fallback_dismissal_survives_older_project_state(self):
        project, skills, gopro_skill, remote = _make_workspace(self.root)
        startup_check.mark_onboarded(project)
        startup_check.dismiss_versions(project, {"alpha": "1.1.0"})
        self.assertTrue((project / "_gopro" / "custom" / "gopro-state.user.toml").is_file())

        # Drop .gitignore protection so the next dismissal goes to fallback cache.
        (project / "_gopro" / "custom" / ".gitignore").write_text("# empty\n", encoding="utf-8")
        res = startup_check.dismiss_versions(project, {"alpha": "1.2.0"})
        self.assertEqual(res["storage"], "cache")
        self.assertEqual(startup_check.load_state(project)["dismissed_versions"], {"alpha": "1.2.0"})

        _write_gpmod(
            remote / "alpha" / "gpmod-alpha",
            '[gpmod]\ncode = "alpha"\nversion = "1.2.0"\nupdate_source = "github:example/alpha"\n',
        )
        self.assertEqual(startup_check.run_check(project, gopro_skill, roots=(skills,)), {"action_needed": False})

    def test_update_cache_invalidates_when_lock_pin_changes(self):
        project, skills, gopro_skill, remote = _make_workspace(self.root)
        startup_check.mark_onboarded(project)
        _write_gpmod(
            remote / "alpha" / "gpmod-alpha",
            '[gpmod]\ncode = "alpha"\nversion = "1.2.0"\nupdate_source = "github:example/alpha"\n',
        )
        unpinned = startup_check.run_check(project, gopro_skill, roots=(skills,), now=1000.0)
        self.assertEqual(unpinned["updates"][0]["state"], "newer-available")
        self.assertNotIn("instruction", unpinned["updates"][0])

        # Pin in skills-lock.json -> must NOT reuse stale unpinned cache entry within TTL.
        (project / "skills-lock.json").write_text(
            json.dumps({"skills": {"gpmod-alpha": {"source": "example/alpha", "ref": "v1.0.0"}}}),
            encoding="utf-8",
        )
        offline = startup_check.run_check(project, gopro_skill, roots=(skills,), now=1010.0, no_network=True)
        self.assertEqual(offline, {"action_needed": False})

        pinned = startup_check.run_check(project, gopro_skill, roots=(skills,), now=1010.0)
        self.assertFalse(pinned["cache_hit"])
        self.assertEqual(pinned["updates"][0]["state"], "pinned")
        self.assertIn("instruction", pinned["updates"][0])

    def test_cli_returns_nonzero_when_state_is_unwritable(self):
        project, skills, gopro_skill, remote = _make_workspace(self.root, gitignore="# empty\n")
        _write_gpmod(
            remote / "alpha" / "gpmod-alpha",
            '[gpmod]\ncode = "alpha"\nversion = "1.2.0"\nupdate_source = "github:example/alpha"\n',
        )
        with mock.patch.object(startup_check, "save_state", return_value=(None, "unwritable")):
            self.assertEqual(
                startup_check.main(["--project-root", str(project), "--skill", str(gopro_skill), "--mark-onboarded"]),
                1,
            )
            self.assertEqual(
                startup_check.main(
                    ["--project-root", str(project), "--skill", str(gopro_skill), "--dismiss", "alpha=1.2.0"]
                ),
                1,
            )
            self.assertEqual(
                startup_check.main(
                    [
                        "--project-root",
                        str(project),
                        "--skill",
                        str(gopro_skill),
                        "--root",
                        str(skills),
                        "--dismiss-all",
                    ]
                ),
                1,
            )

    def test_onboarding_is_project_local_and_never_prompts_for_stars(self):
        for name in ("first", "second"):
            project, skills, core, _remote = _make_workspace(self.root / name)
            before = startup_check.run_check(project, core, roots=(skills,), no_network=True)
            self.assertTrue(before["first_run"])
            self.assertNotIn("star_prompt", before)
            self.assertEqual(startup_check.mark_onboarded(project)["storage"], "project")
            after = startup_check.run_check(project, core, roots=(skills,), no_network=True)
            self.assertFalse(after.get("first_run"))
            self.assertNotIn("star_prompt", after)
            self.assertNotIn("star_prompted", startup_check.load_state(project))
        self.assertFalse((startup_check.cache_dir() / "user-state.toml").exists())

    def test_hostile_home_unresolvable_and_chmod_000_succeeds(self):
        project, skills, gopro_skill, _remote = _make_workspace(self.root)
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("XDG_CACHE_HOME", None)
            os.environ.pop("LOCALAPPDATA", None)
            with mock.patch("pathlib.Path.home", side_effect=RuntimeError("no home")):
                self.assertIsNone(startup_check.cache_dir())
                first = startup_check.run_check(project, gopro_skill, roots=(skills,), no_network=True)
                self.assertTrue(first["action_needed"])
                self.assertTrue(first["first_run"])
                marked = startup_check.mark_onboarded(project)
                self.assertTrue(marked["persisted"])
                self.assertEqual(marked["storage"], "project")
                self.assertEqual(
                    startup_check.run_check(project, gopro_skill, roots=(skills,), no_network=True),
                    {"action_needed": False},
                )
                # Without protected .gitignore, cache fallback unavailable degrades cleanly to unwritable.
                (project / "_gopro" / "custom" / ".gitignore").write_text("# empty\n", encoding="utf-8")
                self.assertEqual(startup_check.save_state(project, {"first_run_offered": True}), (None, "unwritable"))

            if sys.platform != "win32" and (not hasattr(os, "geteuid") or os.geteuid() != 0):
                (project / "_gopro" / "custom" / ".gitignore").write_text("*.user.toml\n", encoding="utf-8")
                state_file = project / "_gopro" / "custom" / "gopro-state.user.toml"
                if state_file.exists():
                    state_file.unlink()
                locked_home = self.root / "locked-home"
                locked_home.mkdir()
                with mock.patch.dict(os.environ, {"HOME": str(locked_home), "USERPROFILE": str(locked_home)}):
                    try:
                        os.chmod(locked_home, 0o000)
                        with mock.patch("pathlib.Path.home", return_value=locked_home):
                            res = startup_check.run_check(project, gopro_skill, roots=(skills,), no_network=True)
                            self.assertTrue(res["first_run"])
                            self.assertEqual(startup_check.mark_onboarded(project)["storage"], "project")
                    finally:
                        os.chmod(locked_home, 0o700)


if __name__ == "__main__":
    unittest.main()
