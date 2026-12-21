---
title: "Toolsmith Shapes (Skills, Agents, Memory Agents, Modules)"
when: "Skill/module shapes (plain/agent/memory/utility)"
tags: [shapes, plain-skill, agent, memory-agent, rendered-skill, script-utility, module, sanctum]
related: [toolsmith/craft, toolsmith/packaging-and-registration]
---

# Toolsmith Shapes

TS picks the shape from discovery (purpose, consumer, output) and names it in the execution plan; users do not need to pick a shape up front.

| Shape | When TS chooses it | Core files |
|---|---|---|
| **Plain skill** | Default for one repeatable job with no persona or cross-session memory. | `SKILL.md`, optional `references/`, `scripts/`, `assets/`, `customize.toml`, `gpmod.toml` |
| **Agent with capabilities** | User wants a persistent persona (`<prefix>-agent-<name>`) guiding related capabilities across turns. | `SKILL.md`, `customize.toml` (`[agent]` + `[[agent.menu]]`), capability refs, optional `doc-templates/` |
| **Memory agent** | Agent must accrue knowledge across daily sessions (30th session materially differs from 1st); fails test → stateless agent + `persistent_facts`. | Bootloader `SKILL.md`, `customize.toml` (`[[agent.dominion]]`), `wake.py` + `init_sanctum.py` managing `_gopro/memory/<skill>/` |
| **Rendered skill / agent** | Explicitly requested for compile-time template filling via `render_skill.py` (`gopro-build` is one). Never used for memory agents. | `workflow.md` / step templates rendered at activation |
| **Script-backed utility** | Most work has one deterministic answer per input (parsing, counting, path resolution, transforms). | Thin `SKILL.md` + PEP 723 `scripts/*.py` + external `tests/` |
| **Document template** | User talks through a structured document (`gopro-facilitate` authors it; TS decides fit and wires agents). | `template-<id>.md` in `doc-templates/` or `assets/` |
| **Single-skill module** | Default registration for one skill in a GoPro project. | Single skill folder carrying both module metadata and skill help |
| **Multi-skill module** | Several related skills sharing config, help, and roster. | Shared `gpmod-<code>/` record (`help/`, `roster.toml`, `retired.toml`) + member folders |

## Memory-agent specifics

- **Sanctum & dominion:** `_gopro/memory/<skill>/` holds identity (`PERSONA`, `CREED`, `BOND`, `HOW-I-REMEMBER`, `CAPABILITIES`) and `memory/<kind>/` + write-once `raw/`. Built-in capabilities and scripts stay in the skill so updates reach born agents.
- **First Breath & Pulse:** First run discovers user name/language and mission (marking `memory/.born`); optional `PULSE.md` runs scheduled tending and tasks.
