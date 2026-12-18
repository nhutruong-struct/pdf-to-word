# Phase 3. Tables — Opus 5.5, high

Part of the pdf-to-word workflow. Read [`../WORKFLOW.md`](../WORKFLOW.md) sections 1–3 first.
Also needed: `../reference/src-syntax.md` (`@TABLE`, `@GRID`), `../reference/standard-json.md` (`table_fix`, `landscape_tables`, `gate_accept`); in `../reference/lessons.md` the lessons on table borders and `gate_accept`.

- **Tables that `tables.json` reads correctly:** use `@TABLE pPAGEtN`.
  - Fix misread cells with `table_fix` in `standard.json`, as `{"wrong text": "right text"}`.
- **Complex tables** (multi-level merged cells, math in cells, tables `tables.json` misreads badly): retype them as an `@GRID ... @ENDGRID` block (`../reference/src-syntax.md`). A drawing inside a cell is a picture cell, `{img <key> <width cm>}`, cropped from the source. A cell that holds only one formula with a fraction, root or sum (and at most a closing `;`) is set as a display equation, so its fractions are full size.
- **After any change to the math spacing** (a plugin update, a sweep over `$…$`), rebuild and look at every `@GRID` table again: on TCVN 5575:2024 four grids already checked wrapped their cells after one.
- **Tables printed on landscape pages** (many columns): list their captions under `landscape_tables` in `standard.json` (`../reference/standard-json.md`). On a portrait page their cells break one character per line.
- **Empty source cells** stay empty.
- The same misread in many cells (a look-alike letter, a lost space) is fixed with `scripts/sweep.py`, which also sweeps `ex/tables.json`.

Gate (after rebuilding as in phase 2): `venv/bin/python qa/gate.py 3`, which runs:
1. ```bash
   venv/bin/python qa/tabcmp.py out_f.docx
   ```
   Every table `OK` (the screen shows the `DIFF` lines and a count; every line is in `qa/out/tabcmp.txt`). `@GRID` tables report `src 0` because the machine cannot read them; compare them cell by cell by eye (`scripts/zoom.py` crops the same region from both PDFs). Each line ends with the table's source pages, which `--pages` uses.
   - `tabcmp.py` compares numbers only. An `@TABLE` that is `OK` can still have values out of line with their rows, lost fraction bars or bars over symbols, or notes merged into one paragraph (TCVN 10304:2025, tables E.1, 25, D.1): check every table by eye in `out.pdf` (gate MANUAL "tables by eye").
   - A `WARN` line is a table area inside a figure rect of `ex/rects.json`, usually a continuation page cropped as a figure; `tabcmp.py` does not read it (gate MANUAL "tables inside figure rects"). Compare its numbers by eye or by script.
2. Also run:
   ```bash
   venv/bin/python qa/tabwords.py out_f.docx
   ```
   No glued or misread words left in tables.
3. The table count equals the count recorded in phase 0 (in a lane, `lanes/<k>/`: the tables on its pages; the whole count is checked after `lanes.py join`).
