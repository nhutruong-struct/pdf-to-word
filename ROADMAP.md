# Roadmap

The goal stays the same at every step: **a PDF in, a clean, standard Word document out, with the content unchanged and proven unchanged.**

This file lists what the recent releases delivered and what is still open, roughly in order. The order is a proposal: discuss changes, or claim an item, in an issue. The details of each release are in the [changelog](CHANGELOG.md).

## Delivered

### 2.3 – 2.6.1 (December 2026)

From the review of the TCVN 5574:2018 conversion.

- **Unattended Coordinator (2.3.0).** `coordinate-standard` asks every decision once at the start (library folder and backups, part (b) normalizations, part (c) suspected source errors), writes them to `HANDOFF.md` → `## Run decisions`, then runs every phase as a background agent and starts the next one itself when the gate passes. It stops only on a gate failed twice, a `BLOCKED` agent, part (a) not clean after two fix rounds, or a decision not covered at the start.
- **Lessons fed back (2.4.0).** The Coordinator collects what tripped the run and, once the Word file is ready, offers to open a pull request or an issue on this repository, following the copyright rule (`reference/feedback.md`).
- **Phases split by model (2.5.0).** Phase 3 became 3a tables (Opus) and 3b figures (Sonnet); phase 4 became 4a build and checks (Sonnet) and 4b concluding every `REVIEW` line (Opus). Each Agent call carries its phase's model and effort.
- **Earlier character checks (2.5.0).** New `qa/charset.py` (look-alike letters from other scripts, control characters); gate 1 runs it and `spacing.py`, so these are fixed before phases 2–4 build on them.
- **Long standards in page-range chunks (2.5.0, 2.6.0).** Phases 2, 3a, 3b and 4b run as agents of about 60 pages each (`qa/gate.py <phase> --pages A-B`); the review runs as 2–3 parallel parts merged by `qa/review_merge.py`.
- **Token efficiency (2.6.0).** Tool allowlists for the agents; `WORKFLOW.md` split into `phases/` and `reference/`; check output written to `qa/out/`; crop sheets for `REVIEW` lines (`qa/reviewsheet.py`); `REVIEW` conclusions in `qa/review_conclusions.tsv`; regex sweeps (`scripts/sweep.py`); hand-over after about 150 turns; token measurement per session and agent (`qa/usage.py`).
- **Fixes (2.6.1).** Running headers and page numbers of landscape pages dropped from the checks; parallel reviewers write separate check outputs; one-step install line.

### 2.0 – 2.2 (December 2026)

First public release as `struct-pdf-to-word`, with Claude Code and Codex marketplaces, CI and English docs (2.0.0); layout options that replaced per-document patch scripts: landscape tables, flush-left and smaller equations, figure scale, page breaks (2.1.0); spacing rules and the "Math Text" style (2.2.0); and fixes to `eqsheet.py`, `textdiff.py`, `finalize.sh` (no more hanging on Word dialogs) and `merge_figs.py`.

## Now (2.x): prove the pipeline end to end and make it testable

- **First end-to-end unattended run on 2.6.** Convert a full standard with `coordinate-standard`, without intervention, and publish the numbers from `qa/usage.py` (turns, peak context, input and output tokens per phase and agent) next to the 250M input tokens of the TCVN 5574 run. Turn every stop, `gate_accept` and patch script of that run into a fix, an option or a lesson.
- **Remove what is still specific to TCVN 2737:2023 from the tools:**
  - `scripts/build.py` has a built-in glued-word list, `GLUE_SPLIT`, taken from TCVN 2737. Move it to the per-standard `glue_split` key of `standard.json` (or a shared, reviewed dictionary) so a standard gets only the splits made for it and checked against its own pages;
  - `scripts/conv.py` writes a fixed header text and document title ("TCVN 2737:2023 …") when it runs on its own. Read them from `code` and `doc_title` in `standard.json`, or drop the stand-alone mode.
- **Open tool defects from TCVN 9386:2012**, listed with their workarounds in `reference/lessons.md`: extraction of page layouts other than A4 with mirrored margins, vertical centring and long merged tables in `build.py`, a width option for long `SYM` symbols, a whitespace-preserving `textdiff.py` mode, uncaptioned tables in `tabcmp.py`, the output page search of `reviewsheet.py`.
- **Open tool defects from TCVN 5575:2024** (the first full run on Windows, 4 lanes), listed with their workarounds in `reference/lessons.md`: `clean.py` for sources set with Word's equation editor (headings from the TOC, `TERM`/`SYM`, prose bands, `@C` continuation lines); captions on rotated pages and inside table frames in `structure.py`; a size and no-indent option for `@T` and tab stops for `LEG` (legends in columns); `find_tables` crop boxes from drawn border lines; `tabcmp.py` numbers for a `@GRID` that replaces a picture band; per-cell font size and a right tab for formula numbers in `@GRID` cells.
- **Synthetic test PDFs and unit tests in CI.** A small set of PDFs made from Word or LaTeX files that contain no copyrighted text (equations, merged table cells, landscape tables, figures with legends, look-alike letters, glued words), with expected outputs. Unit tests for `extract.py`, `clean.py`, `build.py`, `sweep.py` and the `qa/` checks, run by CI on every pull request. Tests that need Word stay local and are listed in the pull request.
- **A plugin icon.** A square PNG at `plugins/pdf-to-word/.claude-plugin/icon.png` (512–2048 px, under 2 MB), the last warning of `claude plugin validate`.
- **More `standard.json` profiles** for common layouts (TCVN, QCVN, TCXDVN), so phase 0 starts from the closest one instead of measuring every key.

## Next (3.x): scanned PDFs and OCR

- Phase 0 detects a scan (no text layer, or a poor one) and routes to a scan pipeline instead of only warning.
- OCR of the body text with Vietnamese support (for example OCRmyPDF/Tesseract `vie`, or a vision model), with per-word confidence.
- Equations from images to LaTeX (vision model), compared against the page image the same way as phase 2.
- Tables from images to `@GRID`, compared cell by cell.
- Low-confidence words and cells become `REVIEW` lines, so phase 6 and the independent review still check everything that is not certain.
- The same build, gates and review as the text-layer pipeline. The design is in [docs/development.md → Adding a new pipeline](docs/development.md#adding-a-new-pipeline).

## Later: more layouts, documents and languages

- **Two-column layouts.** Extraction (`extract.py`, `conv.py`) and the comparisons were built and tested on one-column pages only; detect columns and read them in order.
- **Keywords in English and other languages.** The scripts match Vietnamese keywords (`Bảng`, `Hình`, `Phụ lục`, `CHÚ THÍCH`, `tiếp theo`, `kết thúc`). Move them into a per-language set (for example `Table`, `Figure`, `Annex`, `NOTE`, `continued`) chosen in `standard.json`, so English standards (ISO, EN, ASTM translations) and bilingual ones work.
- **Other document types:** codes and regulations, design guides, textbooks, reports, specifications, each with a profile for page layout, cover and header style.

## Platforms and agents

- **A path without Microsoft Word.** For example LibreOffice for the table of contents and the PDF export, with a bundled MathML-to-OMML transform; the output must pass the same checks.
- **Codex orchestration.** Today Codex runs the phases by hand. An orchestrated mode needs a Coordinator that starts one Codex task per phase with the right model, runs the gate itself and keeps the review independent, as the Claude Code Coordinator does with its agents.
