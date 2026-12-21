# Single-skill module

One folder that is both a module record and the module's only skill: setup, help and update checks with no second folder to install.

A later second skill turns this into `shapes/multi-skill-module/shape.md`, whose From a single-skill module section moves the record to a `gpmod-<code>/` folder.

## Files

- `gpmod.toml` from `shapes/single-skill-module/assets/gpmod-template.toml`: `[gpmod]`, an empty `[skill]`, and `[skill.help]` in one file, both install messages empty when unused. A skill with nothing to ask drops the `[[gpmod.config_questions]]` block (and can use optional `[gpmod.config_defaults]` for silent defaults).
- `SKILL.md` and the rest of the skill from the skill shape the execution plan chose.
- `help/routing.toml` from `shapes/single-skill-module/assets/routing-template.toml`: module scope, boundaries, and entry route for the `gopro` help agent (plus optional frontmatter-indexed `help/<topic>.md` guides).
- `roster.toml` from `shapes/multi-skill-module/assets/roster-template.toml`, only when the skill is an agent.
- `doc-templates/`, only when the skill ships document templates for `gopro-facilitate`: one `template-<id>.md` per template, its frontmatter carrying `template: <id>` and, when the skill offers it, `agents:` naming it, with any rubric beside it. `shapes/document-template/shape.md` has the rest.
- `migration-<n>.toml`, only when a new version must change files in users' projects; `gopro migrate` runs them in `<n>` order. Ask the user for its contents.

## Rules

- `code` is the config namespace and what the user types in `gopro setup <code>`: short, lowercase, not a module the user already has.
- The folder name is free, because `gopro` finds a module by the `[gpmod]` table.
- The skill reads every answer with `uv run "{project-root}/_gopro/scripts/resolve_config.py" --project-root "{project-root}" --key modules.<code>.<key>`. Nothing a question could hold is hardcoded.
- A question has only `key`, `prompt`, `default` and optional `scope = "team"|"user"`. Use `[gpmod.config_defaults]` instead for silent team defaults seeded into `_gopro/config.toml` without prompting.
- `key` is not the code and does not start with `<code>.`, since the namespace already says it.
- `scope = "user"` is for a personal preference; a path the team shares stays team.
- Defaults keep `{project-root}` literal.
- `required_skills` lists `{ skill = "gopro", version = "{gopro_version}", source = "github:lllllllNEO/GoPro/framework/skills/core-tools" }`, because the skill runs `_gopro/scripts`, plus any other skill it invokes.
- `{gopro_version}` is `gopro.version` from `uv run "{skill-root}/scripts/registry.py" --project-root "{project-root}"`; ask the user when it is null.
- `update_source` is where `npx skills add` fetches the skill from, `github:<owner>/<repo>` or `github:<owner>/<repo>/<path>`; ask when it is not in the conversation.

Fill a template with `uv run "{skill-root}/scripts/process_template.py" <template> -o <dest> --var key=value ... --true <condition> ...`; a `{if-X}...{/if-X}` block survives only when `--true X` is given, and `{project-root}` passes through untouched.
