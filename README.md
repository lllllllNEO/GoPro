# GoPro Framework

[![npm version](https://img.shields.io/npm/v/gopro-framework)](https://www.npmjs.com/package/gopro-framework)
[![Monthly downloads](https://img.shields.io/npm/dm/gopro-framework)](https://www.npmjs.com/package/gopro-framework)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

GoPro Framework installs **GoPro Test**, a project skill for checking that your AI assistant can discover and run a skill. Version 0.2.0 bundles the skill with the CLI. Once the package is available locally, normal installation works offline.

## Quick start

Open an interactive terminal in your project directory with Node.js 22 or later and npm installed.

```sh
npx gopro-framework@0.2.0
```

1. Leave **Action** on **Install**. The default destination is the current directory. To change it, highlight **Directory**, press **Enter**, type a path and press **Enter** again. Relative paths start from the directory where you launched the CLI.
2. Use **Up/Down** to navigate and **Space** to toggle assistants. Codex is selected by default.
3. Highlight **Start Installation** and press **Enter**. The CLI creates the required directories, copies the skill and verifies its contents. It prints each installed path.

## Verify the installation

Open a new Codex chat in the destination project and invoke `$gopro-test`. The expected response is `Hello World`.

| Assistant | File created relative to the project root |
| --- | --- |
| Codex | `.agents/skills/gopro-test/SKILL.md` |
| Claude Code | `.claude/skills/gopro-test/SKILL.md` |
| Cursor | `.cursor/skills/gopro-test/SKILL.md` |

If any selected destination file already exists, installation stops before copying. Review the existing file before retrying. To remove an unchanged installation manually, delete only the GoPro Test file listed above for each selected assistant.

## CLI behavior

- `install` opens the interactive installer. Installing requires an interactive terminal.
- **Update** and **Uninstall** are previews and leave project files unchanged.
- `--version` prints the CLI version. `--help` lists the commands.
- The menu checks Node.js and npm. On Windows, it can offer to install Node.js LTS with npm using WinGet after confirmation. This requires network access. The bundled skill needs neither Git nor Python.

## Local development

Run `node bin/gopro.js` from the repository root to test local changes. The menu reads `config/environments.json`. Each enabled entry defines an assistant and its project-relative skill directory.

Developer mode can download and execute a branch installer from GitHub after confirmation. It requires network access and `tar`. Only confirm if you trust the selected branch. The branch installer opens its own menu.

## License

[MIT](LICENSE)
