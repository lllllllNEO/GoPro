# GoPro Framework

[![npm version](https://img.shields.io/npm/v/gopro-framework)](https://www.npmjs.com/package/gopro-framework)
[![Monthly downloads](https://img.shields.io/npm/dm/gopro-framework)](https://www.npmjs.com/package/gopro-framework)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

GoPro lets you preview where project skills would go for Codex, Claude Code, and Cursor. Choose one or more assistants to see their destination paths side by side.

## Quick start

With Node.js 22 or later and npm installed, open a terminal in your project directory and run the [published CLI](https://www.npmjs.com/package/gopro-framework).

```sh
npx gopro-framework
```

**Version 0.1.0 is a preview.** You can explore the menu without changing any project files.

```text
Welcome to GoPro Framework

? What would you like to do?

❯ Install
  Update
  Uninstall
  Exit
```

Choose **Install** with the arrow keys and press **Enter**. Select **Current directory** or enter a **Custom directory**. Relative paths start from the directory where you ran the command.

Use **Space** to toggle assistants and **Enter** to confirm at least one selection.

```text
? Which AI environments do you use?
Space to select, Enter to confirm at least one.

❯ [x] Codex
  [x] Claude Code
  [ ] Cursor
```

For example, selecting Codex and Claude Code for a project at `/work/my-app` prints

```text
Codex -> /work/my-app/.agents/skills
Claude Code -> /work/my-app/.claude/skills
Preview only. No changes made.
```

## Available in 0.1.0

| Command | Result |
| --- | --- |
| `npx gopro-framework` | Open the interactive menu. |
| `npx gopro-framework install` | Skip the main menu and preview skill paths. |
| `npx gopro-framework --version` | Print the CLI version. |
| `npx gopro-framework --help` | List commands. |

### Planned functionality

Skill downloads, directory creation, and installation are planned for a future release. The `update` and `uninstall` commands currently print demo messages.

## AI environments

Each skill directory is relative to the project directory you select.

| Assistant | Skill directory |
| --- | --- |
| Codex | `.agents/skills/` |
| Claude Code | `.claude/skills/` |
| Cursor | `.cursor/skills/` |

## Local development

Run the CLI from the repository root to test local changes. Version 0.1.0 has no external dependencies.

```sh
node bin/gopro.js
```

The menu reads [config/environments.json](config/environments.json). To add an option, create an entry with a unique `id`, a display `name`, a relative `skillsPath`, and `enabled` set to `true`. Set `enabled` to `false` to hide an option. Restart the local CLI to see the change.

## License

[MIT](LICENSE)
