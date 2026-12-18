---
name: review-standard
description: Independent final review (phase 7) of a standard converted from PDF to Word with convert-standard. Compares out_f.docx and out.pdf against src.pdf word by word, formula by formula and table by table, and writes REVIEW_REPORT.md with three parts (content deviations, normalizations to approve, suspected errors in the source). Never edits the document. Use in a fresh session, not the one that built the file, when the user asks to review, check or verify a converted standard.
argument-hint: "<work folder> [--child] [--recheck] [--pages A-B --part K]"
---

# Independent review of a standard converted to Word

You are an **independent** reviewer. The Word file was built by another session. Your job is to find every place that differs from the source, not to defend the build.

**Recommended model: Opus 5.5, effort high** (on other agents: the strongest reasoning model). If the session runs another model, suggest switching in one sentence before starting.

Talk to the user in their language.

Workflow and syntax: `../convert-standard/WORKFLOW.md` (relative to this skill's folder). Read sections 1–3 (phases, verbatim rules, context budget) and `../convert-standard/phases/phase-7.md`; `phases/phase-5.md` and `phase-6.md` describe the checks you rerun, and `reference/src-syntax.md` the `src.txt` syntax if you need it.

## Rules

- **Never edit** `out_f.docx`, `out.pdf`, `ex/` or `standard.json`. Only write `REVIEW_REPORT.md`.
- **Do not trust** the conclusions in `HANDOFF.md` or `qa/review_conclusions.tsv`. Use them to learn the source counts and the declared normalizations, then check for yourself.
- Every finding names the **source PDF page** and the **exact text**. Nothing vague.
- Never dismiss a `REVIEW` line because it "looks like noise". Conclude it is noise only after looking at the source page image.
- Look at crops, not pages: `qa/reviewsheet.py` sheets for `REVIEW` lines and your own findings, `qa/eqsheet.py` for equations, `scripts/zoom.py` for one place. Open a whole page only for the layout skim (step 8) or when a crop is not enough. Check output is in `qa/out/`: read it with `grep` or a line range.

## Page range (`--pages A-B --part K`)

A long standard (over about 80 pages) is reviewed by 2 or 3 reviewers at the same time, each on a range of source (PDF) pages. With `--pages A-B --part K`:
- write **`REVIEW_REPORT.part<K>.md`**, never `REVIEW_REPORT.md` (the Coordinator merges the parts with `qa/review_merge.py`). Title line: `# Review report – <document number> – part <K>, pages <A>–<B> – <date>`. Same headings as below, `## (a)`, `## (b)`, `## (c)` included, even when a part is empty;
- run every automatic check on the whole document (they are quick), but report and look at only what lies on pages A to B: `REVIEW` lines whose page is in the range, equations, tables and figures on those pages, and the matching pages of `out.pdf` for the layout;
- part 1 also does step 1 (totals for the whole document) and the front matter (cover, foreword); the other parts skip them;
- keep your files apart from the other reviewers': run `export QA_OUT_SUFFIX=part<K>` once before the first command (check outputs then go to `qa/out/<check>.part<K>.txt`, the gate's to `qa/out/gate-7.part<K>.txt`), and give the sheet scripts your own prefix and range: `qa/reviewsheet.py out.pdf --pages A-B --prefix qa/rv<K>_`, `qa/eqsheet.py out.pdf --pages A-B --prefix qa/eq<K>_`;
- write your own scripts and scratch files only in `qa/part<K>/`: parallel reviewers that share a scratch folder overwrite each other's scripts;
- check your file with `venv/bin/python qa/gate.py 7 --part K`.

## Steps

Work in the work folder. If `out_f.docx` / `out.pdf` do not exist yet, stop and tell the user to do phases 5 and 6 first.

1. **Totals.** Count in the source and the output, and compare with `HANDOFF.md`:
   - numbered equations;
   - tables;
   - figures;
   - body pages.
2. **Structure:**
   ```bash
   venv/bin/python qa/structure.py out_f.docx
   ```
   Must print `differences 0`.
