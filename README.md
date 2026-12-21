# GoPro Framework

GoPro installs project-local AI skills for **Codex**, **Claude Code** and **Cursor**. Start with a product idea or an existing codebase, then use the same project files to plan work, implement changes and review the result.

## Windows setup without Node.js or Git

### 1. PowerShell says "The term 'npx' is not recognized"

PowerShell cannot find `npx`. This can happen when Node.js and npm are missing or unavailable in the current terminal. Open Windows PowerShell in your target project folder. Review the [GoPro installer](https://github.com/lllllllNEO/GoPro/blob/master/install.ps1) before running it. This command downloads it directly from this repository and starts setup without `npx` or Git.

```powershell
& {
    Invoke-WebRequest -UseBasicParsing -Uri "https://raw.githubusercontent.com/lllllllNEO/GoPro/master/install.ps1" -OutFile "$env:TEMP\gopro-install.ps1" -ErrorAction Stop
    powershell.exe -NoProfile -File "$env:TEMP\gopro-install.ps1" -Download
}
```

`$env:TEMP` points to your Windows temporary folder. `gopro-install.ps1` is the local name for the repository's `install.ps1`. No username or path edits are needed.

The installer checks prerequisites and asks before installing missing tools via WinGet and uv. If WinGet is unavailable, install or update App Installer from Microsoft Store. The installer downloads the master ZIP into a temporary folder, starts the menu in your project and removes the extracted files on exit. Use `-CheckOnly` instead of `-Download` to check prerequisites without installing anything.

### 2. PowerShell says "running scripts is disabled on this system"

If the download above succeeded but PowerShell blocked the script, run the following command from the same project folder **only if you trust the downloaded script**. If the download failed or the file is missing, repeat step 1 first. Skip this command if the installer already opened.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$env:TEMP\gopro-install.ps1" -Download
```

This disables execution policy checks for the new PowerShell process only. It does not permanently change Windows settings. On managed computers, [Group Policy can take precedence](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies?view=powershell-5.1). If the script is still blocked, contact your administrator.

### Limited network access

If GitHub is inaccessible, run the script from a trusted extracted GoPro ZIP without `-Download`. Missing prerequisites and Python packages still need a working download source.

## Install with npx

Open an interactive terminal in the project where you want to use GoPro. You need Node.js 22+, npm, Git, [uv](https://docs.astral.sh/uv/) and Python 3.11 or later. Check that uv can find a local Python interpreter.

```sh
uv python find --offline ">=3.11"
```

For the main branch, run

```sh
npx github:lllllllNEO/GoPro#master
```

This command fetches the repository from GitHub. It does not require a published GoPro release on npm.

1. Leave **Action** on **Install** and check **Directory**. The default destination is your current project.
2. Use the arrow keys to navigate and **Space** to select assistants. Codex is selected by default.
3. Choose **Start Installation** and press **Enter**. GoPro verifies each selected installation and prints its path.

If you already have a checkout, run `node "/path/to/GoPro/bin/gopro.js"` from the target project instead. On Windows, run `.\install.ps1 -CheckOnly` from the checkout to check prerequisites. Run `.\install.ps1` to start setup. Node.js and npm must already exist to use npx.

Setup prepares Python packages in `_gopro/wheels`. For restricted networks, use a local checkout or packed archive and set `GOPRO_WHEELS` to a trusted copy of that directory from the same OS, architecture and Python version. Include `token-data` for offline token counting. GitHub updates and remote services still need connectivity.

## Start a project

Open a new chat in the destination project. In Codex, try

```text
$gopro Show me the installed modules and recommend the first step for this project.
```

To go straight to a role, try `$gopro-agent-analyst` for requirements or `$gopro-agent-dev` for implementation. Other assistants can select the same skills by name in their skill picker.

| Agent | Role | Skill |
| --- | --- | --- |
| BI | Business Analyst | `gopro-agent-analyst` |
| PM | Product Manager | `gopro-agent-pm` |
| PO | Product Owner | `gopro-agent-po` |
| UX | UX Designer | `gopro-agent-ux-designer` |
| SA | System Architect | `gopro-agent-architect` |
| DEV | Developer | `gopro-agent-dev` |
| CD | Creative Director | `gopro-creative-agent-director` |
| FA | Founder Advisor | `gopro-founder-agent-advisor` |
| TS | Toolsmith | `gopro-toolsmith` |

For focused tasks use `gopro-build`, `gopro-code-review` or `gopro-qa-generate-e2e-tests`.

## What gets installed

The five modules are Core Tools, Method, Creative, Founder and Toolsmith. Each selected assistant receives 31 skill and module folders. All assistants share project settings in `_gopro/config.toml`, scripts in `_gopro/scripts/` and generated work in `_gopro-output/`. Setup defaults to a monorepo.

| Assistant | Project directory |
| --- | --- |
| Codex | `.agents/skills/` |
| Claude Code | `.claude/skills/` |
| Cursor | `.cursor/skills/` |

Installation stops if `_gopro`, `_gopro-output` or a matching skill folder already exists. Keep existing work and try a fresh project directory if you need to compare installations. **Update** and **Uninstall** are previews only.

## Development

The CLI and npm package read directly from [framework/skills](framework/skills). To inspect the package contents from the repository root, run `npm pack --dry-run --ignore-scripts`. To test the CLI, run `node bin/gopro.js --help`.

From the `framework` directory, use `uv run --frozen python tools/validate_skills.py --strict` and `uv run --frozen python tools/validate_file_refs.py --strict` to validate skills and references. Run `uv run --frozen python -m pytest` for the test suite.

The latest local Windows run had five unresolved failures involving file symlinks and Git ignore rules. These development tests do not run during installation.

## License

[MIT](LICENSE)
