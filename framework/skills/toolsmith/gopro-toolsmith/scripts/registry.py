#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""registry: what GoPro knows about in a project, so a new skill's registration can be guessed.

Scans the skills roots for gpmod.toml files and reports the installed module records, their
members, the skills that are wired to GoPro (a customize.toml or an _gopro/scripts call) but
registered with no module, and the manifests it could not use. Also says whether _gopro/ is set
up, which GoPro version is installed, and whether the project is a skills repository.

Usage:
  registry.py --project-root <folder> [--root <skills folder> ...]

Without --root the roots are <project>/.agents/skills, <project>/.claude/skills, <project>/skills,
~/.agents/skills and ~/.claude/skills. A skill is a folder holding SKILL.md directly in a root, or
one folder down when the root groups skills by module (skills/<module>/<skill>/). Folders reached
twice through symlinks are read once.

Output, one JSON object on stdout:
  {"project_root": str,
   "roots": [{"path", "exists", "real_path"}, ...],
   "gopro": {"present": bool, "version": str|null},
   "skills_repo": bool,
   "records": [{"code", "folder", "path", "scope", "version", "update_source", "prefix",
                "skills": [...], "has_help", "has_roster", "single_skill"}, ...],
   "unregistered": [{"skill", "path"}, ...],
   "invalid": [{"skill", "path", "error"}, ...]}

roots lists every root scanned; real_path is the folder a symlinked root points to, or path itself.
gopro.present is whether <project>/_gopro/ exists; gopro.version is the version of the core-tools
record found in the roots. skills_repo is true when <project>/skills/ holds a skill, directly or
one folder down: the project is a skills repository, whose source is what to edit. invalid lists
each gpmod.toml that does not parse or holds neither a [gpmod] table with a code nor a [skill] table.
Exit 0; 2 on a usage error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path

RUNTIME_RE = re.compile(r"_gopro/scripts/")


def default_roots(project_root: Path) -> list[Path]:
    home = Path.home()
    return [
        project_root / ".agents" / "skills",
        project_root / ".claude" / "skills",
        project_root / "skills",
        home / ".agents" / "skills",
        home / ".claude" / "skills",
    ]


def load_toml(path: Path) -> tuple[dict | None, str | None]:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8-sig")), None
    except OSError as error:
        return None, f"unreadable: {error.strerror or error}"
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        return None, str(error)


def skill_folders(root: Path) -> list[Path]:
    """Folders holding SKILL.md in root, or one level down under a folder that holds none."""
    found = []
    for folder in sorted(root.iterdir(), key=lambda p: p.as_posix()):
        if not folder.is_dir():
            continue
        if (folder / "SKILL.md").is_file():
            found.append(folder)
        else:
            try:
                children = sorted(folder.iterdir(), key=lambda p: p.as_posix())
            except OSError:
                continue
            found.extend(p for p in children if p.is_dir() and (p / "SKILL.md").is_file())
    return found


def common_prefix(names: list[str]) -> str:
    """The shared leading `word-` run of the member names, or an empty string."""
    if not names:
        return ""
    parts = [n.split("-") for n in names]
    shared = []
    for group in zip(*parts, strict=False):
        if len(set(group)) != 1:
            break
        shared.append(group[0])
    if len(parts) == 1:
        # One member: its name minus the last word, or the whole name when it is one word (`gopro-`).
        shared = parts[0][:-1] or parts[0]
    return "-".join(shared) + "-" if shared else ""


def scan(project_root: Path, roots: list[Path]) -> dict:
    seen: set[Path] = set()
    records: dict[str, dict] = {}
    members: dict[str, list[str]] = {}
    unregistered: list[dict] = []
    invalid: list[dict] = []
    home = Path.home().resolve()

    for root in roots:
        if not root.is_dir():
            continue
        for folder in skill_folders(root):
            real = folder.resolve()
            if real in seen:
                continue
            seen.add(real)
            scope = (
                "user" if real.is_relative_to(home) and not real.is_relative_to(project_root.resolve()) else "project"
            )
            manifest = folder / "gpmod.toml"
            if not manifest.is_file():
                skill_text = (folder / "SKILL.md").read_text(encoding="utf-8", errors="replace")
                if (folder / "customize.toml").is_file() or RUNTIME_RE.search(skill_text):
                    unregistered.append({"skill": folder.name, "path": str(folder)})
                continue
            data, error = load_toml(manifest)
            if data is None:
                invalid.append({"skill": folder.name, "path": str(manifest), "error": error})
                continue
            gpmod = data.get("gpmod")
            skill = data.get("skill")
            if not (isinstance(gpmod, dict) and gpmod.get("code")) and not isinstance(skill, dict):
                invalid.append(
                    {"skill": folder.name, "path": str(manifest), "error": "neither [gpmod] with a code nor [skill]"}
                )
                continue
            if isinstance(gpmod, dict) and gpmod.get("code"):
                skills = gpmod.get("skills") if isinstance(gpmod.get("skills"), list) else []
                records[folder.name] = {
                    "code": str(gpmod["code"]),
                    "folder": folder.name,
                    "path": str(folder),
                    "scope": scope,
                    "version": gpmod.get("version"),
                    "update_source": gpmod.get("update_source"),
                    "skills": [str(s) for s in skills],
                    "has_help": (folder / "help" / "routing.toml").is_file() or (folder / "help" / "help.md").is_file(),
                    "has_roster": (folder / "roster.toml").is_file(),
                    "single_skill": "skill" in data,
                }
            if isinstance(skill, dict) and skill.get("gpmod"):
                members.setdefault(str(skill["gpmod"]), []).append(folder.name)

    out = []
    for folder, rec in sorted(records.items()):
        names = sorted(set(rec["skills"]) | set(members.get(folder, [])))
        rec["skills"] = names
        rec["prefix"] = common_prefix(names) if names else f"{rec['code']}-"
        out.append(rec)

    gopro_dir = project_root / "_gopro"
    core = next((r for r in out if r["code"] == "core-tools"), None)
    skills_dir = project_root / "skills"
    skills_repo = skills_dir.is_dir() and bool(skill_folders(skills_dir))
    return {
        "project_root": str(project_root),
        "roots": [{"path": str(r), "exists": r.is_dir(), "real_path": str(r.resolve())} for r in roots],
        "gopro": {"present": gopro_dir.is_dir(), "version": core["version"] if core else None},
        "skills_repo": skills_repo,
        "records": out,
        "unregistered": unregistered,
        "invalid": invalid,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--project-root", type=Path, required=True, help="the folder holding _gopro/ (or that would)")
    p.add_argument("--root", type=Path, action="append", help="a skills folder to scan; repeatable")
    args = p.parse_args(argv)
    project_root = args.project_root.resolve()
    if not project_root.is_dir():
        p.error(f"not a directory: {project_root}")
    roots = args.root or default_roots(project_root)
    print(json.dumps(scan(project_root, roots), indent=2))
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