3. **Wording:**
   ```bash
   venv/bin/python qa/textdiff.py out_f.docx
   ```
   The screen shows the counts and the first lines; all `REVIEW` lines are in `qa/out/textdiff.txt`. Make the sheets:
   ```bash
   venv/bin/python qa/reviewsheet.py out.pdf [--pages A-B] [--prefix qa/rv<K>_]
   ```
   (8 places per image, source left, output right; with parts, use your own `--prefix` so parallel reviewers do not overwrite each other's sheets). For **every** `REVIEW` line, look at its place on the sheet (or a `scripts/zoom.py` crop when the sheet is not enough), then conclude:
   - "real difference": goes into (a);
   - "noise": write the concrete reason.
   `textdiff.py` ignores spaces, punctuation, single letters and Greek letters, so a space the build added ("(1)P" set "(1) P", "$k$ =1" set "k = 1") or a tab inside a symbol of the symbol list passes it. Also compare a whitespace-preserving token list of each source page in your range with the same page of `out.pdf` (a short script of your own); on TCVN 9386:2012 only this caught the spacing and symbol-list defects.
4. **Spacing and characters:**
   ```bash
   venv/bin/python qa/spacing.py out_f.docx
   ```
   ```bash
   venv/bin/python qa/charset.py out_f.docx
   ```
   Must print `glued: 0` and `suspects: 0`, apart from tokens listed under `gate_accept` in `standard.json` (check those on the page too). Anything left goes into (a); a look-alike letter the build replaced must be listed in (b).
5. **Equations:**
   ```bash
   venv/bin/python qa/eqsheet.py out.pdf [--pages A-B --prefix qa/eq<K>_]
   ```
   Open **every** image `qa/eq*.png` (with parts: your `qa/eq<K>_*.png`) and compare each equation: subscripts, exponents, fractions, roots, signs, equation numbers.
   Then run `qa/greek.py out.pdf`. Look at any difference with `qa/greekctx.py out_f.docx`.
6. **Tables:**
   - Run `qa/tabcmp.py out_f.docx` and `qa/tabwords.py out_f.docx`.
   - For each table reported as `src 0` (hand-typed `@GRID` tables), compare **every cell** by eye with the source table image. Pay special attention to:
     - empty cells;
     - +/− signs and "–";
     - merged cells;
     - subscripts in cells.
7. **Hand-check the usual trouble spots:**
   - normative references and the bibliography: every character of each document number (`*`, `/`, `-`, spaces);
   - the ends of sentences with inline math symbols;
   - notes and figure legends;
   - the foreword against the PDF;
   - the cover: every line not in the source goes into (b).
8. **Layout:** skim every page of `out.pdf` at low resolution (`scripts/pages.py`), looking for:
   - tables missing borders;
   - cropped figures;
   - stray blank pages;
   - equation numbers off their line.

   Layout issues go into their own section, not into (a).

## The `REVIEW_REPORT.md` report

Keep the `## (a)`, `## (b)`, `## (c)` headings exactly: `qa/gate.py 7` looks for them, and counts the numbered table rows under (a).

```
# Review report – <document number> – <date>
Review session: <model>, effort <level>. Files: out_f.docx (<modified time>), out.pdf.

## Summary
<totals; result of each automatic check>

## (a) Content deviations from the source
| # | Source page | Source | Word | Note |

## (b) Deliberate normalizations awaiting the user's approval
| # | Source page | Source | Word | Reason |

## (c) Suspected errors in the source (noted only, not fixed)

## Layout

## Conclusion for each REVIEW line of textdiff.py
<one short line per id: `r1a2b3c p23 noise: <reason>` or `r4d5e6f p41 real: see (a) row 3`>
```

Run `venv/bin/python qa/gate.py 7` (with `--part K` for a page range) to make sure the report has all 3 parts.

## Child mode (`--child`) and re-check (`--recheck`)

- **`--child`** (started by the Coordinator): do all the steps above. Do not ask the user. End with this report block for the Coordinator:
  ```text
  PHASE REPORT
  Phase: 7 – Independent review [part K, pages A-B] · Status: DONE | BLOCKED | CONTINUE
  Gate: qa/gate.py 7 [--part K] → <GATE line, number of (a) rows>
  (a): <count> · (b): <count> · (c): <count> · Layout: <count>
  Report: REVIEW_REPORT.md
  Lesson: <...> | none
  ```
  Status `CONTINUE`: after about 150 turns, stop at a clean point and add `## Continue here` to your report file (what is checked, what is left); the Coordinator starts a fresh reviewer for the rest. Keep the PHASE REPORT under about 30 lines; the findings are in the report file.
- **`--recheck`**: the Coordinator sends the list of places fixed since the last round.
  - Re-check **every page that holds a fix** in the new `out.pdf`, character by character over the whole page, not only the fixed spot (a fix round can break the text next to it), and rerun the automatic checks.
  - Update `REVIEW_REPORT.md` (or your part file, with `--part K`): mark each (a) row as fixed correctly or not, and add any new error you find.
  - Report again in the same format.

## When run directly (not as a child)

At the end, tell the user briefly:
- the number of items in (a), (b), (c);
- if (a) is not zero: go back to phase 5 to fix (convert-standard), then phase 6 for the `REVIEW` lines that changed (new rows in `qa/review_conclusions.tsv`), then re-review the pages that hold the fixes;
- if (a) is zero and the user approves (b) and (c): go on to phase 8 to file the result.
