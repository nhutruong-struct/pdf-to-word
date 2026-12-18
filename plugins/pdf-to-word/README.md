# Struct PDF to Word

Convert technical standards from PDF to Word, verbatim.

## Overview

Struct PDF to Word turns a technical standard (TCVN, TCXDVN, QCVN…) from a text-layer PDF into a clean, standard Word document with real equations, real tables, a cover, a running header and a table of contents, plus a PDF exported from Word. Every word, symbol, formula and number is kept exactly as in the source. Each conversion is checked automatically against the source PDF and then read by an independent reviewer, so you get a Word file you can edit and trust.

## Key use cases

- **Convert a standard verbatim**: turn a TCVN, TCXDVN or QCVN standard into an editable Word document without retyping, keeping every word, symbol and number as printed.
- **Real equations and tables**: formulas become native Word equations and tables become real Word tables, not pictures, so they can be edited, copied and searched.
- **Checked against the source**: automatic text, character and spacing comparisons with the source PDF, then an independent review that lists every deviation, normalization and suspected error in the source.
- **Unattended run**: answer a few questions once and the Coordinator runs every phase in the background through the plugin's agents, then reports when the Word file is ready.

## Skills

- `coordinate-standard`: runs all phases unattended through the plugin's agents (Claude Code);
- `convert-standard`: phases 0–6 and 8;
- `review-standard`: phase 7, independent review.

Requirements: macOS or Windows 10/11 with Microsoft Word (desktop), Python 3.9+; on Windows, Git Bash (with Git for Windows).

Install in Claude Code:

```
/plugin install pdf-to-word --marketplace nhutruong-struct/pdf-to-word
```

Installation, usage and contribution guide: <https://github.com/nhutruong-struct/pdf-to-word>. Questions and bug reports: <https://github.com/nhutruong-struct/pdf-to-word/issues>.
Workflow: [`skills/convert-standard/WORKFLOW.md`](skills/convert-standard/WORKFLOW.md) (common rules), with one file per phase in `skills/convert-standard/phases/` and the syntax, settings and lessons in `skills/convert-standard/reference/`.
