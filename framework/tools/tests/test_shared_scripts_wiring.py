"""Every runtime `_gopro/scripts/<name>.py` and `_gopro/<code>/scripts/<name>.py` referenced by a skill is installed.

Skills invoke shared core scripts from `{project-root}/_gopro/scripts/<name>.py` and module runtime scripts from
`{project-root}/_gopro/<code>/scripts/<name>.py`. Because those paths are materialized at setup time rather than
living at those paths in the repository, cross-check every mention against `setup.py:SHARED_SCRIPTS`, each
module's `gpmod.toml` `[gpmod].scripts`, and the actual scripts on disk.
"""

import ast
import re
import tomllib
import unittest
from pathlib import Path, PurePosixPath

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILLS_DIR = REPO_ROOT / "skills"
GOPRO_SCRIPTS_DIR = SKILLS_DIR / "core-tools" / "gopro" / "scripts"
SETUP_PY = GOPRO_SCRIPTS_DIR / "setup.py"
SHARED_SCRIPT_REF_RE = re.compile(r"_gopro/scripts/([A-Za-z0-9_.-]+\.py)\b")
MODULE_SCRIPT_REF_RE = re.compile(r"_gopro/([a-z0-9-]+)/scripts/([A-Za-z0-9_./-]+\.py)\b")


def load_shared_scripts() -> set[str]:
    tree = ast.parse(SETUP_PY.read_text(encoding="utf-8-sig"), filename=str(SETUP_PY))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "SHARED_SCRIPTS":
                    val = node.value.args[0] if isinstance(node.value, ast.Call) and node.value.args else node.value
                    return set(ast.literal_eval(val))
    raise AssertionError("SHARED_SCRIPTS not found in setup.py")


def _record_declared_scripts(dest_map: dict[str, Path], source_root: Path, entries: list[str] | None) -> None:
    for entry in entries or []:
        rel = PurePosixPath(entry)
        if len(rel.parts) < 2 or rel.parts[0] != "scripts":
            continue
        dest = PurePosixPath(*rel.parts[1:]).as_posix()
        dest_map[dest] = source_root / Path(*rel.parts)


def load_module_scripts() -> dict[str, dict[str, Path]]:
    """Map module code -> {installed relative path under _gopro/<code>/scripts/: source path on disk}.

    Matches `setup.py:read_module_scripts()` by including both `[gpmod].scripts` and member `[skill].scripts`
    declarations, preserving full destination-relative paths rather than collapsing to basenames.
    """
    parsed = [
        (gpmod_path, tomllib.loads(gpmod_path.read_text(encoding="utf-8-sig")))
        for gpmod_path in sorted(SKILLS_DIR.rglob("gpmod.toml"))
    ]
    modules: dict[str, dict[str, Path]] = {}
    record_name_to_code: dict[str, str] = {}

    for gpmod_path, data in parsed:
        gpmod = data.get("gpmod")
        if not isinstance(gpmod, dict) or not gpmod.get("code"):
            continue
        code = str(gpmod["code"])
        dest_map = modules.setdefault(code, {})
        record_name_to_code[gpmod_path.parent.name] = code
        _record_declared_scripts(dest_map, gpmod_path.parent, gpmod.get("scripts"))
        skill = data.get("skill")
        if isinstance(skill, dict):
            _record_declared_scripts(dest_map, gpmod_path.parent, skill.get("scripts"))

    for gpmod_path, data in parsed:
        skill = data.get("skill")
        if not isinstance(skill, dict) or not skill.get("scripts"):
            continue
        parent_record = skill.get("gpmod")
        code = record_name_to_code.get(str(parent_record)) if parent_record else None
        if code is not None:
            _record_declared_scripts(modules[code], gpmod_path.parent, skill.get("scripts"))

    return modules


class SharedScriptsWiringTest(unittest.TestCase):
    def test_every_referenced_gopro_script_is_installed_by_setup(self):
        shared = load_shared_scripts()
        self.assertGreater(len(shared), 0)
        missing_on_disk = sorted(name for name in shared if not (GOPRO_SCRIPTS_DIR / name).is_file())
        self.assertEqual(
            missing_on_disk, [], f"SHARED_SCRIPTS entries missing from {GOPRO_SCRIPTS_DIR}: {missing_on_disk}"
        )

        missing_from_allowlist: list[str] = []
        for pattern in ("*.md", "*.toml"):
            for path in sorted(SKILLS_DIR.rglob(pattern)):
                rel = path.relative_to(REPO_ROOT).as_posix()
                text = path.read_text(encoding="utf-8-sig")
                for match in SHARED_SCRIPT_REF_RE.finditer(text):
                    name = match.group(1)
                    if name not in shared:
                        missing_from_allowlist.append(f"{rel}: references _gopro/scripts/{name} (not in SHARED_SCRIPTS)")
        self.assertEqual(missing_from_allowlist, [], "\n".join(missing_from_allowlist))

    def test_every_referenced_module_script_is_declared_in_gpmod_toml(self):
        modules = load_module_scripts()
        self.assertGreater(len(modules), 0)
        missing: list[str] = []
        for pattern in ("*.md", "*.toml"):
            for path in sorted(SKILLS_DIR.rglob(pattern)):
                rel = path.relative_to(REPO_ROOT).as_posix()
                text = path.read_text(encoding="utf-8-sig")
                for match in MODULE_SCRIPT_REF_RE.finditer(text):
                    code, name = match.group(1), match.group(2)
                    declared = modules.get(code)
                    if declared is None:
                        missing.append(f"{rel}: references _gopro/{code}/scripts/{name} (unknown module {code!r})")
                        continue
                    source_path = declared.get(name)
                    if source_path is None:
                        missing.append(
                            f"{rel}: references _gopro/{code}/scripts/{name} (missing from gpmod.toml scripts)"
                        )
                    elif not source_path.is_file():
                        missing.append(
                            f"{rel}: references _gopro/{code}/scripts/{name} (missing on disk at {source_path})"
                        )
        self.assertEqual(missing, [], "\n".join(missing))


if __name__ == "__main__":
    unittest.main()
