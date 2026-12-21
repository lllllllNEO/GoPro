---
title: "Planning Skills in Detail"
when: "PO, PM, UX, SA roles, Capabilities Matrix, EARS, spec_lint"
tags: [planning, po, pm, ux, sa, prd, architecture, slicing, epic-inception, capabilities-matrix, ears, asd-ste100, spec-lint, trace]
related: [method/altitudes, method/ticketing-and-epics, method/epic-sizing-and-inception, gopro-agent-ux-designer/ux-designer, gopro-agent-architect/architect, gopro-agent-pm/pm]
---

# Planning Skills in Detail

## PO — Product Owner (`gopro-agent-po`)

PO owns the **Minimal Altitude SOT** (`program-*.md`, `initiative-*.md`, `epic-*.md`), slicing, Epic Inception orchestration, Refined Story authoring, and board management (`method/ticketing-and-epics`).

- **Reconciles & arbitrates:** Distills upstream inputs into atomic EARS requirements (`E0X-REQ-xx` / `REQ-NN`), `CAP-N` capabilities, and `INV-N` invariants, preserving upstream IDs verbatim and adopting `companions:` in one pass (legacy `R<n>`/`FR` trees stay readable).
- **Verbatim maps & closed-loop OKRs:** Adopts `prd-program`, `prd`, and `prd-epic` Capabilities Matrix and Epic maps verbatim; on non-PRD inputs lacking a success measure, asks how production will measure success and maps every `OKR-N` to an owning epic and story measurement requirement or flags unmapped gaps.
- **Writes:** `<type>-<slug>.md` (dedicated initiative, epic, and chunky EARS story templates; legacy `ticket_template` overrides still work), `.memlog.md`, `tickets/tickets.toml`, nested containers, `story-<slug>.md`, and `{output_folder}/backlog/`.

## PM — Product Manager (`gopro-agent-pm`)

PM coaches product contracts (`prd-program`, `prd`, `prd-epic`, `srs`, `pitch`, `launch`, `prototype-plan`, `charter`, `experiment`) by blast radius and stakes (`gopro-agent-pm/pm`). Skip for single bounded stories (`gopro-build`) or light pre-commitment briefs (BI `brief` → PO).

## UX — UX Designer (`gopro-agent-ux-designer`)

UX coaches UX-first or PRD-backed UI systems, branding, websites, external design-tool handoffs (Google Stitch, Claude Design, Figma), and UI audits (`gopro-agent-ux-designer/ux-designer`). Skip when work has no meaningful UI.

## SA — System Architect (`gopro-agent-architect`)

SA owns ticket-tree technical spines/epics (`arch-enterprise`, `arch-spine`, `arch-epic`) and standalone RFCs, tech evaluations, APIs, agent-readiness, and security/production reviews (`gopro-agent-architect/architect`).

## Slicing & Epic Inception rules

- Slicing an initiative adopts the PRD Epic Map verbatim (or cohesive capabilities — never rollout phases) into thin epics (`refined: false`).
- At **Epic Inception**, PO checks open product questions (fresh-chat PM `prd-epic` if open, else fills epic SOT directly), offers fresh-chat UX (`ux-epic`) for UI epics at real stakes and SA (`arch-epic`) for shared contracts/migrations, then slices chunky journey stories into `tickets.toml` + `story-<slug>.md` (skipping standalone setup/go-live stories unless requested).
