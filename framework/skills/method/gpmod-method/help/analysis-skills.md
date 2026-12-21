---
title: "Analysis Documents in Detail"
when: "BI: brief, PRFAQ, trigger-map, brd, opportunity"
tags: [analysis, bi, brief, prfaq, brd, business-case, opportunity, narrative, experiment, trigger-map]
related: [method/altitudes, method/planning-skills]
---

# Analysis Documents in Detail

BI (`gopro-agent-analyst`) runs optional pre-commitment discovery (`gopro-brainstorming`, `gopro-deep-recon`, and facilitated analysis docs) so PM or PO receives clear, evidence-backed inputs.

## `brief` vs. `prfaq`

| Document | Purpose & pacing | Pick when | Skip when |
|---|---|---|---|
| **Product Brief (`brief`)** | Concise 1–2 page description of an idea the user already believes in (`freeform` default, switchable). | User knows what they want and needs sharper input for PO without full PRD weight. | Idea viability itself is in doubt (`prfaq`), or multi-stakeholder IDs/FRs/compliance are needed (PM `prd`). |
| **PRFAQ (`prfaq`)** | Amazon Working Backwards press release + hard customer/internal FAQs (`step-by-step`, `order: fixed`); researches market claims. | Unsure if idea is worth building, solution-first pitch, high capital/team commitment, or wants scrutiny. | Customer and problem are still blank (`gopro-forge-idea` or `gopro-brainstorming` first), or user only needs a brief. |

For headless `prfaq`, supply customer, problem, why it matters, and rough solution up front.

## Other analysis templates

- **`opportunity`:** Judges whether a problem is worth pursuing before proposing a solution.
- **`business-case`:** Go/no-go funding justification.
- **`narrative`:** Strategy or annual plan narrative (pairs with `program-*` rollup for loosely coupled initiatives).
- **`brd`:** Formal Business Requirements Document (`BR-N`, `RULE-N`) when business sign-off is separate from engineering delivery.
- **`charter` & `experiment`:** Shared with PM for program governance and hypothesis validation.
- **`trigger-map`:** User psychology and driving-forces alignment (shared with UX for UX-first discovery).
