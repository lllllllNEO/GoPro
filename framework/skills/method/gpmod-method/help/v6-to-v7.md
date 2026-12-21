---
title: "Upgrading from GoPro v6 to v7"
when: "Retired v6 skills/files & gopro migrate method"
tags: [v6, v7, migrate, migration, deprecated, retired, sprint-status, epics-md, gopro-spec, gopro-ticket, gopro-quick-dev, gopro-help, gopro-correct-course, document-project]
related: [method/ticketing-and-epics, method/greenfield-vs-brownfield]
---

# Upgrading from GoPro v6 to v7

v7 replaces fragmented v6 files and standalone workflows with the fractal Intent-Spec Tree and specialist agents on `gopro-facilitate`.

## Where v6 concepts moved

| v6 skill / file | v7 equivalent |
|---|---|
| `gopro-help` + installer menus | `gopro` (`gopro setup`, `gopro status`, `gopro migrate`, Help) |
| `gopro-spec` + `gopro-ticket` + `gopro-create-epics-and-stories` + `gopro-sprint-planning` + `gopro-correct-course` | PO (`gopro-agent-po`: Minimal Altitude SOT, slicing, Epic Inception, board, `REPLAN`) |
| `epics.md` + `sprint-status.yaml` | Fractal folders (`program-*` / `initiative-*` / `epic-*`) with `tickets/tickets.toml` and local `story-*-plan.md` |
| `gopro-product-brief`, `gopro-prfaq` | BI (`gopro-agent-analyst`) on `gopro-facilitate` |
| `gopro-prd` | PM (`gopro-agent-pm`: `prd-program`, `prd`, `prd-epic`) |
| `gopro-ux`, `gopro-architecture` | Absorbed into UX (`gopro-agent-ux-designer`) and SA (`gopro-agent-architect`) |
| `gopro-quick-dev` | `(Story ->) gopro-build` (60s inline preamble for standalone stories) |
| `gopro-generate-project-context` / `gopro-document-project` | `gopro-project-context` (lean `AGENTS.md`) + `gopro-deep-recon` (factual codebase research) |
| `gopro-builder` | `gopro-toolsmith` (TS) + `gopro-eval` |

## Migrating an existing v6 project

Run `gopro migrate method` before starting new v7 work: `migration-1.toml` moves v6 planning artifacts into an initiative container, and `migration-2.toml` nests ticket breakdowns under `tickets/`. Keep projects that rely on unmigrated external v6 modules on v6 until those modules ship v7 updates.
