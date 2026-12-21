---
title: "Team Adoption and Shared Rules"
when: "Team _gopro/custom/, rules.toml, AGENTS.md, hooks, .user.toml, polyrepo, worktrees, standalone, skill placement"
tags: [team, adoption, customization, config, rules, baseline, overrides, user-toml, polyrepo, workspace, standalone, worktree]
related: [gopro-customize/customization, gopro-facilitate/facilitate]
---

# Team Adoption and Shared Rules

Teams share conventions through committed files under `{project-root}/_gopro/custom/` and short rules in `AGENTS.md`, while individuals keep personal preferences in gitignored `*.user.toml` files.

## Choose the file by scope

| Scope | Where it goes | Committed |
|---|---|---|
| Every session, even outside GoPro skills | `{project-root}/AGENTS.md` (keep short and verified) | Yes |
| Central defaults or module settings | `_gopro/config.toml` (`gopro`) or `_gopro/custom/config.toml` (`gopro-customize`) | Yes |
| Cross-skill shared rules by glob | `_gopro/custom/rules.toml` via `gopro-customize` | Yes |
| Every workflow one agent runs | `_gopro/custom/<agent-skill>.toml` via `gopro-customize` | Yes |
| One workflow skill | `_gopro/custom/<workflow-skill>.toml` via `gopro-customize` | Yes |
| Personal rules, overrides, or central settings | `_gopro/custom/rules.user.toml`, `<skill>.user.toml`, or `config.user.toml` | No |
| Shared document templates / extensions | `_gopro/custom/facilitate-templates/` or `_gopro/custom/ingest-templates/` | Yes |
| Team knowledge & external sources | `_gopro/custom/knowledge/*.md` or `[core.knowledge_sources.<id>]` in `_gopro/custom/config.toml` | Yes (`config.user.toml`: No) |

## What teams configure most often

- **Shared rules (`rules.toml`):** Apply `persistent_facts`, `activation_steps_prepend`, or `on_complete` across matching `gopro-*` skills in one file without duplicating overrides.
- **Standing facts (`persistent_facts`):** Short rules or `file:` pointers to living team docs.
- **Required tools & MCPs:** Name exact tools and when to consult them, or register `[core.knowledge_sources.<id>]` / `[core.artifact_destinations.<id>]`.
- **Completion hooks (`on_complete`):** Post-run actions such as publishing after explicit confirmation.
- **Templates & extensions:** Extend shipped templates with `extends: <id>` in `_gopro/custom/facilitate-templates/` so upstream updates still arrive.
- **Weekly baseline promotion:** Experiment in `.user.toml` files and promote proven rules into committed team `.toml` files.

## Workspace and multi-repo layouts

Choose how `_gopro/` maps to your repositories; installed skills can live in any project or global tool folder independently:

- **Single repo:** Put `_gopro/` in the repository root.
- **Shared-parent polyrepo:** Put workspace `_gopro/` in the parent folder above sibling repos so every repo inherits team/personal config and output folders, while an individual repo may still keep its own `_gopro/` layered on top.
- **Scattered polyrepo:** When repos sit in separate folders without a common `_gopro/` parent, run `git config gopro.workspace <path-to-workspace>` inside each repo so local git config points to the shared workspace `_gopro/`.
- **Out-of-tree worktrees:** Linked git worktrees automatically resolve their main checkout's `_gopro/` via git `commondir` (and fall back read-only to main-checkout `*.user.toml` files).
- **Standalone opt-out:** Set `core.standalone = true` in a repo's `_gopro/config.toml`, `_gopro/custom/config.toml`, or `config.user.toml` (or pass `--no-workspace`) to block outer workspace inheritance cleanly.
- **Harness skill placement:** Harnesses that stop skill discovery at `.git` (such as Antigravity) will not load skills placed only above sibling repos; install skills user-globally or inside each repo instead, separate from `_gopro/`.
