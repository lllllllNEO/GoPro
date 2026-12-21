---
title: "Working in an Organization"
when: "Org coding standards, DESIGN.md, Jira, multi-team"
tags: [organization, enterprise, approvals, jira, confluence, coding-standards, design-md, personas, multi-team, replan]
related: [method/team-rollout, method/epic-sizing-and-inception, method/multi-engineer-teams, method/ticketing-setup, method/monorepo-and-polyrepo, core-tools/team-adoption]
---

# Working in an Organization

Use the full path (`prd`, `ux-system` if UI-bearing, `arch-spine`, Epic Inception, tracking) when external stakeholders must approve scope, multiple teams/epics share contracts, or compliance mandates named deliverables. Solo builders or aligned small teams skip straight to PO or `gopro-build`.

## Existing PRDs, trackers & Confluence

- **Existing PRD / docs:** Pass external PRDs to PM (`gopro-agent-pm`) to `validate` read-only or reshape into an altitude-appropriate `prd` (tagging gaps `[ASSUMPTION]`). Never hand-edit generated `prd-*.md` files; update via PM so diffs stay consistent.
- **UX & SA:** Both inherit existing design systems, architecture docs, and live code rather than inventing greenfield stacks.
- **Jira, Linear, GitHub Issues:** Keep your tracker for team visibility and reviews. Markdown files remain the working spec; PO syncs via `publication` (`at_inception` or `on_start`) without overwriting local build plans. Teams with custom release/MVP fields can add them via `gopro-customize` on PO.

## Roles, personas, and document ownership

Each artifact has one owning agent so downstream specs never conflict silently (one person can wear several hats — roles are clean context lenses, not required headcount):

| Role | Skill | Owns |
|---|---|---|
| Analyst | `gopro-agent-analyst` | `brief`, `prfaq`, `opportunity`, `business-case`, `narrative`, `brd` |
| Product manager | `gopro-agent-pm` | `prd-program`, `prd`, `prd-epic`, `srs`, `pitch`, `launch`, `prototype-plan` |
| Designer | `gopro-agent-ux-designer` | `DESIGN.md`, `EXPERIENCE.md`, `BRAND.md`, mockups |
| Architect | `gopro-agent-architect` | `arch-enterprise`, `arch-spine`, `arch-epic` (+ `contract.yaml`), RFCs, readiness, ADRs |
| Epic / Board owner | `gopro-agent-po`, `gopro-build`, `gopro-retrospective` | Container SOTs, ticket tree, stories, local plans, retrospectives |

**Why distinct personas beat one orchestrator:** Separating BI, PM, UX, SA, PO, and DEV keeps each session's context focused on one discipline's rubric (product discovery vs. architecture vs. verification) instead of blending conflicting goals in one long prompt.

## Enforcing coding standards & `DESIGN.md`

- **Coding standards:** Keep `AGENTS.md` short for universal repo rules (`gopro-project-context`), and wire team coding standards or doc pointers into `_gopro/custom/gopro-build.toml` / `gopro-code-review.toml` via `persistent_facts` (`core-tools/team-adoption`).
- **Faithful `DESIGN.md` builds:** Attach `DESIGN.md`, `EXPERIENCE.md`, and mockups as `companions:` on the initiative/epic (via PO's reconcile pass). `gopro-build` walks the `Story -> Epic -> Initiative -> Program` parent chain and loads them into plan `context:`.

## Multi-team, multi-app & sign-off gates

- **Multi-app / multi-team:** Put shared cross-app/API work in a `program-*` container (`prd-program` + `arch-enterprise` for coupled seams, or `narrative`/`charter` + rollup if loose) at the workspace root above repos (`method/monorepo-and-polyrepo`).
- **Sign-off gates:** BI's PRFAQ verdict → PM's PRD validation → SA's `arch-spine` review → PO's slicing approval at Epic Inception → `gopro-retrospective` verdict.
- **Mid-flight changes:** Always start with PO (`gopro-agent-po` `REPLAN` — "this changed, what now"): she maps story, cross-epic, and companion blast radius, resolves contained changes in one pass, and routes only invalidated product (`PM`), UX (`UX`), or architecture (`SA`) companions with focused briefs before a final reconcile pass (never rewriting built plans).
