# Phase 2. Equations — Opus 5.5, high

Part of the pdf-to-word workflow. Read [`../WORKFLOW.md`](../WORKFLOW.md) sections 1–3 first.
Also needed: `../reference/src-syntax.md` (`@EQ`, `@MATH`); in `../reference/lessons.md` the lessons on equation numbers and "Equations: pick the LaTeX that gives the right OMML".

- Retype **every** numbered equation in LaTeX into `ex/eqs.txt`, one line each as `key | (number) | LaTeX`, e.g.:
  ```
  p28_2 | (11) | W_{0}=0,0613V_{0}^{2}
  ```
  - In `src.txt`, put `@EQ key` where the equation goes. The key `pPAGE_INDEX` comes from `draft.md`.
  - Leave the number column empty for unnumbered equations.
  - Blank lines and lines starting with `#` are ignored. Only the first two `|` split a line, so the LaTeX may contain `|`.
- Typing conventions:
  - the decimal mark is a comma, as in the source;
  - lowercase words inside an equation are written `\text{khi}`;
  - thousands spacing is written `3\,600`;
  - `\text{trong đó}` keeps its spaces; `\arcsin`, `\min`, `\max` and the like are set upright; in simple inline math `-` is a minus sign and a binary `+ − ± ∓` or a relation sign gets a space on each side, as in Word (`$1,2-0,5β$` → "1,2 − 0,5β", `$m_{ef}≤20$` → "mef ≤ 20"): do not type the spaces yourself (`../reference/src-syntax.md`).
- **Never trust extracted text for symbols.** PDFs use subset-embedded fonts and are often misread, e.g. `т` for `m`, `#` for the subscript `f`. Always look at the source image.
- Inline symbols in `src.txt` (`$W_{k}$`, `$z_{e}$`…) are checked against the source image too.
- Read the source with crops (`scripts/zoom.py src.pdf src.pdf <png> <page> x0 y0 x1 y1 [dpi]`, or the equation's rectangle in `ex/rects.json`), not whole pages: a crop at 150–200 dpi shows a subscript better than a page and costs far less.
- A long standard is done in lanes (`Lane: k` in the brief, WORKFLOW.md section 1): work in the lane folder `lanes/<k>/` as in a work folder, only on its part; its gate `qa/gate.py 2` there checks the lane's part only. Without lanes, a chunk of pages in one folder (`Pages: A-B` in the brief): only the equations on those pages, gate `qa/gate.py 2 --pages A-B`.

Gate:
1. Rebuild:
   ```bash
   venv/bin/python scripts/build.py out.docx && zsh scripts/finalize.sh out.docx out_f.docx out.pdf
   ```
   On Windows: `bash scripts/finalize.sh …` in place of `zsh scripts/finalize.sh …`.
2. Export the equation comparison images:
   ```bash
   venv/bin/python qa/eqsheet.py out.pdf
   ```
   An equation typed from a text line, or one whose band holds more than the equation, has no source crop (a red strip). Write its rectangle, `{"key": [page, x0, y0, x1, y1]}` in PDF points as in `ex/rects.json`, to a file named `qa/out/eq-rects-<anything>.json` (for example `qa/out/eq-rects-p1-55.json`; in a lane, the lane's `qa/out/`). `eqsheet.py` reads every `qa/out/eq-rects*.json` itself (`--rects FILE.json` adds others), and `lanes.py join` copies a lane's files to the work folder, so the sheets of the whole document still find them. A band that holds two numbered equations is split into its key and `<key>_b`, the `_b` rectangle in that file. Do not patch `eqsheet.py` or edit `ex/rects.json` for this: `tabcmp.py` reads it.
   Open **every** image `qa/eq*.png`, once each. Source on top, output below. Compare subscripts, exponents, fractions, roots, signs and equation numbers.
3. Check the Greek letter counts:
   ```bash
   venv/bin/python qa/greek.py out.pdf
   ```
   The counts are a pointer, not a proof: they cover the whole document, and Word math subscripts come out of `out.pdf` garbled, so a letter inside an equation can be counted wrong on either side. Look at the context of any difference with `qa/greekctx.py out_f.docx`; Greek letters inside equations are confirmed on the `eqsheet.py` images. The `φ+ϕ` row adds the two: Word's math font draws φ (U+03C6) and ϕ (U+03D5) the other way round from many source fonts, so check the **shape** on the images (lesson in `../reference/lessons.md`).
4. The number of equation numbers in `out.pdf` equals the count recorded in phase 0. `gate.py 2` reads the labels set alone at the right margin, `(12)`, `(12a)`, `(5.1)`, `(5.50b)`, `(A.3)`, in both PDFs and compares them in order. A label the source prints elsewhere on its line, or one Word wraps onto the equation line, shows as missing or extra: check it on the page and list it under `gate_accept` `equation numbers`. Labels drawn inside a `@FIG` picture (a table of formulas printed as a picture band) or written in `@GRID` cells are not counted, on either side, and are listed as "not counted": such a table is typed in phase 3 as `@GRID`, and its labels are checked there by eye.
