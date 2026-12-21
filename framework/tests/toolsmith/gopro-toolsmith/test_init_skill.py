"""Tests for init_skill.py: scaffolding each shape and checking skills for the frontmatter and gpmod rules."""

import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "skills/toolsmith/gopro-toolsmith/scripts/init_skill.py"
FRONTMATTER = SCRIPT.parents[3] / "core-tools" / "gopro" / "scripts" / "frontmatter.py"
sys.path.insert(0, str(FRONTMATTER.parent))
import frontmatter  # noqa: E402

GOOD_DESCRIPTION = "Counts things in a folder. Use when the user asks how big a skill is."


def run(*args, script=SCRIPT):
    res = subprocess.run([sys.executable, str(script), *[str(a) for a in args]], capture_output=True, text=True)
    data = json.loads(res.stdout) if res.stdout.strip().startswith("{") else None
    return res.returncode, data, res.stderr


def rules(data):
    return sorted(f["rule"] for f in data["findings"])


class CreateTest(unittest.TestCase):
    def test_plain_skill_with_dirs_and_skill_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, data, err = run(
                "--name",
                "gopro-demo",
                "--dest",
                tmp,
                "--shape",
                "plain-skill",
                "--dirs",
                "references,scripts",
                "--gpmod",
                "gpmod-example",
                "--source",
                "github:acme/example/skills",
                "--description",
                GOOD_DESCRIPTION,
            )
            self.assertEqual(code, 0, err)
            skill = Path(tmp) / "gopro-demo"
            self.assertEqual(data["created"], ["SKILL.md", "gpmod.toml", "references/", "scripts/"])
            self.assertEqual(data["shape"], "plain-skill")
            text = (skill / "SKILL.md").read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\nname: gopro-demo\ndescription: "))
            self.assertIn("# gopro-demo", text)
            gpmod = tomllib.loads((skill / "gpmod.toml").read_text(encoding="utf-8"))
            self.assertEqual(gpmod, {"skill": {"gpmod": "gpmod-example", "source": "github:acme/example/skills"}})
            self.assertTrue((skill / "references").is_dir())
            # The new skill passes its own check.
            code, data, _ = run("--check", skill)
            self.assertEqual(code, 0, data)
            self.assertEqual(data["gpmod"], "ok")

    def test_a_multiline_description_is_written_and_read_back_whole(self):
        description = "Counts things --- carefully.\nUse when the user asks: how big is it?"
        with tempfile.TemporaryDirectory() as tmp:
            code, _, err = run(
                "--name", "gopro-demo", "--dest", tmp, "--shape", "plain-skill", "--description", description
            )
            self.assertEqual(code, 0, err)
            fields, body = frontmatter.split((Path(tmp) / "gopro-demo" / "SKILL.md").read_text(encoding="utf-8"))
            self.assertEqual(frontmatter.load(fields), {"name": "gopro-demo", "description": description})
            self.assertEqual(body, "\n# gopro-demo\n")
            code, data, _ = run("--check", Path(tmp) / "gopro-demo")
            self.assertEqual(code, 0, data)

    def test_uses_vendored_frontmatter_without_gopro_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            skills = Path(tmp) / "skills"
            shutil.copytree(SCRIPT.parents[1], skills / "gopro-toolsmith")
            script = skills / "gopro-toolsmith" / "scripts" / "init_skill.py"
            code, data, err = run("--name", "gopro-demo", "--dest", tmp, "--shape", "plain-skill", script=script)
            self.assertEqual(code, 0, err)
            self.assertTrue(data["ok"])
            self.assertTrue((Path(tmp) / "gopro-demo" / "SKILL.md").is_file())

    def test_doc_templates_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, data, err = run(
                "--name",
                "acme-agent-vic",
                "--dest",
                tmp,
                "--shape",
                "agent",
                "--dirs",
                "doc-templates",
                "--description",
                GOOD_DESCRIPTION,
            )
            self.assertEqual(code, 0, err)
            self.assertIn("doc-templates/", data["created"])
            self.assertTrue((Path(tmp) / "acme-agent-vic" / "doc-templates").is_dir())

    def test_no_gpmod_without_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "gopro-demo"
            code, data, err = run(
                "--name", "gopro-demo", "--dest", tmp, "--shape", "plain-skill", "--description", GOOD_DESCRIPTION
            )
            self.assertEqual(code, 0, err)
            self.assertEqual(data["created"], ["SKILL.md"])
            self.assertFalse((target / "gpmod.toml").exists())
            code, data, _ = run("--check", target)
            self.assertEqual(code, 0, data)
            self.assertEqual(data["gpmod"], "absent")

    def test_placeholder_description_fails_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, _ = run("--name", "gopro-demo", "--dest", tmp, "--shape", "script-utility")
            self.assertEqual(code, 0)
            code, data, _ = run("--check", Path(tmp) / "gopro-demo")
            self.assertEqual(code, 1)
            # The placeholder carries "Use when", so only the TODO marker fails the check.
            self.assertEqual(rules(data), ["todo-left"])

    def test_single_skill_module(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, _ = run(
                "--name",
                "gopro-changelog",
                "--dest",
                tmp,
                "--shape",
                "single-skill-module",
                "--source",
                "github:acme/changelog",
                "--description",
                GOOD_DESCRIPTION,
            )
            self.assertEqual(code, 0)
            gpmod = tomllib.loads((Path(tmp) / "gopro-changelog" / "gpmod.toml").read_text(encoding="utf-8"))
            self.assertEqual(
                gpmod["gpmod"], {"code": "changelog", "version": "0.1.0", "update_source": "github:acme/changelog"}
            )
            self.assertEqual(gpmod["skill"], {})
            code, data, _ = run("--check", Path(tmp) / "gopro-changelog")
            self.assertEqual(code, 0, data)

    def test_multi_skill_module_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, _ = run(
                "--name",
                "gpmod-acme",
                "--dest",
                tmp,
                "--shape",
                "multi-skill-module",
                "--source",
                "github:acme/x/skills",
            )
            self.assertEqual(code, 0)
            skill = Path(tmp) / "gpmod-acme"
            gpmod = tomllib.loads((skill / "gpmod.toml").read_text(encoding="utf-8"))
            self.assertEqual(
                gpmod,
                {"gpmod": {"code": "acme", "version": "0.1.0", "update_source": "github:acme/x/skills", "skills": []}},
            )
            self.assertIn(
                "Required gpmod metadata. Never invoke this skill.", (skill / "SKILL.md").read_text(encoding="utf-8")
            )
            code, data, _ = run("--check", skill)
            self.assertEqual(code, 0, data)
            code, _, _ = run("--name", "gopro-acme", "--dest", tmp, "--shape", "multi-skill-module")
            self.assertEqual(code, 1)

    def test_refuses_bad_name_existing_folder_and_unknown_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, data, _ = run("--name", "Bad_Name", "--dest", tmp, "--shape", "plain-skill")
            self.assertEqual(code, 1)
            self.assertFalse(data["ok"])
            (Path(tmp) / "gopro-taken").mkdir()
            code, _, _ = run("--name", "gopro-taken", "--dest", tmp, "--shape", "plain-skill")
            self.assertEqual(code, 1)
            code, _, _ = run("--name", "gopro-new", "--dest", tmp, "--shape", "plain-skill", "--dirs", "steps")
            self.assertEqual(code, 1)
            code, _, _ = run("--name", "gopro-new", "--dest", tmp)
            self.assertEqual(code, 2)


class CheckTest(unittest.TestCase):
    def write_skill(self, tmp, name, skill_md, gpmod="[skill]\n", extra=None):
        skill = Path(tmp) / name
        skill.mkdir()
        (skill / "SKILL.md").write_text(skill_md, encoding="utf-8")
        if gpmod is not None:
            (skill / "gpmod.toml").write_text(gpmod, encoding="utf-8")
        for rel, text in (extra or {}).items():
            path = skill / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return skill

    def test_good_skill_with_multiline_description(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "gopro-good",
                "---\nname: gopro-good\ndescription: >-\n  Does a thing.\n  Use when asked.\n---\n\nBody.\n",
                extra={".scratch.md": "- (note) [TODO: hidden files are not scanned]\n"},
            )
            code, data, _ = run("--check", skill)
            self.assertEqual(code, 0, data)
            self.assertEqual(data, {"ok": True, "skill": "gopro-good", "gpmod": "ok", "findings": []})

    def test_a_block_description_is_measured_without_its_final_newline(self):
        with tempfile.TemporaryDirectory() as tmp:
            description = "Use when asked. " + "x" * 1008
            skill = self.write_skill(
                tmp, "gopro-block", f"---\nname: gopro-block\ndescription: |\n  {description}\n---\n\nBody.\n"
            )
            code, data, _ = run("--check", skill)
            self.assertEqual((len(description), code), (1024, 0), data)

    def test_every_rule(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "my-skill",
                "---\nname: other-name\ndescription: '" + "x" * 1025 + "'\nversion: 1\n---\n\n   \n",
                gpmod="[skill\nbroken",
                extra={"references/a.md": "[TODO: write]\n"},
            )
            code, data, _ = run("--check", skill)
            self.assertEqual(code, 1)
            self.assertEqual(
                rules(data),
                [
                    "body-empty",
                    "description-length",
                    "description-trigger",
                    "frontmatter-keys",
                    "gpmod-invalid",
                    "name-folder-mismatch",
                    "name-format",
                    "todo-left",
                ],
            )
            todo = next(f for f in data["findings"] if f["rule"] == "todo-left")
            self.assertEqual((todo["path"], todo["line"]), ("references/a.md", 1))

    def test_any_name_and_missing_pieces(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "acme-notes",
                "---\nname: acme-notes\ndescription: 'Notes. Use when writing.'\n---\n\nBody.\n",
                gpmod=None,
            )
            code, data, _ = run("--check", skill)
            self.assertEqual(rules(data), ["name-format"])
            self.assertEqual(data["gpmod"], "absent")
            code, data, _ = run("--check", skill, "--any-name")
            self.assertEqual(code, 0, data)
            empty = Path(tmp) / "gopro-empty"
            empty.mkdir()
            code, data, _ = run("--check", empty)
            self.assertEqual(rules(data), ["skill-md-missing"])
            no_fm = self.write_skill(tmp, "gopro-nofm", "# Just a heading\n", gpmod="[other]\n")
            code, data, _ = run("--check", no_fm)
            self.assertEqual(rules(data), ["frontmatter-missing", "gpmod-tables"])
            self.assertEqual(data["gpmod"], "invalid")
            listed = self.write_skill(
                tmp, "gopro-listed", "---\nname: gopro-listed\ndescription: [Use when asked]\n---\n\nBody.\n"
            )
            code, data, _ = run("--check", listed)
            self.assertEqual(rules(data), ["frontmatter-missing"])
            numeric = "---\nname: 123\ndescription: 'A number. Use when asked.'\n---\n\nBody.\n"
            (Path(tmp) / "gopro-num").mkdir()
            (Path(tmp) / "gopro-num" / "SKILL.md").write_text(numeric, encoding="utf-8")
            code, data, _ = run("--check", Path(tmp) / "gopro-num", "--any-name")
            self.assertEqual(rules(data), ["frontmatter-missing"])

    def test_todo_markers_about_the_marker_do_not_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "gopro-good",
                "---\nname: gopro-good\ndescription: 'Does a thing. Use when asked.'\n---\n\n"
                "The scaffold leaves a `[TODO:` marker; `--check` fails on any `[TODO:` left.\n"
                "```\n[TODO: shown in a fence]\n```\n"
                "Still to do: [TODO: real marker]\n",
                extra={
                    "scripts/gen.py": 'PLACEHOLDER = "[TODO: written by code]"\n# [TODO: a real note]\n',
                    "customize.toml": 'path = "[TODO: fill]"\n',
                },
            )
            code, data, _ = run("--check", skill)
            self.assertEqual(code, 1)
            self.assertEqual(
                sorted((f["path"], f["line"]) for f in data["findings"] if f["rule"] == "todo-left"),
                [("SKILL.md", 10), ("customize.toml", 1), ("scripts/gen.py", 2)],
            )

    def test_customize_that_does_not_parse(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "gopro-good",
                "---\nname: gopro-good\ndescription: 'Does a thing. Use when asked.'\n---\n\nBody.\n",
                extra={"customize.toml": '[workflow]\nok = "x"\nbroken = \n'},
            )
            code, data, _ = run("--check", skill)
            self.assertEqual(code, 1)
            self.assertEqual(rules(data), ["customize-invalid"])
            self.assertEqual(data["findings"][0]["line"], 3)

    def test_memory_script_that_differs_from_the_shape_template(self):
        assets = SCRIPT.parents[1] / "shapes" / "memory-agent" / "assets"
        wake = (assets / "wake-template.py").read_text(encoding="utf-8")
        sanctum = (assets / "init-sanctum-template.py").read_text(encoding="utf-8")
        fm = (assets / "frontmatter-template.py").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "gopro-agent-mem",
                "---\nname: gopro-agent-mem\ndescription: 'Remembers. Use when asked.'\n---\n\nWake from `{project-root}/_gopro/memory/gopro-agent-mem/`.\n",
                extra={
                    "scripts/wake.py": wake,
                    "scripts/init-sanctum.py": sanctum + "\n# local edit\n",
                    "scripts/frontmatter.py": fm,
                },
            )
            code, data, _ = run("--check", skill)
            self.assertEqual(code, 1)
            self.assertEqual(
                [(f["path"], f["rule"]) for f in data["findings"]], [("scripts/init-sanctum.py", "memory-script-stale")]
            )

    def test_missing_memory_script_is_reported(self):
        assets = SCRIPT.parents[1] / "shapes" / "memory-agent" / "assets"
        wake = (assets / "wake-template.py").read_text(encoding="utf-8")
        sanctum = (assets / "init-sanctum-template.py").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "gopro-agent-mem",
                "---\nname: gopro-agent-mem\ndescription: 'Remembers. Use when asked.'\n---\n\nWake from `{project-root}/_gopro/memory/gopro-agent-mem/`.\n",
                extra={"scripts/wake.py": wake, "scripts/init-sanctum.py": sanctum},
            )
            code, data, _ = run("--check", skill)
            self.assertEqual(code, 1)
            self.assertEqual(
                [(f["path"], f["rule"]) for f in data["findings"]],
                [("scripts/frontmatter.py", "memory-script-missing")],
            )

    def test_memory_script_with_crlf_line_endings_is_not_stale(self):
        assets = SCRIPT.parents[1] / "shapes" / "memory-agent" / "assets"
        wake = (assets / "wake-template.py").read_bytes()
        sanctum = (assets / "init-sanctum-template.py").read_bytes()
        fm = (assets / "frontmatter-template.py").read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "gopro-agent-mem",
                "---\nname: gopro-agent-mem\ndescription: 'Remembers. Use when asked.'\n---\n\nWake from `{project-root}/_gopro/memory/gopro-agent-mem/`.\n",
                extra={"scripts/wake.py": "", "scripts/init-sanctum.py": "", "scripts/frontmatter.py": ""},
            )
            for name, raw in (("wake.py", wake), ("init-sanctum.py", sanctum), ("frontmatter.py", fm)):
                (skill / "scripts" / name).write_bytes(raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
            code, data, _ = run("--check", skill)
            self.assertEqual(code, 0)
            self.assertEqual(rules(data), [])

    def test_wake_script_in_a_skill_that_is_not_a_memory_agent_is_left_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = self.write_skill(
                tmp,
                "gopro-alarm",
                "---\nname: gopro-alarm\ndescription: 'Sets alarms. Use when asked.'\n---\n\nBody.\n",
                extra={"scripts/wake.py": "print('wake up')\n"},
            )
            code, data, _ = run("--check", skill)
            self.assertEqual(code, 0)
            self.assertEqual(rules(data), [])

    def test_record_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            record = self.write_skill(
                tmp,
                "gpmod-acme",
                "---\nname: gpmod-acme\ndescription: 'Acme tools. Use when needed.'\n---\n\nBody.\n",
                gpmod='[gpmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "github:acme/x"\n',
            )
            code, data, _ = run("--check", record)
            self.assertEqual(rules(data), ["description-trigger"])

    def test_disable_model_invocation_true_needs_no_trigger_and_invalid_values_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            manual = self.write_skill(
                tmp,
                "gopro-manual",
                "---\nname: gopro-manual\ndescription: 'Manual skill.'\ndisable-model-invocation: true\n---\n\nBody.\n",
            )
            code, data, _ = run("--check", manual)
            self.assertEqual(code, 0, data)
            self.assertEqual(data["findings"], [])

            quoted = self.write_skill(
                tmp,
                "gopro-manual-quoted",
                "---\nname: gopro-manual-quoted\ndescription: 'Manual skill.'\ndisable-model-invocation: 'true'\n---\n\nBody.\n",
            )
            code, data, _ = run("--check", quoted)
            self.assertEqual(code, 0, data)
            self.assertEqual(data["findings"], [])

            bad_bool = self.write_skill(
                tmp,
                "gopro-manual-false",
                "---\nname: gopro-manual-false\ndescription: 'Manual skill.'\ndisable-model-invocation: false\n---\n\nBody.\n",
            )
            code, data, _ = run("--check", bad_bool)
            self.assertEqual(code, 1)
            self.assertEqual(rules(data), ["description-trigger", "frontmatter-keys"])

            bad_int = self.write_skill(
                tmp,
                "gopro-manual-one",
                "---\nname: gopro-manual-one\ndescription: 'Manual skill. Use when asked.'\ndisable-model-invocation: 1\n---\n\nBody.\n",
            )
            code, data, _ = run("--check", bad_int)
            self.assertEqual(code, 1)
            self.assertEqual(rules(data), ["frontmatter-keys"])


if __name__ == "__main__":
    unittest.main()
