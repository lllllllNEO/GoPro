import contextlib
import importlib.util
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

VALIDATOR = Path(__file__).resolve().parents[3] / "skills/core-tools/gopro/scripts/validate_manifests.py"

SOURCE = "github:lllllllNEO/GoPro/skills"
MESSAGES = 'pre_install_message = ""\npost_install_message = ""\n'

METHOD_RECORD = (
    "[gpmod]\n"
    'code = "method"\n'
    'version = "{version}"\n'
    f'update_source = "{SOURCE}"\n'
    'skills = ["gopro-build", "gopro-fixture-a"]\n'
    'required_skills = ["gopro"]\n'
    f"{MESSAGES}"
    "\n"
    "[[gpmod.knowledge]]\n"
    'path = "delivery-help.md"\n'
    'skills = ["gopro-build"]\n'
)

CORE_TOOLS_RECORD = (
    "[gpmod]\n"
    'code = "core-tools"\n'
    'version = "{version}"\n'
    f'update_source = "{SOURCE}"\n'
    'skills = ["gopro", "gopro-flow"]\n'
    f"{MESSAGES}"
)

SKILL = f'[skill]\ngpmod = "{{gpmod}}"\nsource = "{SOURCE}"\n'

ROSTER = (
    "[[members]]\n"
    'code = "gopro-build"\n'
    'skill = "gopro-build"\n'
    'name = "DEV"\n'
    "\n"
    "[[members]]\n"
    'code = "guest"\n'
    'name = "Guest"\n'
    "\n"
    "[[groups]]\n"
    'id = "team"\n'
    'members = ["gopro-build", "guest"]\n'
)

MEMBERS = {"gpmod-method": ("gopro-build", "gopro-fixture-a"), "gpmod-core-tools": ("gopro", "gopro-flow")}


def load_module(name: str, path: Path):
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


vm = load_module("validate_manifests", VALIDATOR)


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def make_tree(root: Path, version: str = "6.11.0-next") -> None:
    skills = root / "skills"
    write(skills / "gpmod-method" / "gpmod.toml", METHOD_RECORD.format(version=version))
    write(skills / "gpmod-method" / "help" / "help.md", "# help\n")
    write(skills / "gpmod-method" / "delivery-help.md", "# delivery\n")
    write(skills / "gpmod-method" / "roster.toml", ROSTER)
    write(skills / "gpmod-core-tools" / "gpmod.toml", CORE_TOOLS_RECORD.format(version=version))
    write(skills / "gpmod-core-tools" / "help" / "help.md", "# help\n")
    for gpmod, members in MEMBERS.items():
        write(skills / gpmod / "SKILL.md", "# record\n")
        for skill in members:
            write(skills / skill / "gpmod.toml", SKILL.format(gpmod=gpmod))
            write(skills / skill / "SKILL.md", "# skill\n")


class ValidatorCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name).resolve()
        self.skills = self.root / "skills"
        make_tree(self.root)

    def problems(self) -> str:
        return "\n".join(vm.check_repo(self.root).problems)

    def method_record(self, old: str, new: str) -> None:
        path = self.skills / "gpmod-method" / "gpmod.toml"
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        write(path, text.replace(old, new))


