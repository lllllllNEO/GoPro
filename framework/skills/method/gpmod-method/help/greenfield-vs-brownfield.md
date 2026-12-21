---
title: "Greenfield vs Brownfield Starting Guide"
when: "Greenfield vs brownfield startup, prototype/PRD"
tags: [greenfield, brownfield, existing-codebase, legacy, onboarding, start, prototype]
related: [method/altitudes, method/prototyping, method/preparing-a-repo-for-agents, gopro-project-context/project-context]
---

# Greenfield vs. Brownfield

GoPro uses the same fractal loop for both new apps and legacy repos, but **what already exists** changes where you start and which docs are worth writing.

## Greenfield vs. brownfield at a glance

| Dimension | Greenfield (new product/app) | Brownfield (existing codebase) |
|---|---|---|
| **Source of truth for existing behavior** | Thin spine (`prd`, `ux-system`, `arch-spine`) + prototype findings. | **The live code.** Never write a heavyweight `document-project` prose overview; code is faster and never goes stale. |
| **First step** | Pick entry by altitude & certainty: direct build / throwaway prototype / `ux-system` / BI (`brief` or `prfaq`) / PM (`prd`). | Install GoPro + `gopro setup` in the repo, add a lean `AGENTS.md` via `gopro-project-context`, then run a small `gopro-build` change. |
| **Architecture** | `arch-spine` settles stack, seams, auth, tenancy, and telemetry up front for multi-epic work. | Skip SA for small pattern-following changes; use `agent-readiness` only if inconsistent/untested, or `arch-epic` when breaking existing seams. |
| **UX** | `ux-system` establishes `DESIGN.md` + `EXPERIENCE.md` early (or lead UX-first before any PRD). | Follow existing UI patterns unless altering flows; use `ux-epic` or `ux-quick` only for new screens or redesigns. |
| **Research** | `gopro-deep-recon` for external market/tech bake-offs before locking choices. | `gopro-deep-recon` on the repo/git history to produce cited factual briefs without prescribing changes. |

## Starting a greenfield project

- **Uncertain idea or high stakes:** Start with BI (`brief` or `prfaq`), `gopro-forge-idea`, or a fast throwaway prototype (`method/prototyping`).
- **Design-led product:** Start with UX (`trigger-map`, `ux-system`) to settle screens and `DESIGN.md` before writing a PRD or slicing epics.
- **Clear multi-capability product:** Run PM's thin `prd` (plus optional `ux-system` and `arch-spine`), then PO writes `initiative-*` and thin epics (`refined: false`).
- **One bounded capability or solo tool:** Start at a standalone `epic-*` (`prd-epic` or PO directly) or straight into `(Story ->) gopro-build`.
- **Once repo tooling settles:** Run `gopro-project-context` (`gopro-project-context/project-context`) to write a lean, verified `AGENTS.md` block holding repo policies, non-obvious run/test commands, and pitfalls so agents stay consistent across sessions without bloating context.

## Working in an existing (brownfield) codebase

1. **`gopro-project-context`** (recommended): creates or adopts a small verified `AGENTS.md` block; skipping it won't break builds, but agents may repeat repo-specific mistakes.
2. **`gopro-walkthrough`** or **`gopro-deep-recon`**: learn unfamiliar code interactively (`gopro-walkthrough`) or generate cited factual research for `gopro-build` (`gopro-deep-recon`).
3. **SA (`agent-readiness` or `arch-epic`)**: run `agent-readiness` only when inconsistent patterns or missing tests slow builds; otherwise have SA ratify existing conventions once a ticket exists.
4. **`gopro-build` (brownfield single-story flow):** pick one bounded change first — run `gopro-build` directly or write one standalone `backlog/story-<slug>.md` leaf (atomic EARS clauses, binding invariants, and `{project-root}`-relative `context:` paths) without creating an initiative or epic; `gopro-build` scans the codebase on every run and matches existing conventions automatically.
5. **`gopro-qa-generate-e2e-tests`**: add API/E2E coverage for critical existing flows before large refactors.

Size alone never pushes a brownfield change up a tier — escalate to PO (`epic-*`) or SA only when a change introduces new cross-component boundaries, schema migrations, or auth rules.
