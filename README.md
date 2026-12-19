# GoPro Framework

GoPro is a CLI for previewing where AI coding assistants would find project skills. Choose a project directory and one or more assistants to see the full destination paths.

**Version 0.1.0 is a preview.** The CLI does not download skills, create directories, or modify project files. Update and uninstall are placeholders.

## Run from source

Use Node.js 22 or later. This preview has no external dependencies. From the repository root, open an interactive terminal and run

```sh
node bin/gopro.js
```

Select **Install** with the arrow keys and press **Enter**. Choose **Current directory** or enter a **Custom directory**. Relative paths resolve from the directory where you started the CLI.

Use **Space** to toggle each assistant, then press **Enter** to confirm at least one selection. For example, selecting Codex and Claude Code for a project at `/work/my-app` prints

```text
Codex -> /work/my-app/.agents/skills
Claude Code -> /work/my-app/.claude/skills
Preview only. No changes made.
```

## Run with npx

Once version 0.1.0 is published to npm, run this command from your project directory to open the menu without a global installation.

```sh
npx gopro-framework@0.1.0
```

## CLI commands

| Command from the repository root | Result |
| --- | --- |
| `node bin/gopro.js` | Open the interactive menu. |
| `node bin/gopro.js install` | Skip the main menu and preview skill paths in an interactive terminal. |
| `node bin/gopro.js update` | Print a demo message. |
| `node bin/gopro.js uninstall` | Print a demo message. |
| `node bin/gopro.js --version` | Print the CLI version. |
| `node bin/gopro.js --help` | List available commands. |

## AI environments

The CLI reads [config/environments.json](config/environments.json) to build the menu. Each path is relative to the selected project directory.

| Assistant | Skill directory |
| --- | --- |
| Codex | `.agents/skills/` |
| Claude Code | `.claude/skills/` |
| Cursor | `.cursor/skills/` |

To add an option in a local checkout, add an entry with a unique `id`, a display `name`, a relative `skillsPath`, and `enabled` set to `true`. Set `enabled` to `false` to hide an option. Restart the CLI to see the change.

## License

[MIT](LICENSE)
