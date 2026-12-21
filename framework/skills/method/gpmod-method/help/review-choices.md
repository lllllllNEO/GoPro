---
title: "Review Depth and Choices"
when: "gopro-build review depths (none/quick/thorough), lenses"
tags: [review, depth, quick, thorough, lenses, code-review, walkthrough, customize, slow]
related: [method/validation-skills, method/implementation-skills]
---

# Review Choices

## Depth in `gopro-build`

- **`none`:** No review (throwaway prototypes only).
- **`quick` (default):** One reviewer checks ACs, repo agent rules, and bugs.
- **`thorough`:** Four independent lenses (bare diff, edge cases, test gaps, intent alignment) for risky or design-heavy changes.
- `gopro-build` fixes clear findings, asks on intent gaps, and logs pre-existing issues to `deferred-work.md`.

## Another pass & when to stop

- Re-run review on a `built` plan by passing that plan to `gopro-build`. Once `done`, use `gopro-code-review`.
- `gopro-code-review` accepts PRs, branches, commits, or diffs (supply the ticket/plan/intent so it judges against intent, not just code style; defaults to `thorough`).
- Stop when findings are minor corner cases. Real findings on a third pass point to a weak spec or inconsistent repo rules — fix those upstream instead of looping review.
- **Slow reviews:** Caused by `thorough` multi-lens depth, bloated `AGENTS.md`, huge source files, or serial subagents; offer `quick`.
- **Human review:** Use `gopro-walkthrough` for guided human comprehension/sign-off; `gopro-retrospective` runs whole-epic review at epic end.
- **Customize:** `gopro-customize` sets default depth per skill and adds, replaces, disables, or re-targets lenses.