class CleanTreeTests(ValidatorCase):
    def test_clean_tree_has_no_problems_and_reports_its_records(self):
        report = vm.check_repo(self.root)
        self.assertEqual(report.problems, ())
        self.assertEqual(
            [path.relative_to(self.root).as_posix() for path in report.records],
            ["skills/gpmod-core-tools/gpmod.toml", "skills/gpmod-method/gpmod.toml"],
        )
        self.assertEqual((report.skills, report.documents), (4, 3))

    def test_unknown_keys_and_tables_are_left_alone(self):
        self.method_record('code = "method"\n', 'code = "method"\nfuture_field = ["anything"]\n')
        path = self.skills / "gpmod-method" / "gpmod.toml"
        write(path, path.read_text(encoding="utf-8") + '\n[builder]\nversion = "9.9.9"\n')
        write(
            self.skills / "gopro-fixture-a" / "gpmod.toml",
            SKILL.format(gpmod="gpmod-method") + "later = true\n\n[extra]\nx = 1\n",
        )
        self.assertEqual(self.problems(), "")

    def test_single_skill_module_is_valid_under_any_folder_name(self):
        write(
            self.skills / "release-notes" / "gpmod.toml",
            '[gpmod]\ncode = "notes"\nversion = "6.11.0-next"\nupdate_source = "github:acme/notes"\n'
            f"{MESSAGES}\n[skill]\n",
        )
        write(self.skills / "release-notes" / "help" / "help.md", "# help\n")
        write(self.skills / "release-notes" / "SKILL.md", "# notes\n")
        self.assertEqual(self.problems(), "")

    def test_module_with_no_skills_is_valid(self):
        write(
            self.skills / "gpmod-rooms" / "gpmod.toml",
            f'[gpmod]\ncode = "rooms"\nversion = "6.11.0-next"\nupdate_source = "{SOURCE}"\n{MESSAGES}',
        )
        write(self.skills / "gpmod-rooms" / "help" / "help.md", "# help\n")
        write(self.skills / "gpmod-rooms" / "SKILL.md", "# rooms\n")
        self.assertEqual(self.problems(), "")

    def test_empty_skills_tree_is_a_problem(self):
        empty = self.root / "empty"
        empty.mkdir()
        self.assertIn("no skills/*/gpmod.toml found", "\n".join(vm.check_repo(empty).problems))

    def test_main_exit_codes(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = vm.main(["--project-root", str(self.root)])
        self.assertEqual(code, 0, err.getvalue())
        self.assertIn("4 skills, 2 module records, 3 knowledge documents", out.getvalue())
        (self.skills / "gopro-flow" / "gpmod.toml").unlink()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = vm.main(["--project-root", str(self.root)])
        self.assertEqual(code, 1)
        self.assertIn("skills/gopro-flow: missing gpmod.toml", err.getvalue())

    def test_run_from_outside_the_gopro_scripts_checks_the_current_directory(self):
        result = subprocess.run(
            [sys.executable, "-B", str(VALIDATOR)], cwd=self.root, capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("gpmod files valid: 4 skills, 2 module records", result.stdout)
        (self.skills / "gopro-flow" / "gpmod.toml").unlink()
        result = subprocess.run(
            [sys.executable, "-B", str(VALIDATOR)], cwd=self.root, capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("skills/gopro-flow: missing gpmod.toml", result.stderr)


class ModuleFolderTests(ValidatorCase):
    """A module's record and skills may sit one level down, in a folder that groups them."""

    def setUp(self):
        super().setUp()
        group = self.skills / "founder"
        source = f"{SOURCE}/founder"
        write(
            group / "gpmod-founder" / "gpmod.toml",
            f'[gpmod]\ncode = "founder"\nversion = "6.11.0-next"\nupdate_source = "{source}"\n'
            f'skills = ["gopro-founder-agent-advisor"]\n{MESSAGES}',
        )
        write(group / "gpmod-founder" / "help" / "help.md", "# help\n")
        write(group / "gpmod-founder" / "SKILL.md", "# record\n")
        write(
            group / "gpmod-founder" / "roster.toml",
            '[[members]]\ncode = "a"\nskill = "gopro-founder-agent-advisor"\nname = "A"\n',
        )
        write(
            group / "gopro-founder-agent-advisor" / "gpmod.toml", f'[skill]\ngpmod = "gpmod-founder"\nsource = "{source}"\n'
        )
        write(group / "gopro-founder-agent-advisor" / "SKILL.md", "# skill\n")

    def test_grouped_module_is_valid_and_its_record_is_reported(self):
        report = vm.check_repo(self.root)
        self.assertEqual(report.problems, ())
        self.assertIn(
            "skills/founder/gpmod-founder/gpmod.toml", [p.relative_to(self.root).as_posix() for p in report.records]
        )

    def test_problems_name_the_grouped_path(self):
        write(self.skills / "founder" / "gopro-founder-agent-advisor" / "gpmod.toml", SKILL.format(gpmod="gpmod-founder"))
        self.assertIn("skills/founder/gopro-founder-agent-advisor/gpmod.toml: [skill] source", self.problems())

    def test_a_grouped_record_without_skill_md_is_reported(self):
        write(
            self.skills / "founder" / "gpmod-extra" / "gpmod.toml",
            f'[gpmod]\ncode = "extra"\nversion = "6.11.0-next"\nupdate_source = "{SOURCE}"\n{MESSAGES}',
        )
        self.assertIn("skills/founder/gpmod-extra: a module record folder must ship SKILL.md", self.problems())

    def test_two_skills_of_one_name_are_a_problem(self):
        write(self.skills / "founder" / "gopro-build" / "SKILL.md", "# skill\n")
        self.assertIn("skills/gopro-build: skills/founder/gopro-build ships a skill of the same name", self.problems())


class FileRuleTests(ValidatorCase):
    def test_skill_folder_without_a_gpmod_file(self):
        write(self.skills / "gopro-orphan" / "SKILL.md", "# orphan\n")
        self.assertIn("skills/gopro-orphan: missing gpmod.toml", self.problems())

    def test_file_the_runtime_parser_rejects(self):
        write(self.skills / "gopro-fixture-a" / "gpmod.toml", 'note = "neither table"\n')
        problems = self.problems()
        self.assertIn("skills/gopro-fixture-a/gpmod.toml: the runtime parser rejects this file", problems)
        self.assertIn("[gpmod] table, a [skill] table, or both", problems)

    def test_record_missing_a_required_key(self):
        self.method_record('version = "6.11.0-next"\n', "")
        problems = self.problems()
        self.assertIn("skills/gpmod-method/gpmod.toml", problems)
        self.assertIn("'gpmod.version'", problems)

    def test_record_missing_an_install_message_key(self):
        for key in ("pre_install_message", "post_install_message"):
            with self.subTest(key=key):
                make_tree(self.root)
                self.method_record(f'{key} = ""\n', "")
                self.assertIn(f"skills/gpmod-method/gpmod.toml: [gpmod] is missing {key!r}", self.problems())

    def test_install_message_that_is_not_a_string(self):
        self.method_record('pre_install_message = ""\n', "pre_install_message = 3\n")
        problems = self.problems()
        self.assertIn("skills/gpmod-method/gpmod.toml: the runtime parser rejects this file", problems)
        self.assertIn("'gpmod.pre_install_message' must be a string", problems)

    def test_skill_missing_a_required_key(self):
        write(self.skills / "gopro-fixture-a" / "gpmod.toml", '[skill]\ngpmod = "gpmod-method"\n')
        problems = self.problems()
        self.assertIn("skills/gopro-fixture-a/gpmod.toml", problems)
        self.assertIn("'skill.source'", problems)

    def test_github_source_with_two_parts_is_accepted(self):
        self.method_record(f'update_source = "{SOURCE}"', 'update_source = "github:o/r"')
        for skill in MEMBERS["gpmod-method"]:
            write(self.skills / skill / "gpmod.toml", '[skill]\ngpmod = "gpmod-method"\nsource = "github:o/r"\n')
        self.assertEqual(self.problems(), "")

    def test_github_source_with_one_part_is_rejected(self):
        write(self.skills / "gopro-fixture-a" / "gpmod.toml", '[skill]\ngpmod = "gpmod-method"\nsource = "github:o"\n')
        self.assertIn("github source must name owner/repo", self.problems())


class RecordRuleTests(ValidatorCase):
    def test_record_folder_not_named_after_its_code(self):
        (self.skills / "gpmod-method").rename(self.skills / "gpmod-gopro-framework")
        for skill in MEMBERS["gpmod-method"]:
            write(self.skills / skill / "gpmod.toml", SKILL.format(gpmod="gpmod-gopro-framework"))
        self.assertIn(
            "skills/gpmod-gopro-framework/gpmod.toml: a module record folder is named 'gpmod-method'", self.problems()
        )

    def test_second_record_for_one_code(self):
        write(
            self.skills / "gpmod-zeta" / "gpmod.toml",
            f'[gpmod]\ncode = "method"\nversion = "6.11.0-next"\nupdate_source = "{SOURCE}"\n\n[skill]\n',
        )
        self.assertIn(
            "skills/gpmod-zeta/gpmod.toml: module code 'method' is already declared by skills/gpmod-method/gpmod.toml",
            self.problems(),
        )

    def test_codes_differing_only_by_case(self):
        write(
            self.skills / "upper" / "gpmod.toml",
            f'[gpmod]\ncode = "Method"\nversion = "6.11.0-next"\nupdate_source = "{SOURCE}"\n\n[skill]\n',
        )
        self.assertIn("module code 'Method' is already declared by", self.problems())

    def test_records_with_different_versions(self):
        self.method_record('version = "6.11.0-next"', 'version = "6.12.0"')
        problems = self.problems()
        self.assertIn("every module record carries one version", problems)
        self.assertIn("gpmod-method has '6.12.0'", problems)

    def test_gpmod_folder_without_a_gpmod_table(self):
        write(self.skills / "gpmod-x" / "gpmod.toml", '[skill]\ngpmod = "gpmod-method"\nsource = "github:o/r"\n')
        self.assertIn("skills/gpmod-x/gpmod.toml: a gpmod-* folder holds a module record", self.problems())

    def test_record_version_that_is_not_semver(self):
        self.method_record('version = "6.11.0-next"', 'version = "1.0"')
        self.assertIn("skills/gpmod-method/gpmod.toml: [gpmod] invalid version '1.0': must be SemVer", self.problems())

    def test_record_version_the_runtime_cannot_order(self):
        for version in ("6.11.0-dev", "6.11.0+build.1"):
            with self.subTest(version=version):
                self.method_record('version = "6.11.0-next"', f'version = "{version}"')
                self.assertIn(f"skills/gpmod-method/gpmod.toml: [gpmod] invalid version {version!r}", self.problems())
                self.method_record(f'version = "{version}"', 'version = "6.11.0-next"')

    def test_record_without_skill_md(self):
        (self.skills / "gpmod-method" / "SKILL.md").unlink()
        self.assertIn("skills/gpmod-method: a module record folder must ship SKILL.md", self.problems())


class RetiredRuleTests(ValidatorCase):
    def retire(self, record: str, lines: str) -> None:
        write(self.skills / record / "retired.toml", lines)

    def test_retired_names_that_no_longer_ship_are_valid(self):
        self.retire(
            "gpmod-method", 'renamed = [{ from = "gopro-old-build", to = "gopro-build" }]\nremoved = ["gopro-gone"]\n'
        )
        self.assertEqual(self.problems(), "")

    def test_a_retired_name_that_still_ships_is_a_problem(self):
        self.retire("gpmod-method", 'removed = ["gopro-fixture-a"]\n')
        self.assertIn("retires 'gopro-fixture-a', but skills/gopro-fixture-a still ships", self.problems())

    def test_a_rename_to_a_skill_the_repository_does_not_ship_is_a_problem(self):
        self.retire("gpmod-method", 'renamed = [{ from = "gopro-old", to = "gopro-missing" }]\n')
        self.assertIn("renames 'gopro-old' to 'gopro-missing', which this repository does not ship", self.problems())

    def test_a_name_retired_by_two_records_is_a_problem(self):
        self.retire("gpmod-method", 'removed = ["gopro-gone"]\n')
        self.retire("gpmod-core-tools", 'removed = ["gopro-gone"]\n')
        self.assertIn("retires 'gopro-gone', which skills/gpmod-", self.problems())

    def test_two_renames_to_one_skill_are_a_problem(self):
        self.retire(
            "gpmod-method",
            'renamed = [{ from = "gopro-a", to = "gopro-build" }, { from = "gopro-b", to = "gopro-build" }]\n',
        )
        self.assertIn("renames more than one skill to 'gopro-build'", self.problems())

    def test_a_retired_file_the_runtime_rejects_is_a_problem(self):
        self.retire("gpmod-method", 'removed = ["gopro-gone", "gopro-gone"]\n')
        self.assertIn("skills/gpmod-method/retired.toml: the runtime parser rejects this file", self.problems())


class StampRuleTests(ValidatorCase):
    def test_record_the_stamper_cannot_stamp(self):
        self.method_record('version = "6.11.0-next"', "version = '6.11.0-next'")
        self.assertIn(
            "skills/gpmod-method/gpmod.toml: stamp_release.py cannot stamp this file: expected exactly one "
            "'version = \"...\"' line inside [gpmod], found 0",
            self.problems(),
        )

    def test_version_lookalike_inside_a_multi_line_string(self):
        self.method_record('code = "method"\n', 'code = "method"\nnote = """\nversion = "x"\n"""\n')
        self.assertIn("cannot stamp this file", self.problems())

    def test_the_check_writes_nothing(self):
        path = self.skills / "gpmod-method" / "gpmod.toml"
        before = path.read_bytes()
        self.assertEqual(self.problems(), "")
        self.assertEqual(path.read_bytes(), before)


class MembershipRuleTests(ValidatorCase):
    def test_skill_naming_a_record_the_repo_lacks(self):
        write(self.skills / "gopro-fixture-a" / "gpmod.toml", SKILL.format(gpmod="gpmod-absent"))
        self.assertIn(
            "skills/gopro-fixture-a/gpmod.toml: [skill] gpmod names 'gpmod-absent', which is not a module record",
            self.problems(),
        )

    def test_skill_naming_a_folder_that_is_not_a_record(self):
        write(self.skills / "gopro-fixture-a" / "gpmod.toml", SKILL.format(gpmod="gopro-build"))
        self.assertIn("[skill] gpmod names 'gopro-build', which is not a module record", self.problems())

    def test_skill_its_record_does_not_list(self):
        write(self.skills / "gopro-extra" / "gpmod.toml", SKILL.format(gpmod="gpmod-method"))
        self.assertIn(
            "skills/gopro-extra/gpmod.toml: [skill] gpmod names 'gpmod-method', but skills/gpmod-method/gpmod.toml "
            "does not list 'gopro-extra'",
            self.problems(),
        )

    def test_listed_skill_the_repo_does_not_ship(self):
        self.method_record('["gopro-build", "gopro-fixture-a"]', '["gopro-build", "gopro-fixture-a", "gopro-typo"]')
        self.assertIn(
            "skills/gpmod-method/gpmod.toml: lists the skill 'gopro-typo', which this repository does not ship",
            self.problems(),
        )

    def test_listed_skill_that_names_another_record(self):
        write(self.skills / "gopro-fixture-a" / "gpmod.toml", SKILL.format(gpmod="gpmod-core-tools"))
        self.assertIn(
            "skills/gpmod-method/gpmod.toml: lists the skill 'gopro-fixture-a', but skills/gopro-fixture-a/gpmod.toml names "
            "'gpmod-core-tools' as its gpmod",
            self.problems(),
        )

    def test_listed_folder_that_is_a_record(self):
        self.method_record('["gopro-build", "gopro-fixture-a"]', '["gopro-build", "gopro-fixture-a", "gpmod-core-tools"]')
        self.assertIn("lists 'gpmod-core-tools', which is a module record", self.problems())

    def test_member_source_differs_from_its_record(self):
        write(self.skills / "gopro-fixture-a" / "gpmod.toml", '[skill]\ngpmod = "gpmod-method"\nsource = "github:o/r"\n')
        self.assertIn(
            f"skills/gopro-fixture-a/gpmod.toml: [skill] source 'github:o/r' differs from skills/gpmod-method/gpmod.toml "
            f"update_source {SOURCE!r}",
            self.problems(),
        )

    def test_record_with_skill_table_left_out_of_its_own_list(self):
        write(
            self.skills / "notes" / "gpmod.toml",
            f'[gpmod]\ncode = "notes"\nversion = "6.11.0-next"\nupdate_source = "{SOURCE}"\nskills = []\n\n[skill]\n',
        )
        self.assertIn("skills/notes/gpmod.toml: holds [skill], but its own [gpmod] skills list leaves", self.problems())


class RequirementRuleTests(ValidatorCase):
    def add(self, folder: str, line: str) -> None:
        path = self.skills / folder / "gpmod.toml"
        write(path, path.read_text(encoding="utf-8") + line)

    def test_plain_names_in_this_repo_are_accepted_in_both_tables(self):
        self.add("gopro-build", 'required_skills = ["gopro"]\nrecommended_skills = ["gopro-fixture-a"]\n')
        self.assertEqual(self.problems(), "")

    def test_required_plain_name_the_repo_lacks(self):
        self.add("gopro-build", 'required_skills = ["gopro-typo"]\n')
        self.assertIn(
            "skills/gopro-build/gpmod.toml: skill.required_skills entry 'gopro-typo' names no skill in this repository",
            self.problems(),
        )

    def test_recommended_plain_name_the_repo_lacks(self):
        self.add("gopro-build", 'recommended_skills = ["gopro-typo"]\n')
        self.assertIn("skill.recommended_skills entry 'gopro-typo' names no skill", self.problems())

    def test_record_plain_name_the_repo_lacks(self):
        self.method_record('required_skills = ["gopro"]', 'required_skills = ["gopro-typo"]')
        self.assertIn(
            "skills/gpmod-method/gpmod.toml: gpmod.required_skills entry 'gopro-typo' names no skill", self.problems()
        )

    def test_table_entry_from_another_repo_is_accepted(self):
        self.add(
            "gopro-build", 'required_skills = [{ skill = "elsewhere", version = "1.0.0", source = "github:o/r" }]\n'
        )
        self.assertEqual(self.problems(), "")

    def test_table_entry_without_a_source(self):
        self.add("gopro-build", 'required_skills = [{ skill = "gopro", version = "6.13.0" }]\n')
        self.assertIn("'skill.required_skills[0].source' must be a string", self.problems())

    def test_version_with_build_metadata(self):
        self.add("gopro-build", f'required_skills = [{{ skill = "gopro", version = "6.13.0+x", source = "{SOURCE}" }}]\n')
        problems = self.problems()
        self.assertIn("entry 'gopro' version '6.13.0+x' carries build metadata", problems)
        self.assertIn("'6.13.0'", problems)

    def test_unorderable_version(self):
        self.add("gopro-build", f'required_skills = [{{ skill = "gopro", version = "6.13", source = "{SOURCE}" }}]\n')
        self.assertIn("'skill.required_skills[0].version' must be an orderable version", self.problems())


class PathRuleTests(ValidatorCase):
    def test_help_file_a_gpmod_folder_does_not_ship(self):
        (self.skills / "gpmod-method" / "help" / "help.md").unlink()
        self.assertIn(
            "skills/gpmod-method/help/help.md, which every gpmod-* folder holds, the module record does not ship",
            self.problems(),
        )

    def test_help_file_is_optional_outside_a_gpmod_folder(self):
        write(
            self.skills / "solo" / "gpmod.toml",
            f'[gpmod]\ncode = "solo"\nversion = "6.11.0-next"\nupdate_source = "{SOURCE}"\n{MESSAGES}\n[skill]\n',
        )
        write(self.skills / "solo" / "SKILL.md", "# skill\n")
        self.assertEqual(self.problems(), "")

    def test_help_symlink(self):
        target = self.skills / "gpmod-method" / "help" / "help.md"
        target.unlink()
        target.symlink_to(self.skills / "gpmod-method" / "delivery-help.md")
        self.assertIn("skills/gpmod-method/help/help.md, which every gpmod-* folder holds, is a symlink", self.problems())

    def test_topic_file_named_in_help_is_valid(self):
        write(self.skills / "gpmod-method" / "help" / "help.md", "# help\n\nSee `help/deep-dive.md`.\n")
        write(self.skills / "gpmod-method" / "help" / "deep-dive.md", "# deep dive\n")
        self.assertEqual(self.problems(), "")

    def test_topic_file_help_never_names(self):
        write(self.skills / "gpmod-method" / "help" / "orphan.md", "# orphan\n")
        self.assertIn("skills/gpmod-method/help/orphan.md is never named in help/help.md", self.problems())

    def test_help_naming_a_topic_file_that_does_not_exist(self):
        write(self.skills / "gpmod-method" / "help" / "help.md", "# help\n\nSee `help/gone.md`.\n")
        self.assertIn(
            "skills/gpmod-method/help/help.md names skills/gpmod-method/help/gone.md, which does not exist",
            self.problems(),
        )

    def test_topic_file_naming_a_topic_that_does_not_exist(self):
        write(self.skills / "gpmod-method" / "help" / "help.md", "# help\n\nSee `help/deep-dive.md`.\n")
        write(self.skills / "gpmod-method" / "help" / "deep-dive.md", "See `help/gone.md`.\n")
        self.assertIn(
            "skills/gpmod-method/help/deep-dive.md names skills/gpmod-method/help/gone.md, which does not exist",
            self.problems(),
        )

    def test_knowledge_naming_the_help_file(self):
        self.method_record('path = "delivery-help.md"', 'path = "help/help.md"')
        self.assertIn("knowledge names 'help/help.md', which is always read", self.problems())

    def test_knowledge_file_the_record_does_not_ship(self):
        (self.skills / "gpmod-method" / "delivery-help.md").unlink()
        self.assertIn(
            "skills/gpmod-method/gpmod.toml: knowledge names 'delivery-help.md', which the module record does not ship",
            self.problems(),
        )

    def test_knowledge_url(self):
        self.method_record('path = "delivery-help.md"', 'path = "https://docs.example.com/help.md"')
        self.assertIn("unsafe value", self.problems())

    def test_knowledge_path_leaving_the_folder(self):
        self.method_record('path = "delivery-help.md"', 'path = "../gopro-build/SKILL.md"')
        self.assertIn("unsafe value", self.problems())

    def test_knowledge_directory(self):
        (self.skills / "gpmod-method" / "delivery-help.md").unlink()
        (self.skills / "gpmod-method" / "delivery-help.md").mkdir()
        self.assertIn("knowledge names 'delivery-help.md', which is not a regular file", self.problems())

    def test_knowledge_symlink(self):
        target = self.skills / "gpmod-method" / "delivery-help.md"
        target.unlink()
        target.symlink_to(self.skills / "gpmod-method" / "help" / "help.md")
        self.assertIn("knowledge names 'delivery-help.md', which is a symlink", self.problems())

    def test_knowledge_naming_a_skill_outside_the_module(self):
        self.method_record('skills = ["gopro-build"]\n', 'skills = ["gopro-build", "gopro-flow"]\n')
        self.assertIn(
            "knowledge 'delivery-help.md' names 'gopro-flow', which is not a skill of module 'method'",
            self.problems(),
        )

    def test_a_module_without_a_roster_file_is_valid(self):
        (self.skills / "gpmod-method" / "roster.toml").unlink()
        self.assertEqual(self.problems(), "")

    def test_roster_symlink(self):
        target = self.skills / "gpmod-method" / "roster.toml"
        target.unlink()
        target.symlink_to(self.skills / "gpmod-method" / "help" / "help.md")
        self.assertIn("skills/gpmod-method/roster.toml is a symlink", self.problems())

    def test_roster_that_is_not_toml(self):
        write(self.skills / "gpmod-method" / "roster.toml", "[[members\n")
        self.assertIn("skills/gpmod-method/roster.toml: cannot read roster", self.problems())


class RosterContentTests(ValidatorCase):
    def roster(self, old: str, new: str) -> None:
        self.assertIn(old, ROSTER)
        write(self.skills / "gpmod-method" / "roster.toml", ROSTER.replace(old, new))

    def test_member_code_defined_twice(self):
        self.roster('code = "guest"', 'code = "gopro-build"')
        self.assertIn("skills/gpmod-method/roster.toml: member code 'gopro-build' is defined twice", self.problems())

    def test_group_naming_an_undefined_member(self):
        self.roster('members = ["gopro-build", "guest"]', 'members = ["gopro-build", "nobody"]')
        self.assertIn("group 'team' lists 'nobody', which no member defines", self.problems())

    def test_member_skill_the_repo_does_not_ship(self):
        self.roster('skill = "gopro-build"', 'skill = "gopro-typo"')
        self.assertIn(
            "member 'gopro-build' names skill 'gopro-typo', which this repository does not ship", self.problems()
        )

    def test_missing_gpmod_script_is_reported(self):
        self.method_record(
            'required_skills = ["gopro"]\n', 'required_skills = ["gopro"]\nscripts = ["scripts/missing.py"]\n'
        )
        self.assertIn("declares unsafe or missing script 'scripts/missing.py'", self.problems())

    def test_conflicting_gpmod_and_skill_script_is_reported(self):
        self.method_record(
            'required_skills = ["gopro"]\n', 'required_skills = ["gopro"]\nscripts = ["scripts/shared.py"]\n'
        )
        write(self.skills / "gpmod-method" / "scripts" / "shared.py", "print('record')\n")
        write(
            self.skills / "gopro-build" / "gpmod.toml",
            f'[skill]\ngpmod = "gpmod-method"\nsource = "{SOURCE}"\nscripts = ["scripts/shared.py"]\n',
        )
        write(self.skills / "gopro-build" / "scripts" / "shared.py", "print('skill')\n")
        self.assertIn("has two different scripts for 'shared.py'", self.problems())


class RoutingAndTopicContractTests(ValidatorCase):
    def _migrate_to_routing(self) -> None:
        for mod, role in (("gpmod-method", "Method."), ("gpmod-core-tools", "Core tools.")):
            (self.skills / mod / "help" / "help.md").unlink()
            write(
                self.skills / mod / "help" / "routing.toml",
                f'[module]\nrole = "{role}"\n[[routes]]\nkind = "entry"\nwhen = "Now"\nrecommend = "gopro"\nwhy = "Fit."\n',
            )

    def test_valid_routing_and_frontmatter_topics_pass(self):
        self._migrate_to_routing()
        write(
            self.skills / "gpmod-method" / "help" / "altitudes.md",
            '---\ntitle: "Altitudes"\nwhen: "When sizing work"\ntags: [altitudes]\nrelated: [gopro-build/guide]\n---\n# Altitudes\n',
        )
        write(
            self.skills / "gopro-build" / "help" / "guide.md",
            '---\ntitle: "Build Guide"\nwhen: "When building"\ntags: [build]\nrelated: [method/altitudes]\n---\n# Guide\n',
        )
        self.assertEqual(self.problems(), "")

    def test_rejects_shipping_both_routing_toml_and_help_md(self):
        self._migrate_to_routing()
        write(self.skills / "gpmod-method" / "help" / "help.md", "# duplicate\n")
        self.assertIn("cannot ship both help/routing.toml and help/help.md", self.problems())

    def test_rejects_broken_related_topic_and_bad_skill_help(self):
        self._migrate_to_routing()
        write(
            self.skills / "gpmod-method" / "help" / "altitudes.md",
            '---\ntitle: "Altitudes"\nwhen: "When sizing"\ntags: [altitudes]\nrelated: [method/missing]\n---\n# Altitudes\n',
        )
        write(
            self.skills / "gopro-build" / "gpmod.toml",
            SKILL.format(gpmod="gpmod-method") + '\n[skill.help]\nphase = "bogus"\nafter = ["gopro-ghost"]\n',
        )
        problems = self.problems()
        self.assertIn("related topic 'method/missing' (method/missing) does not exist", problems)
        self.assertIn("[skill.help].phase 'bogus'", problems)
        self.assertIn("[skill.help].after names 'gopro-ghost'", problems)

    def test_rejects_malformed_routing_sources(self):
        self._migrate_to_routing()
        write(
            self.skills / "gpmod-method" / "help" / "routing.toml",
            '[module]\nrole = "Method."\n'
            '[[routes]]\nkind = "entry"\nwhen = "Now"\nrecommend = "gopro"\nwhy = "Fit."\n'
            '[[slots]]\nwhen = "No target"\nrecommend = "gopro"\nwhy = "Missing module."\n'
            '[[sources]]\nid = "wiki"\nwhen = "Internal wiki"\nhow = ""\ntags = [1]\n',
        )
        problems = self.problems()
        self.assertIn("slots[0].module must be a non-empty string", problems)
        self.assertIn("sources[0].how must be a non-empty string", problems)
        self.assertIn("sources[0].tags must be a list of non-empty strings", problems)

    def test_single_skill_module_validates_skill_help_and_ignores_real_home(self):
        self._migrate_to_routing()
        solo = self.skills / "solo-helper"
        write(
            solo / "gpmod.toml",
            f'[gpmod]\ncode = "solo"\nversion = "6.11.0-next"\nupdate_source = "{SOURCE}"\n{MESSAGES}\n'
            '[skill]\n[skill.help]\nphase = "bogus"\nafter = ["gopro-ghost"]\n',
        )
        write(solo / "SKILL.md", "# solo\n")
        problems = self.problems()
        self.assertIn("[skill.help].phase 'bogus'", problems)
        self.assertIn("[skill.help].after names 'gopro-ghost'", problems)

        # Clean solo module should pass even if ~/.gopro/knowledge contains broken files.
        write(
            solo / "gpmod.toml",
            f'[gpmod]\ncode = "solo"\nversion = "6.11.0-next"\nupdate_source = "{SOURCE}"\n{MESSAGES}\n[skill]\n',
        )
        fake_home = self.root / "fake-home"
        write(fake_home / ".gopro" / "knowledge" / "broken.md", "---\nnot: [valid\n---\n")
        from unittest import mock

        with mock.patch("pathlib.Path.home", return_value=fake_home):
            self.assertEqual(self.problems(), "")

    def test_module_slot_rows_count_against_digest_budget(self):
        self._migrate_to_routing()
        big_why = "w" * (vm.MULTI_MODULE_DIGEST_LIMIT + 50)
        write(
            self.skills / "gpmod-method" / "help" / "routing.toml",
            '[module]\nrole = "Method."\n'
            '[[routes]]\nkind = "entry"\nwhen = "Now"\nrecommend = "gopro"\nwhy = "Fit."\n'
            f'[[slots]]\nmodule = "core-tools"\nwhen = "Slot"\nrecommend = "gopro"\nwhy = "{big_why}"\n',
        )
        self.assertIn("routing digest is", self.problems())


if __name__ == "__main__":
    unittest.main()
