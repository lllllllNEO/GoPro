---
title: "GoPro Modules Architecture"
when: "Module layout: gpmod-<code>, routing.toml, [skill.help]"
tags: [modules, gpmod, routing, roster, retired, packaging, single-skill, doc-templates]
related: [gopro-party-mode/party-mode, core-tools/team-adoption]
---

# GoPro Modules

A GoPro module bundles related skills with a module record so `gopro` discovers, configures, validates, and updates them automatically with zero central registry or build step.

## Module record contents (`gpmod-<code>/`)

| Piece | Role |
|---|---|
| Module manifest | Declares the module code, version, member list, dependencies, and setup questions answered during `gopro setup`. |
| Stub skill & `help/routing.toml` | Marks the record as installable and provides routing metadata, rules, and optional cross-module slots for `gopro` Help. |
| `help/<topic>.md` | Cross-cutting frontmatter-indexed topic guides retrieved on demand via `knowledge.py`. |
| `doc-templates/` | Optional `gopro-facilitate` templates owned by the module (`agents:` wires them to owning personas). |
| `roster.toml` | Required whenever a module ships agents (optional otherwise); defines agent members, non-skill guests, and party groups. |
| `retired.toml` & `migration-<n>.toml` | Optional upgrade metadata for retiring/renaming old skills (`gopro setup`) and running version migrations (`gopro migrate`). |

## Composition shapes

- **Multi-skill module:** A `gpmod-<code>/` record beside sibling member skills (or an agent/party-only module with guests and groups).
- **Single-skill module:** One skill folder serving as both the skill and its module record, optionally carrying `help/` guides and templates.

## Setup answers & authoring

- Setup questions prompt once per module scope (shared team config vs. personal gitignored user config).
- For manifest schemas and installation details, consult [Module Files Reference](https://github.com/lllllllNEO/GoPro#readme) or recommend `gopro-toolsmith` (TS) when installed to scaffold or validate a module.
