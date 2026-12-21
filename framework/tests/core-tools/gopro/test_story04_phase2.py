"""Deterministic tests for Story 4 Phase 2: `[gpmod.config_defaults]`, `_gopro/custom/rules*.toml`, and unified customization tools."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
GOPRO_SCRIPTS = REPO_ROOT / "skills" / "core-tools" / "gopro" / "scripts"
CUSTOMIZE_SCRIPT = REPO_ROOT / "skills" / "core-tools" / "gopro-customize" / "scripts" / "list_customizable_skills.py"
SCAN_READS_SCRIPT = REPO_ROOT / "skills" / "toolsmith" / "gopro-toolsmith" / "scripts" / "scan_config_reads.py"

if str(GOPRO_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(GOPRO_SCRIPTS))

import config_utils  # noqa: E402
import gpmod_utils  # noqa: E402
import migrate_v6  # noqa: E402
import render_skill  # noqa: E402
import setup as gopro_setup  # noqa: E402
import setup_check  # noqa: E402
import validate_manifests  # noqa: E402


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


list_customizable_skills = _load_module("list_customizable_skills_phase2", CUSTOMIZE_SCRIPT)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _run(
    script: Path, args: list[str], *, cwd: Path, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(cwd),
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )


def _isolated_home_env(home_dir: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["HOME"] = str(home_dir)
    env["USERPROFILE"] = str(home_dir)
    return env


_GIT_ENV_STRIP = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_COMMON_DIR",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_PREFIX",
    "GIT_SUPER_PREFIX",
)


def _git(cwd: Path, *args: str) -> str:
    env = dict(os.environ)
    for var in _GIT_ENV_STRIP:
        env.pop(var, None)
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    res = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    if res.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {res.stderr or res.stdout}")
    return res.stdout.strip()


class ModuleDefaultsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.empty_home = self.root / "empty-home"
        patcher = mock.patch("pathlib.Path.home", return_value=self.empty_home)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_gpmod_defaults_validation_and_question_collision_rejection(self):
        path = self.root / "gpmod-acme" / "gpmod.toml"
        _write(
            path,
            '[gpmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "github:acme/mods"\n'
            'skills = ["acme-run"]\npre_install_message = ""\npost_install_message = ""\n'
            "[gpmod.config_defaults]\ntimeout_seconds = 30\n[gpmod.config_defaults.thresholds]\nmax_retries = 2\n",
        )
        parsed = gpmod_utils.read_gpmod_file(path)
        self.assertIsNotNone(parsed)
        assert parsed is not None and parsed.gpmod is not None
        self.assertEqual(
            parsed.gpmod.config_defaults,
            (
                gpmod_utils.ConfigDefault("acme", "timeout_seconds", 30),
                gpmod_utils.ConfigDefault("acme", "thresholds.max_retries", 2),
            ),
        )

        # Collision with config_questions fails loudly.
        _write(
            path,
            '[gpmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "github:acme/mods"\n'
            'skills = ["acme-run"]\npre_install_message = ""\npost_install_message = ""\n'
            '[[gpmod.config_questions]]\nkey = "thresholds.mode"\nprompt = "Mode?"\ndefault = "fast"\n'
            '[gpmod.config_defaults.thresholds]\nmode = "slow"\n',
        )
        with self.assertRaisesRegex(Exception, "conflicts with config question"):
            gpmod_utils.read_gpmod_file(path)

        # Nesting own module code fails loudly.
        _write(
            path,
            '[gpmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "github:acme/mods"\n'
            'skills = ["acme-run"]\npre_install_message = ""\npost_install_message = ""\n'
            "[gpmod.config_defaults.acme]\nfoo = 1\n",
        )
        with self.assertRaisesRegex(Exception, "must not start with module 'acme'"):
            gpmod_utils.read_gpmod_file(path)

        # Empty nested tables fail loudly.
        _write(
            path,
            '[gpmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "github:acme/mods"\n'
            'skills = ["acme-run"]\npre_install_message = ""\npost_install_message = ""\n'
            "[gpmod.config_defaults.empty]\n",
        )
        with self.assertRaisesRegex(Exception, "must not be an empty table"):
            gpmod_utils.read_gpmod_file(path)

    def test_validate_manifests_and_scan_config_reads_accept_gpmod_defaults(self):
        repo = self.root / "repo"
        src = "github:acme/mods/skills"
        _write(
            repo / "skills" / "gpmod-acme" / "gpmod.toml",
            f'[gpmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "{src}"\n'
            'skills = ["acme-run"]\npre_install_message = ""\npost_install_message = ""\n'
            '[[gpmod.config_questions]]\nkey = "asked_key"\nprompt = "Asked?"\ndefault = "yes"\n'
            '[gpmod.config_defaults]\ndefault_depth = "deep"\n[gpmod.config_defaults.limits]\nmax_items = 5\n',
        )
        _write(
            repo / "skills" / "gpmod-acme" / "SKILL.md",
            "---\nname: gpmod-acme\ndescription: 'Acme. Use when testing.'\n---\n",
        )
        _write(repo / "skills" / "gpmod-acme" / "help" / "help.md", "# Help\n\nAcme help.\n")
        _write(
            repo / "skills" / "acme-run" / "gpmod.toml",
            f'[skill]\ngpmod = "gpmod-acme"\nsource = "{src}"\n',
        )
        _write(
            repo / "skills" / "acme-run" / "SKILL.md",
            "---\nname: acme-run\ndescription: 'Run. Use when testing.'\n---\n\n"
            'Run `uv run "{project-root}/_gopro/scripts/resolve_config.py" --key modules.acme.asked_key '
            "--key modules.acme.default_depth --key modules.acme.limits`.\n",
        )
        report = validate_manifests.check_repo(repo)
        self.assertEqual(report.problems, ())

        scan_res = _run(SCAN_READS_SCRIPT, [str(repo / "skills")], cwd=repo)
        self.assertEqual(scan_res.returncode, 0, scan_res.stderr)
        scan_data = json.loads(scan_res.stdout)
        self.assertEqual(scan_data["unasked"], [])
        self.assertEqual(scan_data["unread"], [])
        self.assertEqual(scan_data["records"][0]["defaults"], ["default_depth", "limits.max_items"])

    def test_four_layer_precedence_and_config_defaults_setup_plus_runtime_fallback(self):
        project = self.root / "project"
        skills = project / ".agents" / "skills"
        src = f"file:{(self.root / 'src').as_posix()}"
        _write(
            skills / "gpmod-core-tools" / "gpmod.toml",
            '[gpmod]\ncode = "core-tools"\nversion = "7.0.1-next"\nupdate_source = "plugin:local"\n'
            'skills = ["gopro"]\npre_install_message = ""\npost_install_message = ""\n',
        )
        _write(
            skills / "gpmod-core-tools" / "SKILL.md",
            "---\nname: gpmod-core-tools\ndescription: 'Core. Use when testing.'\n---\n",
        )
        shutil_files = list(GOPRO_SCRIPTS.parent.rglob("*"))
        for src_path in shutil_files:
            if src_path.is_file() and "__pycache__" not in src_path.parts:
                rel = src_path.relative_to(GOPRO_SCRIPTS.parent)
                dst = skills / "gopro" / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(src_path.read_bytes())

        _write(
            skills / "gpmod-tea" / "gpmod.toml",
            f'[gpmod]\ncode = "tea"\nversion = "1.0.0"\nupdate_source = {json.dumps(src, ensure_ascii=False)}\n'
            'skills = ["tea-check"]\nrequired_skills = ["gopro"]\n'
            'pre_install_message = ""\npost_install_message = ""\n'
            '[gpmod.config_defaults]\na = "shipped"\nb = "shipped"\nc = "shipped"\nd = "shipped"\n'
            '[gpmod.config_defaults.nested]\nkeep = true\noverride = "shipped"\n',
        )
        _write(
            skills / "gpmod-tea" / "SKILL.md",
            "---\nname: gpmod-tea\ndescription: 'Tea. Use when testing.'\n---\n",
        )
        _write(
            skills / "tea-check" / "gpmod.toml",
            f'[skill]\ngpmod = "gpmod-tea"\nsource = {json.dumps(src, ensure_ascii=False)}\n',
        )
        _write(
            skills / "tea-check" / "SKILL.md",
            "---\nname: tea-check\ndescription: 'Check. Use when testing.'\n---\n",
        )
        _write(
            skills / "tea-check" / "workflow.md",
            "A={{ config.modules.tea.a }}|B={{ config.modules.tea.b }}|C={{ config.modules.tea.c }}|D={{ config.modules.tea.d }}\n",
        )

        # Run setup: silently seeds [gpmod.config_defaults] into _gopro/config.toml with 0 pending questions.
        setup_res = gopro_setup.setup(project, skills / "gopro", roots=(skills,))
        self.assertEqual(setup_res["pending_questions"], [])
        raw_team_cfg = (project / "_gopro" / "config.toml").read_text(encoding="utf-8")
        self.assertIn("[modules.tea]", raw_team_cfg)
        self.assertEqual(setup_check.owed(skills / "tea-check", project, (skills,)), [])

        # Strip `modules.tea` from _gopro/config.toml and keep only `b`/`c`/`d` overrides across layers so
        # `a` and `nested.keep` prove runtime Priority 4 fallback still supplies new/unseeded defaults.
        minimal_core = raw_team_cfg.split("[modules.tea]")[0].rstrip()
        _write(
            project / "_gopro" / "config.toml",
            minimal_core + '\n\n[modules.tea]\nb = "config"\nc = "config"\nd = "config"\n',
        )
        _write(
            project / "_gopro" / "custom" / "config.toml",
            '[modules.tea]\nc = "custom-team"\nd = "custom-team"\n[modules.tea.nested]\noverride = "team"\n',
        )
        _write(
            project / "_gopro" / "custom" / "config.user.toml",
            '[modules.tea]\nd = "custom-user"\n',
        )

        merged = config_utils.load_central_config(project)
        self.assertEqual(
            merged["modules"]["tea"],
            {
                "a": "shipped",
                "b": "config",
                "c": "custom-team",
                "d": "custom-user",
                "nested": {"keep": True, "override": "team"},
            },
        )

        cli_cfg = _run(GOPRO_SCRIPTS / "resolve_config.py", ["--key", "modules.tea"], cwd=project)
        self.assertEqual(cli_cfg.returncode, 0, cli_cfg.stderr)
        self.assertEqual(json.loads(cli_cfg.stdout)["modules.tea"]["a"], "shipped")
        self.assertEqual(json.loads(cli_cfg.stdout)["modules.tea"]["d"], "custom-user")

        rendered_path = render_skill.render(project, skills / "tea-check")
        self.assertEqual(
            rendered_path.read_text(encoding="utf-8").strip(), "A=shipped|B=config|C=custom-team|D=custom-user"
        )


class CrossSkillRulesAndCustomizeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.empty_home = self.root / "empty-home"
        patcher = mock.patch("pathlib.Path.home", return_value=self.empty_home)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _stage_skill(self, parent: Path, name: str, customize_toml: str) -> Path:
        skill_dir = parent / name
        _write(skill_dir / "customize.toml", customize_toml)
        _write(
            skill_dir / "SKILL.md",
            f"---\nname: {name}\ndescription: 'Skill {name}. Use when testing.'\n---\n\nBody.\n",
        )
        return skill_dir

    def test_rules_matching_filtering_open_tables_and_five_layer_precedence(self):
        project = self.root / "proj"
        ws = self.root / "ws"
        skills = project / ".agents" / "skills"
        _write(
            project / "_gopro" / "config.toml",
            '[core]\nproject_name = "p"\noutput_folder = "{project-root}/_gopro-output"\n',
        )
        _write(
            ws / "_gopro" / "config.toml", '[core]\nproject_name = "w"\noutput_folder = "{project-root}/_gopro-output"\n'
        )
        _write(project / "docs" / "team.md", "team standard\n")

        eval_skill = self._stage_skill(
            skills,
            "gopro-eval",
            '[workflow]\npersistent_facts = ["shipped"]\non_complete = ""\nreports_folder = "{skill-path}/.eval-results"\n'
            "[workflow.harnesses]\n",
        )
        agent_skill = self._stage_skill(
            skills,
            "gopro-agent-sample",
            '[agent]\nname = "Sample"\nrole = "base"\npersistent_facts = ["shipped-agent"]\n',
        )

        _write(
            project / "_gopro" / "custom" / "rules.toml",
            '[[rules]]\nid = "all-facts"\nmatch = "gopro-*"\n[rules.workflow]\npersistent_facts = ["team-rule", "file:docs/team.md"]\n'
            'nonexistent_field = "silently-ignored"\n'
            '[rules.workflow.harnesses.codex]\ncommand = ["codex", "{prompt}"]\n'
            '[rules.agent]\npersistent_facts = ["agent-team-rule"]\n'
            '[[rules]]\nmatch = ["gopro-eval"]\nsurface = "workflow"\n[rules.workflow]\non_complete = "rule-complete"\n',
        )
        _write(
            project / "_gopro" / "custom" / "gopro-eval.toml",
            '[workflow]\npersistent_facts = ["team-skill"]\non_complete = "skill-complete"\n',
        )
        _write(
            project / "_gopro" / "custom" / "rules.user.toml",
            '[[rules]]\nmatch = "gopro-eval"\n[rules.workflow]\npersistent_facts = ["user-rule"]\n',
        )
        _write(
            project / "_gopro" / "custom" / "gopro-eval.user.toml",
            '[workflow]\npersistent_facts = ["user-skill"]\n',
        )

        merged_eval = config_utils.load_customization(project, eval_skill)
        self.assertEqual(
            merged_eval["workflow"]["persistent_facts"],
            ["shipped", "team-rule", "file:docs/team.md", "team-skill", "user-rule", "user-skill"],
        )
        self.assertEqual(merged_eval["workflow"]["on_complete"], "skill-complete")
        self.assertEqual(merged_eval["workflow"]["harnesses"], {"codex": {"command": ["codex", "{prompt}"]}})
        self.assertNotIn("nonexistent_field", merged_eval["workflow"])

        merged_agent = config_utils.load_customization(project, agent_skill)
        self.assertEqual(merged_agent["agent"]["persistent_facts"], ["shipped-agent", "agent-team-rule"])
        self.assertNotIn("workflow", merged_agent)

        # Ordered multi-root stacking: ws team rule < ws team skill < repo team rule < repo team skill < ws user < repo user.
        _write(
            ws / "_gopro" / "custom" / "rules.toml",
            '[[rules]]\nmatch = "gopro-eval"\n[rules.workflow]\npersistent_facts = ["ws-team-rule"]\n',
        )
        _write(ws / "_gopro" / "custom" / "gopro-eval.toml", '[workflow]\npersistent_facts = ["ws-team-skill"]\n')
        _write(
            ws / "_gopro" / "custom" / "rules.user.toml",
            '[[rules]]\nmatch = "gopro-eval"\n[rules.workflow]\npersistent_facts = ["ws-user-rule"]\n',
        )
        _write(ws / "_gopro" / "custom" / "gopro-eval.user.toml", '[workflow]\npersistent_facts = ["ws-user-skill"]\n')

        stacked = config_utils.load_customization_for_roots([ws, project], eval_skill)
        self.assertEqual(
            stacked["workflow"]["persistent_facts"],
            [
                "shipped",
                "ws-team-rule",
                "ws-team-skill",
                "team-rule",
                "file:docs/team.md",
                "team-skill",
                "ws-user-rule",
                "ws-user-skill",
                "user-rule",
                "user-skill",
            ],
        )

    def test_rules_validation_and_rendered_skill_integration(self):
        project = self.root / "proj-render"
        skills = project / ".agents" / "skills"
        _write(
            project / "_gopro" / "config.toml",
            '[core]\nproject_name = "pr"\noutput_folder = "{project-root}/_gopro-output"\n',
        )
        skill_dir = self._stage_skill(
            skills,
            "gopro-demo",
            '[workflow]\npersistent_facts = ["base"]\n[workflow.harnesses]\n',
        )
        _write(
            skill_dir / "workflow.md",
            "FACTS={{ workflow.persistent_facts | join(',') }}\n",
        )
        _write(
            project / "_gopro" / "custom" / "rules.toml",
            '[[rules]]\nmatch = "gopro-*"\n[rules.workflow]\npersistent_facts = ["shared"]\n',
        )
        _write(
            project / "_gopro" / "custom" / "gopro-demo.toml",
            '[workflow.harnesses.custom]\ncommand = ["echo", "{prompt}"]\n',
        )
        out = render_skill.render(project, skill_dir).read_text(encoding="utf-8")
        self.assertEqual(out.strip(), "FACTS=base,shared")

        # Incompatible field types in a rule skip safely and surface a warning via check_customization.
        _write(
            project / "_gopro" / "custom" / "rules.toml",
            '[[rules]]\nmatch = "gopro-*"\n[rules.workflow]\npersistent_facts = "not-a-list"\n',
        )
        merged_after_mismatch = config_utils.load_customization(project, skill_dir)
        self.assertEqual(merged_after_mismatch["workflow"]["persistent_facts"], ["base"])
        mismatch_chk = config_utils.check_customization((project,), skill_dir)
        self.assertTrue(mismatch_chk["ok"])
        self.assertEqual([w["kind"] for w in mismatch_chk["warnings"]], ["rule-type-mismatch"])

    def test_resolve_customization_check_and_reserved_custom_files(self):
        self.assertIn("rules.toml", config_utils.RESERVED_CUSTOM_FILES)
        self.assertIn("rules.user.toml", config_utils.RESERVED_CUSTOM_FILES)
        self.assertEqual(config_utils.RESERVED_CUSTOM_FILES, gopro_setup.RESERVED_CUSTOM_FILES)
        self.assertEqual(config_utils.RESERVED_CUSTOM_FILES, migrate_v6.RESERVED_CUSTOM_FILES)
        self.assertEqual(config_utils.RESERVED_CUSTOM_FILES, list_customizable_skills.RESERVED_CUSTOM_FILES)

        project = self.root / "check-proj"
        skills = project / ".agents" / "skills"
        _write(
            project / "_gopro" / "config.toml",
            '[core]\nproject_name = "c"\noutput_folder = "{project-root}/_gopro-output"\n',
        )
        _write(project / "docs" / "real.md", "ok\n")
        skill_dir = self._stage_skill(
            skills,
            "gopro-sample",
            '[workflow]\npersistent_facts = ["base"]\non_complete = ""\n[workflow.harnesses]\n',
        )
        _write(
            project / "_gopro" / "custom" / "rules.toml",
            '[[rules]]\nid = "r1"\nmatch = "gopro-*"\n[rules.workflow]\n'
            'persistent_facts = ["file:docs/real.md", "file:{output_folder}/skip.md", "file:docs/*.md"]\n'
            'other_skill_only = "ignored-with-warning"\n',
        )
        _write(
            project / "_gopro" / "custom" / "gopro-sample.toml",
            '[workflow]\npersistent_facts = ["ok"]\n[workflow.harnesses.local]\ncommand = ["echo"]\n',
        )

        # Warnings only -> exit 0, ok=True.
        ok_res = _run(
            GOPRO_SCRIPTS / "resolve_customization.py",
            ["--skill", str(skill_dir), "--project-root", str(project), "--check"],
            cwd=project,
        )
        self.assertEqual(ok_res.returncode, 0, ok_res.stderr)
        ok_data = json.loads(ok_res.stdout)
        self.assertTrue(ok_data["ok"])
        self.assertEqual(ok_data["errors"], [])
        self.assertEqual(len(ok_data["warnings"]), 1)

        # Per-skill typo and broken concrete file: ref -> exit 1 with structured errors.
        _write(
            project / "_gopro" / "custom" / "gopro-sample.toml",
            '[workflow]\non_compelte = "typo"\npersistent_facts = ["file:docs/missing.md"]\n',
        )
        bad_res = _run(
            GOPRO_SCRIPTS / "resolve_customization.py",
            ["--skill", str(skill_dir), "--project-root", str(project), "--check"],
            cwd=project,
        )
        self.assertEqual(bad_res.returncode, 1)
        bad_data = json.loads(bad_res.stdout)
        self.assertFalse(bad_data["ok"])
        kinds = {err["kind"] for err in bad_data["errors"]}
        self.assertEqual(kinds, {"unknown-key", "missing-file-ref"})

        # migrate_v6.unused_customizations never flags rules.toml / rules.user.toml as unused.
        _write(
            project / "_gopro" / "custom" / "rules.user.toml",
            '[[rules]]\nmatch = "*"\n[rules.workflow]\npersistent_facts = ["u"]\n',
        )
        fake_gopro_skill = skills / "gopro"
        _write(fake_gopro_skill / "SKILL.md", "---\nname: gopro\ndescription: 'GoPro. Use when testing.'\n---\n")
        _write(
            skills / "gpmod-core-tools" / "gpmod.toml",
            '[gpmod]\ncode = "core-tools"\nversion = "7.0.1-next"\nupdate_source = "plugin:local"\n'
            'skills = ["gopro", "gopro-sample"]\npre_install_message = ""\npost_install_message = ""\n',
        )
        _write(
            skills / "gpmod-core-tools" / "SKILL.md",
            "---\nname: gpmod-core-tools\ndescription: 'Core. Use when testing.'\n---\n",
        )
        _write(skill_dir / "gpmod.toml", '[skill]\ngpmod = "gpmod-core-tools"\nsource = "plugin:local"\n')
        _write(fake_gopro_skill / "gpmod.toml", '[skill]\ngpmod = "gpmod-core-tools"\nsource = "plugin:local"\n')
        installation = gopro_setup.discover_installation(fake_gopro_skill, (skills,))
        retirement = gopro_setup.retirement_report(project, fake_gopro_skill, installation, ())
        self.assertEqual(migrate_v6.unused_customizations(project, installation, retirement), [])

    def test_list_customizable_skills_surfaces_central_config_rules_and_modules(self):
        project = self.root / "cust-list"
        skills = project / ".agents" / "skills"
        _write(
            project / "_gopro" / "config.toml",
            '[core]\nproject_name = "c"\noutput_folder = "{project-root}/_gopro-output"\n',
        )
        _write(project / "_gopro" / "custom" / "config.toml", '[core]\noutput_folder = "out"\n')
        _write(
            project / "_gopro" / "custom" / "rules.user.toml",
            '[[rules]]\nmatch = "*"\n[rules.workflow]\npersistent_facts = ["x"]\n',
        )
        _write(
            skills / "gpmod-demo" / "gpmod.toml",
            '[gpmod]\ncode = "demo"\nversion = "1.0.0"\nupdate_source = "plugin:local"\n'
            'skills = ["demo-flow"]\npre_install_message = ""\npost_install_message = ""\n'
            '[[gpmod.config_questions]]\nkey = "workspace_dir"\nprompt = "Where?"\ndefault = "ws"\n'
            '[gpmod.config_defaults]\ndefault_depth = "standard"\n',
        )
        self._stage_skill(skills, "demo-flow", "[workflow]\npersistent_facts = []\n")

        res = _run(CUSTOMIZE_SCRIPT, ["--project-root", str(project), "--skills-root", str(skills)], cwd=project)
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertTrue(data["central_config"]["has_setup_config"])
        self.assertTrue(data["central_config"]["has_team_override"])
        self.assertFalse(data["central_config"]["has_user_override"])
        self.assertEqual(data["central_config"]["setup_owned_files"], ["_gopro/config.toml"])
        self.assertFalse(data["rules"]["has_team_rules"])
        self.assertTrue(data["rules"]["has_user_rules"])
        self.assertEqual(len(data["modules"]), 1)
        self.assertEqual(data["modules"][0]["code"], "demo")
        self.assertEqual(data["modules"][0]["defaults"], {"default_depth": "standard"})
        self.assertEqual(data["modules"][0]["question_keys"], ["workspace_dir"])

    def test_heterogeneous_cross_skill_rule_skips_incompatible_types_and_warns_in_check(self):
        project = self.root / "hetero"
        skills = project / ".agents" / "skills"
        _write(
            project / "_gopro" / "config.toml",
            '[core]\nproject_name = "h"\noutput_folder = "{project-root}/_gopro-output"\n',
        )
        skill_str = self._stage_skill(
            skills,
            "gopro-str-skill",
            '[workflow]\non_complete = ""\npersistent_facts = ["str-base"]\n',
        )
        skill_list = self._stage_skill(
            skills,
            "gopro-list-skill",
            '[workflow]\non_complete = []\npersistent_facts = ["list-base"]\n',
        )
        _write(
            project / "_gopro" / "custom" / "rules.toml",
            '[[rules]]\nid = "shared-finish"\nmatch = "gopro-*"\n\n[rules.workflow]\n'
            'on_complete = "Publish summary"\npersistent_facts = ["shared-fact"]\n',
        )

        # String-typed skill receives both fields; list-typed skill skips incompatible `on_complete` cleanly.
        merged_str = config_utils.load_customization(project, skill_str)
        self.assertEqual(merged_str["workflow"]["on_complete"], "Publish summary")
        self.assertEqual(merged_str["workflow"]["persistent_facts"], ["str-base", "shared-fact"])

        merged_list = config_utils.load_customization(project, skill_list)
        self.assertEqual(merged_list["workflow"]["on_complete"], [])
        self.assertEqual(merged_list["workflow"]["persistent_facts"], ["list-base", "shared-fact"])

        cli_list = _run(
            GOPRO_SCRIPTS / "resolve_customization.py",
            ["--skill", str(skill_list), "--project-root", str(project)],
            cwd=project,
        )
        self.assertEqual(cli_list.returncode, 0, cli_list.stderr)

        chk = _run(
            GOPRO_SCRIPTS / "resolve_customization.py",
            ["--skill", str(skill_list), "--project-root", str(project), "--check"],
            cwd=project,
        )
        self.assertEqual(chk.returncode, 0, chk.stderr)
        report = json.loads(chk.stdout)
        self.assertTrue(report["ok"])
        self.assertEqual(report["errors"], [])
        self.assertEqual([w["kind"] for w in report["warnings"]], ["rule-type-mismatch"])

    def test_home_installed_module_defaults_resolved_without_explicit_root_and_degrades_on_unresolvable_home(self):
        project = self.root / "home-proj"
        _write(
            project / "_gopro" / "config.toml",
            '[core]\nproject_name = "hp"\noutput_folder = "{project-root}/_gopro-output"\n',
        )
        fake_home = self.root / "fake-home"
        _write(
            fake_home / ".agents" / "skills" / "gpmod-acme" / "gpmod.toml",
            '[gpmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "plugin:local"\n'
            'skills = ["acme-run"]\npre_install_message = ""\npost_install_message = ""\n'
            '[gpmod.config_defaults]\ndepth = "deep"\nregion = "us"\n',
        )

        # Home-installed module default resolves with no --root flag.
        res_home = _run(
            GOPRO_SCRIPTS / "resolve_config.py",
            ["--project-root", str(project), "--key", "modules.acme"],
            cwd=project,
            env=_isolated_home_env(fake_home),
        )
        self.assertEqual(res_home.returncode, 0, res_home.stderr)
        self.assertEqual(json.loads(res_home.stdout)["modules.acme"], {"depth": "deep", "region": "us"})

        # Project-local install takes precedence over home install.
        _write(
            project / ".claude" / "skills" / "gpmod-acme" / "gpmod.toml",
            '[gpmod]\ncode = "acme"\nversion = "1.1.0"\nupdate_source = "plugin:local"\n'
            'skills = ["acme-run"]\npre_install_message = ""\npost_install_message = ""\n'
            '[gpmod.config_defaults]\ndepth = "project-shallow"\n',
        )
        res_proj = _run(
            GOPRO_SCRIPTS / "resolve_config.py",
            ["--project-root", str(project), "--key", "modules.acme.depth"],
            cwd=project,
            env=_isolated_home_env(fake_home),
        )
        self.assertEqual(res_proj.returncode, 0, res_proj.stderr)
        self.assertEqual(json.loads(res_proj.stdout)["modules.acme.depth"], "project-shallow")

        # Also verify documented folders like `.agent/skills` and `.cline/skills` discover defaults automatically.
        for extra_rel in (".agent/skills", ".cline/skills"):
            extra_proj = self.root / f"proj-{extra_rel.split('/')[0].lstrip('.')}"
            _write(
                extra_proj / "_gopro" / "config.toml",
                '[core]\nproject_name = "ep"\noutput_folder = "{project-root}/_gopro-output"\n',
            )
            _write(
                extra_proj / extra_rel / "gpmod-docdir" / "gpmod.toml",
                '[gpmod]\ncode = "docdir"\nversion = "1.0.0"\nupdate_source = "plugin:local"\n'
                'skills = ["docdir-run"]\npre_install_message = ""\npost_install_message = ""\n'
                '[gpmod.config_defaults]\ntool_dir = "discovered"\n',
            )
            res_extra = _run(
                GOPRO_SCRIPTS / "resolve_config.py",
                ["--project-root", str(extra_proj), "--key", "modules.docdir.tool_dir"],
                cwd=extra_proj,
                env=_isolated_home_env(self.empty_home),
            )
            self.assertEqual(res_extra.returncode, 0, res_extra.stderr)
            self.assertEqual(json.loads(res_extra.stdout)["modules.docdir.tool_dir"], "discovered")

        # Unresolvable Path.home degrades without error.
        with mock.patch("pathlib.Path.home", side_effect=RuntimeError("no home")):
            layers = config_utils.central_config_layers(project)
        self.assertEqual(config_utils.merge_layers(layers)["modules"]["acme"]["depth"], "project-shallow")

    def test_linked_worktree_fallback_for_rules_user_and_skill_user(self):
        main_repo = self.root / "wt-main"
        wt = self.root / "wt-linked"
        skills = main_repo / ".agents" / "skills"
        self._stage_skill(
            skills,
            "gopro-wt-skill",
            '[workflow]\npersistent_facts = ["shipped"]\non_complete = "shipped"\n',
        )
        _write(
            main_repo / ".gitignore",
            "_gopro/custom/*.user.toml\n",
        )
        _write(
            main_repo / "_gopro" / "config.toml",
            '[core]\nproject_name = "wt"\noutput_folder = "{project-root}/_gopro-output"\n',
        )
        _write(
            main_repo / "_gopro" / "custom" / "rules.toml",
            '[[rules]]\nid = "team-rule"\nmatch = "gopro-*"\n[rules.workflow]\npersistent_facts = ["team-rule"]\n',
        )
        _git(main_repo, "init", "-b", "main")
        _git(main_repo, "config", "user.email", "test@example.com")
        _git(main_repo, "config", "user.name", "Test User")
        _git(main_repo, "add", "-A")
        _git(main_repo, "commit", "--no-verify", "-m", "init")
        _git(main_repo, "worktree", "add", "-b", "feature", str(wt))

        # Gitignored personal files live only in main checkout.
        _write(
            main_repo / "_gopro" / "custom" / "rules.user.toml",
            '[[rules]]\nid = "personal-rule"\nmatch = "gopro-*"\n'
            '[rules.workflow]\npersistent_facts = ["main-user-rule"]\non_complete = "main-user-rule"\n',
        )
        _write(
            main_repo / "_gopro" / "custom" / "gopro-wt-skill.user.toml",
            '[workflow]\npersistent_facts = ["main-user-skill"]\n',
        )

        # Fresh linked worktree inherits both read-only without copying into wt.
        wt_skill = wt / ".agents" / "skills" / "gopro-wt-skill"
        wt_merged = config_utils.load_customization(wt, wt_skill)
        self.assertEqual(
            wt_merged["workflow"]["persistent_facts"],
            ["shipped", "team-rule", "main-user-rule", "main-user-skill"],
        )
        self.assertEqual(wt_merged["workflow"]["on_complete"], "main-user-rule")
        self.assertFalse((wt / "_gopro" / "custom" / "rules.user.toml").exists())
        self.assertFalse((wt / "_gopro" / "custom" / "gopro-wt-skill.user.toml").exists())

        chk_res = _run(
            GOPRO_SCRIPTS / "resolve_customization.py",
            ["--skill", str(wt_skill), "--project-root", str(wt), "--check"],
            cwd=wt,
        )
        self.assertEqual(chk_res.returncode, 0, chk_res.stderr)
        chk_data = json.loads(chk_res.stdout)
        self.assertTrue(chk_data["ok"])
        self.assertTrue(any("rules.user.toml" in p for p in chk_data["checked_files"]))
        self.assertTrue(any("gopro-wt-skill.user.toml" in p for p in chk_data["checked_files"]))

        # Creating worktree-local rules.user.toml shadows main checkout rules.user.toml cleanly.
        _write(
            wt / "_gopro" / "custom" / "rules.user.toml",
            '[[rules]]\nid = "wt-rule"\nmatch = "gopro-*"\n[rules.workflow]\non_complete = "wt-local"\n',
        )
        wt_shadowed = config_utils.load_customization(wt, wt_skill)
        self.assertEqual(wt_shadowed["workflow"]["on_complete"], "wt-local")
        self.assertNotIn("main-user-rule", wt_shadowed["workflow"]["persistent_facts"])
        self.assertIn("main-user-skill", wt_shadowed["workflow"]["persistent_facts"])

    def test_resolve_config_check_validates_central_overrides_and_open_default_tables(self):
        project = self.root / "central-check"
        skills = project / ".agents" / "skills"
        _write(
            skills / "gpmod-acme" / "gpmod.toml",
            '[gpmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "plugin:local"\n'
            'skills = ["acme-run"]\npre_install_message = ""\npost_install_message = ""\n'
            '[[gpmod.config_questions]]\nkey = "workspace_dir"\nprompt = "Dir?"\ndefault = "ws"\n'
            '[gpmod.config_defaults]\ndepth = "deep"\n[gpmod.config_defaults.hooks]\npost_run = ""\n',
        )
        setup_text = '[core]\nproject_name = "cc"\noutput_folder = "{project-root}/_gopro-output"\n'
        _write(project / "_gopro" / "config.toml", setup_text)
        _write(
            project / "_gopro" / "custom" / "config.toml",
            '[core]\noutput_folder = "team-out"\n[modules.acme]\ndepth = "custom"\n'
            '[modules.acme.hooks]\npost_run = "echo ok"\n',
        )
        _write(
            project / "_gopro" / "custom" / "config.user.toml",
            '[core]\nactive_initiative = "init-1"\n[modules.acme]\nworkspace_dir = "mine"\n',
        )

        ok_res = _run(
            GOPRO_SCRIPTS / "resolve_config.py",
            ["--project-root", str(project), "--check"],
            cwd=project,
            env=_isolated_home_env(self.empty_home),
        )
        self.assertEqual(ok_res.returncode, 0, ok_res.stderr)
        ok_data = json.loads(ok_res.stdout)
        self.assertTrue(ok_data["ok"])
        self.assertEqual((project / "_gopro" / "config.toml").read_text(encoding="utf-8"), setup_text)

        # --check cannot combine with --key.
        combo = _run(
            GOPRO_SCRIPTS / "resolve_config.py",
            ["--project-root", str(project), "--check", "--key", "core"],
            cwd=project,
        )
        self.assertNotEqual(combo.returncode, 0)

        # Typo in [core] and typo in [modules.acme] both fail loudly.
        _write(project / "_gopro" / "custom" / "config.toml", '[core]\noutput_foldr = "typo"\n')
        _write(project / "_gopro" / "custom" / "config.user.toml", '[modules.acme]\ndpth = "typo"\n')
        bad_res = _run(
            GOPRO_SCRIPTS / "resolve_config.py",
            ["--project-root", str(project), "--check"],
            cwd=project,
            env=_isolated_home_env(self.empty_home),
        )
        self.assertEqual(bad_res.returncode, 1)
        bad_data = json.loads(bad_res.stdout)
        self.assertEqual({e["kind"] for e in bad_data["errors"]}, {"unknown-core-key", "unknown-module-key"})

        # Unknown module and malformed [core.knowledge_sources] fail loudly.
        _write(project / "_gopro" / "custom" / "config.toml", "[modules.bogus]\nx = 1\n")
        _write(
            project / "_gopro" / "custom" / "config.user.toml",
            '[core.knowledge_sources.bad]\nkind = "path"\n',
        )
        bad_mod = _run(
            GOPRO_SCRIPTS / "resolve_config.py",
            ["--project-root", str(project), "--check"],
            cwd=project,
            env=_isolated_home_env(self.empty_home),
        )
        self.assertEqual(bad_mod.returncode, 1)
        bad_mod_kinds = {e["kind"] for e in json.loads(bad_mod.stdout)["errors"]}
        self.assertEqual(bad_mod_kinds, {"unknown-module", "invalid-core-block"})

    def test_multi_root_central_config_layer_precedence(self):
        outer = self.root / "outer"
        inner = self.root / "inner"
        _write(
            inner / ".agents" / "skills" / "gpmod-acme" / "gpmod.toml",
            '[gpmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "plugin:local"\n'
            'skills = ["acme-run"]\npre_install_message = ""\npost_install_message = ""\n'
            '[gpmod.config_defaults]\ndefault_only = "d"\nouter_beats_default = "d"\n',
        )
        _write(outer / "_gopro" / "config.toml", '[core]\nshared = "outer-team"\npers_vs_team = "outer-team"\n')
        _write(outer / "_gopro" / "custom" / "config.user.toml", '[core]\npers_vs_team = "outer-user"\n')
        _write(
            inner / "_gopro" / "config.toml",
            '[core]\nshared = "inner-team"\npers_vs_team = "inner-team"\n[modules.acme]\nouter_beats_default = "t"\n',
        )
        _write(inner / "_gopro" / "custom" / "config.user.toml", '[core]\ninner_user = "iu"\n')

        layers = config_utils.central_config_layers_for_roots((outer, inner))
        merged = config_utils.merge_layers(layers)
        # All team layers across roots come before all personal layers across roots.
        self.assertEqual(merged["core"]["shared"], "inner-team")
        self.assertEqual(merged["core"]["pers_vs_team"], "outer-user")
        self.assertEqual(merged["core"]["inner_user"], "iu")
        self.assertEqual(merged["modules"]["acme"], {"default_only": "d", "outer_beats_default": "t"})

    def test_edge_cases_prefix_collision_scan_reads_duplicate_rule_id_scalar_types(self):
        # 1. gpmod_utils.parse_defaults rejects prefix collisions and empty nested tables.
        gpmod_path = self.root / "gpmod-edge" / "gpmod.toml"
        _write(
            gpmod_path,
            '[gpmod]\ncode = "edge"\nversion = "1.0.0"\nupdate_source = "github:acme/mods"\n'
            'skills = ["edge-run"]\npre_install_message = ""\npost_install_message = ""\n'
            '[[gpmod.config_questions]]\nkey = "thresholds.mode"\nprompt = "Mode?"\ndefault = "fast"\n'
            '[gpmod.config_defaults]\nthresholds = "flat"\n',
        )
        with self.assertRaisesRegex(Exception, "conflicts with config question"):
            gpmod_utils.read_gpmod_file(gpmod_path)

        # 2. scan_config_reads accepts dotted-prefix and leaf reads under [gpmod.config_defaults], flagging unknown keys.
        scan_repo = self.root / "scan-open"
        _write(
            scan_repo / "skills" / "gpmod-open" / "gpmod.toml",
            '[gpmod]\ncode = "open"\nversion = "1.0.0"\nupdate_source = "github:acme/mods/skills"\n'
            'skills = ["open-run"]\npre_install_message = ""\npost_install_message = ""\n'
            '[gpmod.config_defaults.hooks]\npre_step = ""\n',
        )
        _write(
            scan_repo / "skills" / "gpmod-open" / "SKILL.md",
            "---\nname: gpmod-open\ndescription: 'Open. Use when testing.'\n---\n",
        )
        _write(
            scan_repo / "skills" / "open-run" / "gpmod.toml",
            '[skill]\ngpmod = "gpmod-open"\nsource = "github:acme/mods/skills"\n',
        )
        _write(
            scan_repo / "skills" / "open-run" / "SKILL.md",
            "---\nname: open-run\ndescription: 'Run. Use when testing.'\n---\n"
            '`uv run "{project-root}/_gopro/scripts/resolve_config.py" --key modules.open.hooks '
            "--key modules.open.hooks.pre_step --key modules.open.undeclared_key`\n",
        )
        scan_res = _run(SCAN_READS_SCRIPT, [str(scan_repo / "skills")], cwd=scan_repo)
        self.assertEqual(scan_res.returncode, 0, scan_res.stderr)
        scan_payload = json.loads(scan_res.stdout)
        self.assertEqual([u["key"] for u in scan_payload["unasked"]], ["modules.open.undeclared_key"])

        # 3. Duplicate rule ids, scalar int-vs-str per-skill mismatch, --check --key, no-root warning, malformed defaults.
        proj = self.root / "edge-proj"
        skills = proj / ".agents" / "skills"
        skill_dir = self._stage_skill(skills, "gopro-edge", "[workflow]\nretries = 2\n")
        _write(
            proj / "_gopro" / "config.toml",
            '[core]\nproject_name = "e"\noutput_folder = "{project-root}/_gopro-output"\n',
        )
        _write(
            proj / "_gopro" / "custom" / "rules.toml",
            '[[rules]]\nid = "dup"\nmatch = "*"\n[rules.workflow]\nretries = 1\n'
            '[[rules]]\nid = "dup"\nmatch = "*"\n[rules.workflow]\nretries = 3\n',
        )
        _write(proj / "_gopro" / "custom" / "gopro-edge.toml", '[workflow]\nretries = "bad"\n')

        chk = config_utils.check_customization((proj,), skill_dir)
        self.assertFalse(chk["ok"])
        self.assertEqual({e["kind"] for e in chk["errors"]}, {"type-mismatch", "invalid-rules"})

        combo = _run(
            GOPRO_SCRIPTS / "resolve_customization.py",
            ["--skill", str(skill_dir), "--project-root", str(proj), "--check", "--key", "workflow"],
            cwd=proj,
        )
        self.assertNotEqual(combo.returncode, 0)

        no_root = config_utils.check_customization((), skill_dir)
        self.assertTrue(no_root["ok"])
        self.assertEqual([w["kind"] for w in no_root["warnings"]], ["no-project-root"])

        _write(
            skills / "gpmod-bad" / "gpmod.toml",
            '[gpmod]\ncode = "bad"\nversion = "1.0.0"\nupdate_source = "plugin:local"\n'
            'skills = ["gopro-edge"]\npre_install_message = ""\npost_install_message = ""\n'
            'config_defaults = "not-a-table"\n',
        )
        # Normal central_config_layers skips bad defaults cleanly; check_central_config surfaces the manifest error.
        self.assertGreaterEqual(len(config_utils.central_config_layers(proj)), 1)
        central_chk = config_utils.check_central_config((proj,))
        self.assertFalse(central_chk["ok"])
        self.assertIn("invalid-module-defaults", {e["kind"] for e in central_chk["errors"]})

    def test_render_roots_sibling_defaults_list_elements_and_harness_checks(self):
        # 1. render() honors explicit skill_roots before home skill_dir.parent.
        proj = self.root / "render-prio"
        proj_skills = proj / ".claude" / "skills"
        home_skills = self.root / "home-skills"
        _write(
            proj / "_gopro" / "config.toml",
            '[core]\nproject_name = "rp"\noutput_folder = "{project-root}/_gopro-output"\n',
        )
        _write(
            proj_skills / "gpmod-acme" / "gpmod.toml",
            '[gpmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "plugin:local"\n'
            'skills = ["acme-home"]\npre_install_message = ""\npost_install_message = ""\n'
            '[gpmod.config_defaults]\ndepth = "from-project"\n',
        )
        _write(
            home_skills / "gpmod-acme" / "gpmod.toml",
            '[gpmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "plugin:local"\n'
            'skills = ["acme-home"]\npre_install_message = ""\npost_install_message = ""\n'
            '[gpmod.config_defaults]\ndepth = "from-home"\n',
        )
        _write(
            home_skills / "acme-home" / "SKILL.md",
            "---\nname: acme-home\ndescription: 'Home. Use when testing.'\n---\n",
        )
        _write(
            home_skills / "acme-home" / "workflow.md",
            "DEPTH={{ config.modules.acme.depth }}\n",
        )
        rendered = render_skill.render(
            proj,
            home_skills / "acme-home",
            skill_roots=(proj_skills, home_skills),
        )
        self.assertEqual(rendered.read_text(encoding="utf-8").strip(), "DEPTH=from-project")

        # 2. gpmod_utils.parse_defaults allows populated table siblings alongside a question, still rejects exact collision.
        sib_gpmod = self.root / "gpmod-sib" / "gpmod.toml"
        _write(
            sib_gpmod,
            '[gpmod]\ncode = "sib"\nversion = "1.0.0"\nupdate_source = "github:acme/mods"\n'
            'skills = ["sib-run"]\npre_install_message = ""\npost_install_message = ""\n'
            '[[gpmod.config_questions]]\nkey = "thresholds.mode"\nprompt = "Mode?"\ndefault = "fast"\n'
            "[gpmod.config_defaults.thresholds]\nmax_retries = 2\n",
        )
        sib_parsed = gpmod_utils.read_gpmod_file(sib_gpmod)
        assert sib_parsed is not None and sib_parsed.gpmod is not None
        self.assertEqual(
            sib_parsed.gpmod.config_defaults,
            (gpmod_utils.ConfigDefault("sib", "thresholds.max_retries", 2),),
        )

        exact_gpmod = self.root / "gpmod-exact" / "gpmod.toml"
        _write(
            exact_gpmod,
            '[gpmod]\ncode = "exact"\nversion = "1.0.0"\nupdate_source = "github:acme/mods"\n'
            'skills = ["exact-run"]\npre_install_message = ""\npost_install_message = ""\n'
            '[[gpmod.config_questions]]\nkey = "thresholds"\nprompt = "Thresholds?"\ndefault = "all"\n'
            "[gpmod.config_defaults.thresholds]\nmax_retries = 2\n",
        )
        with self.assertRaisesRegex(Exception, "conflicts with config question"):
            gpmod_utils.read_gpmod_file(exact_gpmod)

        # 3. Rule list elements validate item types (skip with warning in rules; fail in per-skill overrides).
        skill_list = self._stage_skill(proj_skills, "gopro-list-check", '[workflow]\npersistent_facts = ["ok"]\n')
        _write(
            proj / "_gopro" / "custom" / "rules.toml",
            '[[rules]]\nid = "bad-elem"\nmatch = "*"\n[rules.workflow]\npersistent_facts = [1]\n',
        )
        loaded_rule_list = config_utils.load_customization(proj, skill_list)
        self.assertEqual(loaded_rule_list["workflow"]["persistent_facts"], ["ok"])
        chk_rule_list = config_utils.check_customization((proj,), skill_list)
        self.assertTrue(chk_rule_list["ok"])
        self.assertEqual([w["kind"] for w in chk_rule_list["warnings"]], ["rule-type-mismatch"])

        _write(proj / "_gopro" / "custom" / "gopro-list-check.toml", "[workflow]\npersistent_facts = [1]\n")
        chk_override_list = config_utils.check_customization((proj,), skill_list)
        self.assertFalse(chk_override_list["ok"])
        self.assertEqual([e["kind"] for e in chk_override_list["errors"]], ["type-mismatch"])

        # 4. check_central_config validates per-harness models and capabilities subtables.
        _write(
            proj / "_gopro" / "custom" / "config.user.toml",
            '[core.models.claude]\nstandard = 42\n[core.capabilities.claude]\nsubagents = "yes"\n',
        )
        harness_chk = config_utils.check_central_config((proj,))
        self.assertFalse(harness_chk["ok"])
        self.assertEqual({e["key"] for e in harness_chk["errors"]}, {"core.models.claude", "core.capabilities.claude"})


if __name__ == "__main__":
    unittest.main()
