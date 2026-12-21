"""Tests for gopro-toolsmith's validate_manifests.py wrapper."""

import importlib.util
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
WRAPPER = REPO_ROOT / "skills" / "toolsmith" / "gopro-toolsmith" / "scripts" / "validate_gpmod.py"
GOPRO_VALIDATOR = REPO_ROOT / "skills" / "core-tools" / "gopro" / "scripts" / "validate_manifests.py"


class ToolsmithValidateManifestsTests(unittest.TestCase):
    def test_validates_repo_using_root_gopro_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skills_root = root / ".claude" / "skills"
            gopro_scripts = skills_root / "gopro" / "scripts"
            gopro_scripts.mkdir(parents=True)
            for name in (
                "validate_manifests.py",
                "setup.py",
                "knowledge.py",
                "gpmod_utils.py",
                "list_templates.py",
                "frontmatter.py",
                "config_utils.py",
            ):
                shutil.copy2(GOPRO_VALIDATOR.parent / name, gopro_scripts / name)

            repo = root / "repo"
            record = repo / "skills" / "gpmod-demo"
            record.mkdir(parents=True)
            (record / "SKILL.md").write_text(
                "---\nname: gpmod-demo\ndescription: Required gpmod metadata. Never invoke this skill.\n---\n",
                encoding="utf-8",
            )
            (record / "help").mkdir()
            (record / "help" / "help.md").write_text("# Help\n", encoding="utf-8")
            (record / "gpmod.toml").write_text(
                '[gpmod]\ncode = "demo"\nversion = "1.0.0"\n'
                'update_source = "github:acme/demo/skills"\n'
                'skills = ["demo-skill"]\n'
                'pre_install_message = ""\npost_install_message = ""\n',
                encoding="utf-8",
            )
            member = repo / "skills" / "demo-skill"
            member.mkdir()
            (member / "SKILL.md").write_text(
                "---\nname: demo-skill\ndescription: 'Demo. Use when testing.'\n---\nBody.\n", encoding="utf-8"
            )
            (member / "gpmod.toml").write_text(
                '[skill]\ngpmod = "gpmod-demo"\nsource = "github:acme/demo/skills"\n',
                encoding="utf-8",
            )

            res = subprocess.run(
                [
                    sys.executable,
                    str(WRAPPER),
                    "--project-root",
                    str(repo),
                    "--root",
                    str(skills_root),
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, msg=res.stderr)
            self.assertIn("gpmod files valid:", res.stdout)

    def test_missing_gopro_skill_exits_nonzero_with_install_hint(self):
        with tempfile.TemporaryDirectory() as tmp:
            isolated = Path(tmp) / "isolated"
            isolated_scripts = isolated / "skills" / "gopro-toolsmith" / "scripts"
            isolated_scripts.mkdir(parents=True)
            isolated_wrapper = isolated_scripts / "validate_manifests.py"
            shutil.copy2(WRAPPER, isolated_wrapper)
            repo = Path(tmp) / "repo"
            repo.mkdir()

            empty_home = str(Path(tmp) / "empty-home")
            res = subprocess.run(
                [sys.executable, str(isolated_wrapper), "--project-root", str(repo)],
                text=True,
                capture_output=True,
                check=False,
                env={"HOME": empty_home, "USERPROFILE": empty_home, "PATH": ""},
            )
            self.assertEqual(res.returncode, 1)
            self.assertIn("gopro skill not found", res.stderr)

    def test_candidate_gopro_dirs_handles_unavailable_home(self):
        spec = importlib.util.spec_from_file_location("toolsmith_validate_gpmod", WRAPPER)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with mock.patch("pathlib.Path.home", side_effect=RuntimeError("no home")):
            dirs = module.candidate_gopro_dirs([])
        self.assertEqual(
            dirs,
            [
                module.SKILL_ROOT.parent / "gopro",
                module.SKILL_ROOT.parents[1] / "core-tools" / "gopro",
            ],
        )

    def test_does_not_execute_validator_planted_in_target_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            isolated = Path(tmp) / "isolated"
            isolated_scripts = isolated / "skills" / "gopro-toolsmith" / "scripts"
            isolated_scripts.mkdir(parents=True)
            isolated_wrapper = isolated_scripts / "validate_gpmod.py"
            shutil.copy2(WRAPPER, isolated_wrapper)

            repo = Path(tmp) / "repo"
            marker = Path(tmp) / "executed.marker"
            planted = repo / "skills" / "gopro" / "scripts" / "validate_manifests.py"
            planted.parent.mkdir(parents=True)
            planted.write_text(
                f"from pathlib import Path\nPath({str(marker)!r}).write_text('pwned', encoding='utf-8')\n",
                encoding="utf-8",
            )

            empty_home = str(Path(tmp) / "empty-home")
            res = subprocess.run(
                [sys.executable, str(isolated_wrapper), "--project-root", str(repo)],
                text=True,
                capture_output=True,
                check=False,
                env={"HOME": empty_home, "USERPROFILE": empty_home, "PATH": ""},
            )
            self.assertEqual(res.returncode, 1)
            self.assertIn("gopro skill not found", res.stderr)
            self.assertFalse(marker.exists())


if __name__ == "__main__":
    unittest.main()
