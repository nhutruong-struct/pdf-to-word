# Phase 0. Prepare — Sonnet, medium

Part of the pdf-to-word workflow. Read [`../WORKFLOW.md`](../WORKFLOW.md) sections 1–3 first.
Also needed: `../reference/standard-json.md`; lesson "Measure the page geometry in phase 0" in `../reference/lessons.md`.

1. Check the PDF has a text layer: open it with PyMuPDF and count characters on a few pages. If it is a scan, **stop** and tell the user: this workflow does not handle scans yet (see `ROADMAP.md` in the repository).
2. Create the work folder:
   ```bash
   zsh "<plugin>/skills/convert-standard/tools/setup.sh" "<file.pdf>" "<work folder>"
   ```
   On Windows run the `.sh` scripts with `bash` (Git Bash, the shell Claude Code uses there) in place of `zsh`; everything else is the same.
3. Fill in `standard.json`:
   - document number and title;
   - `skip_pages`: pages that are not body content (back cover, contents, foreword);
   - `first_body_page`: the first page of body content. `1` when the source has no cover and its body starts on page 1 (a web print): only then does `extract.py` read page 1;
   - `page_offset`, `header_y`, `footer_y`: printed page number versus PDF page number, and the header/page-number zones. `gate.py 0` reads the printed page numbers and header positions from the PDF and reports the right values if yours differ (a source with no printed page numbers gives a MANUAL line that lists the few number-only lines it found at the page foot, such as an exponent or a table cell: check them, keep the defaults and note it in `HANDOFF.md`);
   - `margin_left`, `margin_right`, `mirror_margins`: the text block, when it is not the A4 TCVN default. `gate.py 0` measures it (check `text margins`) and prints the values to set;
   - `foreword`: the foreword **copied verbatim** from the PDF, with `*italic*` where the page sets it (a literal asterisk is `\*`, typed `"\\*"` in JSON). Leave it `[]` when the source has none: the build then writes no "Lời nói đầu" page;
   - the front matter the source shows: `toc_levels` 3 if its TOC lists `###` clauses, `foreword_in_toc` if its TOC lists "Lời nói đầu", `cover_subtitle_place` `"code"` for an edition line under the document number, `cover_emblem` and `cover_kind` for the top line of the cover (`""` and `"QUY CHUẨN KỸ THUẬT QUỐC GIA"` for a QCVN, `"TIÊU CHUẨN VIỆT NAM"` for an older TCVN) and `doc_subject`. An introduction ("Lời giới thiệu") has no key: phase 1 carries it in `src.txt` (`../reference/standard-json.md`).
4. Write into `HANDOFF.md`: the source's page count, numbered equation count, table count and figure count (counted from the PDF). These are the reference numbers for later phases.
