# Outputs: work folder, review report, library filing

Part of the pdf-to-word workflow. Read [`../WORKFLOW.md`](../WORKFLOW.md) sections 1–3 first.

## The work folder

`<file name> - work/`, next to the PDF. It is kept so the document can be fixed and rebuilt later.

```
<file name> - work/
├── src.pdf                   the source PDF (copied)
├── standard.json             settings for this standard: code, titles, cover, layout options, gate_accept
├── HANDOFF.md                status, source counts, parts (a)(b)(c), run decisions, lessons, usage
├── out_f.docx, out.pdf       the finished Word file and the PDF exported from it
├── REVIEW_REPORT.md          the independent review
├── ex/                       extracted data: src.txt, eqs.txt, tables.json, img/, rects.json
├── qa/                       check scripts, the gate, review_conclusions.tsv, out/ (full check output), sheets
├── scripts/                  build and helper scripts (copied from the plugin by setup.sh)
└── venv/                     Python environment
```

## `REVIEW_REPORT.md`

It always has three parts:

- **(a) Content deviations** from the source, each with its page and exact place. Must be empty before delivery.
- **(b) Normalizations** made on purpose (a split glued word, a look-alike letter replaced, what the page shows where the text layer differs). Kept or undone according to the user's start decision, and listed so any of them can be reversed.
- **(c) Suspected errors in the source itself.** Noted only; kept verbatim unless the user chose to fix obvious typos (never a number, symbol or formula).

## Library filing (phase 8)

Into the folder the user chose, following their own layout if the library already has one. The suggested layout:

```
<library>/<document number>/<year>/
├── 01. ORIGINAL/    <file_stem> (original).pdf
└── 02. FORMATTED/   <file_stem> (formatted).docx and .pdf
```

Existing files are backed up as `<name>.bak-<YYYYMMDD>.<ext>` before they are replaced, if the user chose that; otherwise the run stops before phase 8 and names them.
