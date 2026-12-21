---
title: "Processing Raw Inputs with Ingest"
when: "Transcripts, threads, memos, templates, raw/ notes"
tags: [ingest, transcripts, notes, raw, templates, voice-memos, citations]
related: [gopro-shard-pro/shard-pro, core-tools/team-adoption]
---

# Processing Raw Inputs with Ingest

`gopro-ingest` turns raw unstructured input (meeting transcripts, threads, voice memos, long reports) into concise, cited notes containing decisions, action items, open questions, and key points.

## When to use ingest vs. shard-pro

- **Use `gopro-ingest`** when extracting what matters from messy/conversational raw sources before running planning skills so downstream sessions read short cited notes instead of raw dumps.
- **Use `gopro-shard-pro`** when keeping and editing a structured >50 KB reference/spec verbatim.

## Outputs and templates

- **Original:** Stored unchanged in `{output_folder}/raw/` (or kept in place if already inside the repo). Set `raw` outside source control via `gopro-customize` for sensitive recordings.
- **Note:** Written into the calling workflow's `sources/` folder or `{output_folder}/notes/`, with every claim cited to timestamp, message, or section and a final completeness check against the raw.
- **Templates:** Core tools ships `meeting`, `thread`, `voice-memo`, `document`, and `one-on-one`; installed modules may add domain templates, and teams/users can add or `extends:` templates in `_gopro/custom/ingest-templates/` (or extra folders in `workflow.template_libraries`).
- Supports unattended/headless invocation for automated watchers.
