---
title: "Module Registration, Naming, and Distribution"
when: "Module shapes, prefixes, npx skills add"
tags: [registration, naming, prefix, distribution, packaging, retired, update_source, gopro-prefix]
related: [toolsmith/shapes, core-tools/modules]
---

# Registration, Naming, and Distribution

## Registration options

| Choice | When to pick | What it gives |
|---|---|---|
| **Single-skill module (default)** | One standalone skill registered in a GoPro project. | Setup questions, `gopro` Help routing, update checks, and dependency resolution. |
| **Member of existing module** | Expanding an existing or custom module. | Shared module namespace, setup questions, routing, and agent roster. |
| **Plain skill (unregistered)** | Project has no GoPro install, or user explicitly opts out. | Runs standalone, invisible to `gopro` Help, setup, and update checks. |

## Naming & prefixes

- Use your own org/module prefix (`acme-release-notes`, `acme-agent-reviewer`, record `gpmod-acme`) so custom skills stay visually and operationally distinct from official `gopro-*` skills.
- Reserve `gopro-` for official modules (`gopro-<code>-<skill>`, agents `gopro-<code>-agent-<name>`).
- Module record folders use `gpmod-<code>`.

## Adding to modules & publishing

- **Own/org module:** Author inside your source repository (never inside an installed copy that updates overwrite), register the new skill with the module, and update routing/roster through TS's build or package flow.
- **Extending GoPro Method locally:** Create your own prefixed module whose skills depend on or recommend Method skills rather than editing installed Method files.
- **Distribution & versioning:** Organize skills cleanly under the repository's `skills/` directory, validate before tagging a release, bump the module version per release, and ship retirement/migration descriptors when breaking changes land. For exact manifest fields and CLI steps, consult `gopro-toolsmith` or the [Module Files Reference](https://github.com/lllllllNEO/GoPro#readme).
