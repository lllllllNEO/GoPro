---
title: "Long Documents with Shard Pro"
when: "Split >50 KB markdown docs, TOC, .source/"
tags: [shard-pro, sharding, large-documents, toc, markdown, map-files]
related: [gopro-ingest/ingest]
---

# Long Documents with Shard Pro

`gopro-shard-pro` measures long markdown/text files (typically past ~50 KB / ~8,000 words) and losslessly splits them or adds a line-indexed table of contents without rewriting a word.

## Choosing an outcome

| Outcome | Use when |
|---|---|
| **Leave it** | Under ~50 KB, or must stay single-file and already has an accurate contents list. |
| **Split (default)** | Long document that is kept and edited; cuts into named shards with a main index file so agents load only relevant sections. |
| **Contents list** | Long document that must remain one file (PDF/Word export, linear review, fixed signed contract/manual, or tightly cross-referenced prose). |

For raw transcripts, chat logs, or voice memos, recommend `gopro-ingest` instead of `gopro-shard-pro`. Convert `.docx`, PDF, or HTML to markdown first before sharding.

## Using and maintaining a sharded document

- **Passing as input:** Give downstream skills the folder's main file (`<folder>/<folder>.md`), never `.source/` and never every shard at once.
- **`.source/`:** Holds the frozen pre-split original for deterministic verification checks; never edit or load it during normal work.
- **Editing shards:** Any agent can edit shards directly per the note in the main file (updating frontmatter summaries when coverage changes). Re-running `gopro-shard-pro` is optional and refreshes the map.
- **CI/pre-commit check:** Projects can enforce sync with `uv run --offline --no-index --find-links "{project-root}/_gopro/wheels" "{skill-root}/scripts/shard_tool.py" check "<folder>" --all`.
