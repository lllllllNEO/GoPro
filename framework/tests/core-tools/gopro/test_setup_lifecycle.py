import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
GOPRO_SKILL_SRC = REPO_ROOT / "skills/core-tools/gopro"
SCRIPTS_SRC = GOPRO_SKILL_SRC / "scripts"
CUSTOMIZE_SCRIPT = REPO_ROOT / "skills/core-tools/gopro-customize/scripts/list_customizable_skills.py"
VALIDATE_SKILLS = REPO_ROOT / "tools/validate_skills.py"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


config_utils = _load_module("gopro_config_utils_lifecycle", SCRIPTS_SRC / "config_utils.py")
setup = _load_module("gopro_setup_lifecycle", SCRIPTS_SRC / "setup.py")
migrate_v6 = _load_module("gopro_migrate_v6_lifecycle", SCRIPTS_SRC / "migrate_v6.py")
list_customizable = _load_module("gopro_list_customizable_lifecycle", CUSTOMIZE_SCRIPT)
validate_skills = _load_module("gopro_validate_skills_lifecycle", VALIDATE_SKILLS)


def _write_gpmod(folder: Path, text: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "gpmod.toml").write_text(text, encoding="utf-8")


class SetupLifecycleEnhancementTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()

    def test_reserved_custom_files_shared_and_preserved_by_migrate_v6(self):
        self.assertEqual(
            config_utils.RESERVED_CUSTOM_FILES,
            frozenset(
                {
                    "config.toml",
                    "config.user.toml",
                    "rules.toml",
                    "rules.user.toml",
                    "gopro-state.user.toml",
                }
            ),
        )
        self.assertEqual(setup.RESERVED_CUSTOM_FILES, config_utils.RESERVED_CUSTOM_FILES)
        self.assertEqual(migrate_v6.RESERVED_CUSTOM_FILES, config_utils.RESERVED_CUSTOM_FILES)

        project = self.root / "project"
        skills = project / ".claude" / "skills"
        gopro_skill = skills / "gopro"
        shutil.copytree(GOPRO_SKILL_SRC, gopro_skill)
        _write_gpmod(
            skills / "gpmod-core-tools",
            """
[gpmod]
code = "core-tools"
version = "1.0.0"
update_source = "github:lllllllNEO/GoPro/framework/skills/core-tools"
skills = ["gopro"]
""",
        )
        setup.setup(project, gopro_skill, roots=(skills,))
        custom = project / "_gopro" / "custom"
        state_file = custom / "gopro-state.user.toml"
        state_file.write_text("first_run_offered = true\n", encoding="utf-8")
        rules_file = custom / "rules.toml"
        rules_file.write_text(
            '[[rules]]\nid = "team"\nmatch = "gopro-*"\n\n[rules.workflow]\npersistent_facts = ["Check docs"]\n',
            encoding="utf-8",
        )
        rules_user_file = custom / "rules.user.toml"
        rules_user_file.write_text(
            '[[rules]]\nid = "personal"\nmatch = "gopro-*"\n\n[rules.workflow]\npersistent_facts = ["Check docs"]\n',
            encoding="utf-8",
        )
        stray_file = custom / "gopro-nonexistent.toml"
        stray_file.write_text('[workflow]\na = "b"\n', encoding="utf-8")

        installation = setup.discover_installation(gopro_skill, (skills,))
        retirement = setup.retirement_report(project, gopro_skill, installation, ())
        unused = migrate_v6.unused_customizations(project, installation, retirement)
        self.assertNotIn("gopro-state.user.toml", unused)
        self.assertNotIn("rules.toml", unused)
        self.assertNotIn("rules.user.toml", unused)
        self.assertIn("gopro-nonexistent.toml", unused)

        cleaned = migrate_v6.clean(project, gopro_skill, roots=(skills,))
        self.assertTrue(state_file.is_file())
        self.assertTrue(rules_file.is_file())
        self.assertTrue(rules_user_file.is_file())
        self.assertFalse(stray_file.exists())
        self.assertEqual(cleaned["removed_customizations"], ["_gopro/custom/gopro-nonexistent.toml"])
        self.assertEqual(list_customizable.RESERVED_CUSTOM_FILES, config_utils.RESERVED_CUSTOM_FILES)

        # Listing customizable skills must never execute project _gopro/scripts/config_utils.py.
        (skills / "sample-custom").mkdir()
        (skills / "sample-custom" / "customize.toml").write_text("[workflow]\n", encoding="utf-8")
        (project / "_gopro" / "scripts" / "config_utils.py").write_text(
            'raise RuntimeError("untrusted project code executed")\n',
            encoding="utf-8",
        )
        scan = list_customizable.scan_skills([skills], project)
        self.assertEqual(scan["errors"], [])
        self.assertEqual([w["name"] for w in scan["workflows"]], ["sample-custom"])

    def test_full_setup_includes_core_answers_and_respects_custom_layers(self):
        project = self.root / "my-app"
        skills = project / ".claude" / "skills"
        gopro_skill = skills / "gopro"
        shutil.copytree(GOPRO_SKILL_SRC, gopro_skill)
        _write_gpmod(
            skills / "gpmod-core-tools",
            """
[gpmod]
code = "core-tools"
version = "1.0.0"
update_source = "github:lllllllNEO/GoPro/framework/skills/core-tools"
skills = ["gopro"]
""",
        )

        report = setup.setup(project, gopro_skill, roots=(skills,))
        self.assertIn("core", report["answers"])
        core_by_key = {item["key"]: item for item in report["answers"]["core"]}
        self.assertEqual(core_by_key["project_name"]["value"], "my-app")
        self.assertEqual(core_by_key["output_folder"]["value"], "{project-root}/_gopro-output")
        self.assertEqual(core_by_key["output_folder"]["file"], "_gopro/config.toml")

        # Custom layer override surfaces the winning file.
        (project / "_gopro" / "custom" / "config.toml").write_text(
            '[core]\noutput_folder = "../shared-output"\n', encoding="utf-8"
        )
        report2 = setup.setup(project, gopro_skill, roots=(skills,))
        core_by_key2 = {item["key"]: item for item in report2["answers"]["core"]}
        self.assertEqual(core_by_key2["output_folder"]["value"], "../shared-output")
        self.assertEqual(core_by_key2["output_folder"]["file"], "_gopro/custom/config.toml")

        # Module-scoped setup does not inject core answers.
        scoped = setup.setup(project, gopro_skill, module="core-tools", roots=(skills,))
        self.assertNotIn("core", scoped["answers"])

    def test_status_reports_changelog_url_and_mixed_scope_warning(self):
        project = self.root / "project"
        project_skills = project / ".claude" / "skills"
        global_skills = self.root / "global-skills"
        remote = self.root / "remote"
        gopro_skill = project_skills / "gopro"
        shutil.copytree(GOPRO_SKILL_SRC, gopro_skill)

        _write_gpmod(
            project_skills / "gpmod-core-tools",
            f'[gpmod]\ncode = "core-tools"\nversion = "1.0.0"\nupdate_source = "file:{(remote / "core").as_posix()}"\nskills = ["gopro"]\n',
        )
        _write_gpmod(
            remote / "core" / "gpmod-core-tools",
            '[gpmod]\ncode = "core-tools"\nversion = "1.1.0"\nupdate_source = "github:lllllllNEO/GoPro/framework/skills/core-tools"\nchangelog_url = "https://github.com/lllllllNEO/GoPro/releases"\n',
        )
        _write_gpmod(
            global_skills / "gpmod-ext",
            f'[gpmod]\ncode = "ext"\nversion = "1.0.0"\nupdate_source = "file:{(remote / "ext").as_posix()}"\nskills = []\n',
        )
        _write_gpmod(
            remote / "ext" / "gpmod-ext",
            '[gpmod]\ncode = "ext"\nversion = "1.0.0"\nupdate_source = "github:example/ext"\n',
        )

        status = setup.status_report(project, gopro_skill, roots=(project_skills, global_skills))
        self.assertTrue(status["scopes"]["mixed"])
        self.assertIn("scope_warning", status)
        core = next(m for m in status["modules"] if m["module"] == "core-tools")
        self.assertEqual(core["update"]["state"], "newer-available")
        self.assertEqual(
            core["update"]["changelog_url"],
            "https://github.com/lllllllNEO/GoPro/releases",
        )
        # Derived github releases URL when no explicit changelog_url is set.
        self.assertEqual(
            setup.module_changelog_url("github:lllllllNEO/GoPro/framework/skills/method"),
            "https://github.com/lllllllNEO/GoPro/releases",
        )

    def test_validate_skills_catalog_parity(self):
        gopro_dir = str(REPO_ROOT / "skills/core-tools/gopro")
        src_dir = str(REPO_ROOT / "skills")
        self.assertEqual(validate_skills.validate_module_catalog(gopro_dir, src_dir), [])

        # Missing bundled module must fail CATALOG-01.
        fake_src = self.root / "fake-skills"
        fake_gopro = fake_src / "core-tools" / "gopro"
        (fake_gopro / "assets").mkdir(parents=True)
        (fake_gopro / "assets" / "modules.toml").write_text(
            """
[[modules]]
code = "core-tools"
name = "Core Tools"
summary = "Core"
best_for = "Everyone"
source = "github:lllllllNEO/GoPro/framework/skills/core-tools"
record_folder = "gpmod-core-tools"
docs_url = "https://github.com/lllllllNEO/GoPro#readme"
tier = "core"
""",
            encoding="utf-8",
        )
        _write_gpmod(
            fake_src / "core-tools" / "gpmod-core-tools",
            '[gpmod]\ncode = "core-tools"\nversion = "1.0.0"\nupdate_source = "github:lllllllNEO/GoPro/framework/skills/core-tools"\n',
        )
        _write_gpmod(
            fake_src / "extra" / "gpmod-extra",
            '[gpmod]\ncode = "extra"\nversion = "1.0.0"\nupdate_source = "github:lllllllNEO/GoPro/framework/skills/extra"\n',
        )
        findings = validate_skills.validate_module_catalog(str(fake_gopro), str(fake_src))
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["rule"], "CATALOG-01")
        self.assertIn("extra", findings[0]["detail"])

        # Duplicate bundled module codes must report both the duplicate and any earlier record mismatch.
        _write_gpmod(
            fake_src / "aaa-dup" / "gpmod-wrong",
            '[gpmod]\ncode = "core-tools"\nversion = "1.0.0"\nupdate_source = "github:example/wrong"\n',
        )
        dup_findings = validate_skills.validate_module_catalog(str(fake_gopro), str(fake_src))
        dup_titles = {f["title"] for f in dup_findings}
        self.assertIn("Duplicate Bundled Module Code", dup_titles)
        self.assertIn("Bundled Module Catalog Source Mismatch", dup_titles)
        self.assertIn("Bundled Module Catalog Record Folder Mismatch", dup_titles)

    def test_pycache_and_pyc_never_copied_or_flagged_stale(self):
        project = self.root / "pycache-app"
        skills = project / ".claude" / "skills"
        gopro_skill = skills / "gopro"
        shutil.copytree(GOPRO_SKILL_SRC, gopro_skill)
        _write_gpmod(
            skills / "gpmod-core-tools",
            '[gpmod]\ncode = "core-tools"\nversion = "1.0.0"\nupdate_source = "github:lllllllNEO/GoPro/framework/skills/core-tools"\nskills = ["gopro"]\n',
        )
        # Plant __pycache__/*.pyc in the source skill scripts folder
        src_cache = gopro_skill / "scripts" / "__pycache__"
        src_cache.mkdir(exist_ok=True)
        (src_cache / "frontmatter.cpython-311.pyc").write_bytes(b"pyc-bytes")

        setup.setup(project, gopro_skill, roots=(skills,))
        dest_scripts = project / "_gopro" / "scripts"
        self.assertFalse((dest_scripts / "__pycache__").exists())

        # Even if Python later drops a __pycache__ in _gopro/scripts/, tree_state stays current.
        dest_cache = dest_scripts / "__pycache__"
        dest_cache.mkdir()
        (dest_cache / "frontmatter.cpython-311.pyc").write_bytes(b"pyc-bytes")
        self.assertEqual(
            setup.tree_state(dest_scripts, setup.shared_scripts_tree(gopro_skill / "scripts")),
            "current",
        )

    def test_roster_brief_emits_compact_intros_and_groups(self):
        roster = _load_module("gopro_roster_brief_test", SCRIPTS_SRC / "roster.py")
        skills = self.root / "roster-skills"
        shutil.copytree(REPO_ROOT / "skills/method/gpmod-method", skills / "gpmod-method")
        shutil.copytree(REPO_ROOT / "skills/method/gopro-agent-pm", skills / "gopro-agent-pm")
        full = roster.collect([skills])
        brief = roster.brief_report(full)
        self.assertEqual(len(brief["agents"]), 1)
        PM = brief["agents"][0]
        self.assertEqual(PM["name"], "PM")
        self.assertIn("Product Manager", PM["intro"])
        self.assertNotIn("persona", PM)
        self.assertEqual(brief["groups"], [{"id": "product-team", "name": "The Product Team", "module": "method"}])


if __name__ == "__main__":
    unittest.main()
