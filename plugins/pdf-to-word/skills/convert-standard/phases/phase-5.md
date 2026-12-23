# Phase 5. Build and automatic checks — Sonnet, high

Part of the pdf-to-word workflow. Read [`../WORKFLOW.md`](../WORKFLOW.md) sections 1–3 first.
Also needed: `../reference/src-syntax.md`, `../reference/standard-json.md`; in `../reference/lessons.md` the TCVN 5574 lessons on layout options, patch scripts, lost spaces, dashes and Word's folder access.

```bash
venv/bin/python scripts/build.py out.docx && zsh scripts/finalize.sh out.docx out_f.docx out.pdf
```

On Windows: `bash scripts/finalize.sh …` in place of `zsh scripts/finalize.sh …`.

`finalize.sh` drives Word (AppleScript on macOS; on Windows COM, through `scripts/finalize_word.ps1`, in a hidden Word instance of its own):
1. open the file;
2. update the table of contents;
3. save the .docx;
4. export the PDF;
5. close the file.

On macOS, on the first run Word asks for access to the folder ("Grant File Access"): allow it. If Word does not finish within 300 s (`FINALIZE_TIMEOUT`), `finalize.sh` stops with exit code 2 and says why: almost always a dialog Word is waiting on (on Windows it ends the run's hidden Word instance). Answer or close it in Word, then run it again. `WORD_DIR=<folder>` makes Word work in a folder it can already write to. Each run uses its own temporary file name and takes a lock (`FINALIZE_LOCK`, one per user), so runs from several work folders or lanes take turns in Word instead of closing each other's document: a run that finds Word busy prints `waiting for …` and waits up to 1800 s (`FINALIZE_LOCK_WAIT`), then stops with exit code 3. In a lane (`lanes/<k>/`) Word works in the work folder, which it was granted in phase 0.

Run the full set of checks (`venv/bin/python qa/gate.py 5` runs them all except `tabwords.py`, `eqsheet.py` and `greek.py`). Each prints a count and its first problem lines; the full list is in `qa/out/<check>.txt`:

| Check | Command | Passes when |
|---|---|---|
| Spacing | `venv/bin/python qa/spacing.py out_f.docx` | `glued: 0`, or every line left checked by eye and listed under `gate_accept` `spacing` (for example a symbol times a variable, `R_bt b`). Lines with `[relation]`, `[paren]`, `[symbol]`, `[dash]` come from spacing rules: a relation sign without spaces, a word glued to "(" or ")", a word glued to a symbol or a prime, a dash glued to a word ("−theo"). Fix them in `src.txt` where the source image shows a space; a sweep for the same pattern (`scripts/sweep.py`) usually finds more |
| Characters | `venv/bin/python qa/charset.py out_f.docx` | `suspects: 0`, or every line left checked by eye and listed under `gate_accept` `charset` (as in phase 1) |
| Structure | `venv/bin/python qa/structure.py out_f.docx` | `differences 0` |
| Exponent order | gate 5 check `exponent 10^n order` (no separate command) | `left: 0`: no "2 $10⋅^{−6}$" (the text layer's order for "2⋅10^{−6}") is left in `ex/src.txt` or `ex/tables.json`. `extract.py` and `clean.py` repair it; a `@GRID` cell, a hand edit or a work folder made before need `venv/bin/python scripts/sweep.py '(\d+(?:,\d+)?) \$10⋅\^\{([^{}]*)\}\$' '$\1⋅10^{\2}$'` (dry run, check the hits on the page, then `--apply`) |
| List markers | `venv/bin/python qa/listmarks.py out_f.docx` | `differences: 0`: every list item of `src.txt` keeps its marker ("−" is not "–"); `textdiff.py` does not compare them |
| Unjoined lines | `venv/bin/python qa/wraps.py` | `unjoined: 0`, or each pair checked and listed under `gate_accept` `wraps` (as in phase 1) |
| Equations | `qa/eqsheet.py out.pdf`, `qa/greek.py out.pdf` | As in phase 2 |
| Tables | `qa/tabcmp.py out_f.docx`, `qa/tabwords.py out_f.docx` | As in phase 3 |
| Figures | `gate.py 5` | Every figure image present (phase 4) |
| Spacing against the source | `venv/bin/python qa/wsdiff.py out.pdf` | `spacing places: 0`: no place where only the spaces of `out.pdf` differ from the visible spaces of `src.pdf`; fix them (`no_space`, `src.txt`) or, checked on the page, list the printed `[key]` under `gate_accept` `spacing source` |
| Paragraph breaks | `venv/bin/python qa/paras.py out_f.docx` | `paragraph places: 0`: no source paragraph split in two in the docx (`SPLIT`: a line under a full justified line at the normal pitch starts a docx paragraph) and no two joined (`JOINED`: a line under a short line, under one that stops before the margin with a paragraph space, or after a blank line, goes on inside a docx paragraph). It cannot judge a break with no paragraph space under a nearly full line: the review still looks there. Fix `src.txt` (join the lines, or break the line) or, checked on the page, list the printed `[key]` under `gate_accept` `paragraphs` |
| Layout | `scripts/pages.py` or `scripts/side2.py` at low resolution to skim pages, `scripts/zoom.py` for a closer look at one place | All table borders present, equation numbers right-aligned, no cropped figure, no stray blank page |

Spaces the build adds pass `textdiff.py` (it ignores spaces) and `spacing.py` (it only finds glued words): `build.py` puts a space after ")", "," and "." before a letter and around a relation sign next to inline math. `wsdiff.py` catches them: it compares the words of both PDFs as printed, by character geometry (on TCVN 9386:2012 the build had spaced 664 "(1)P" the source prints glued; `wsdiff.py` lists such places with the key to accept or fix). Where the source prints a pattern glued, list it under `no_space` in `standard.json` (`../reference/standard-json.md`) and rebuild; do not patch `out.docx`.

After any change to a `SYM` line, and for every symbol wider than about 1.5 cm, measure the gap between the symbol and its description in `out.pdf`: the symbol column is 2 cm, a longer symbol runs into the description (`../reference/lessons.md`, TCVN 9386:2012).

Phase 5 may run `qa/textdiff.py out_f.docx` to fix obvious losses it can see, but the conclusions on `REVIEW` lines belong to phase 6.
