# Code review log

What each code review of the tools covered, so the next one starts where the last stopped instead of reading everything again.

## How to use it

Before a review:

1. Take the **Reviewed up to** commit of the latest entry below and list what changed since:

   ```bash
   git diff --stat <commit>..develop -- plugins/pdf-to-word/skills/convert-standard/tools tools tests
   ```

2. Review the changed files in full and the rest only where a change touches it. Do not repeat the cleanups an entry lists as done.
3. Re-check each open finding: still there, fixed, or no longer true. Line numbers move; find each by the function or the code it quotes.

After a review, add an entry at the top: the commit reviewed, the area, what was cleaned and fixed (with the branch), the findings still open, what the check did not cover, and how the output was compared. Move a finding that was fixed out of the open list.

## 2026-12-22: full review of the tools

- **Reviewed up to:** `bd43e5f` on `develop` (release 3.0.0). Every file was read in full.
- **Area:** `plugins/pdf-to-word/skills/convert-standard/tools/` (`scripts/`, `qa/`, `setup.sh`), `tools/validate.py`, `tests/lanes/`.
- **Branch:** `nhutruong/code-cleanup-a2bdf1`.
- **Compared how:** every tool that runs without Word was run before and after, on a copy of a TCVN 5575:2024 work folder (whole document, 4 lanes split and joined) and on the `tests/lanes/` fixture. Text output was compared line by line and the .docx files by XML part. Nothing differed except the fixes below.

### Done (do not redo)

- Unused imports, functions and variables removed (`para_shade`, `figure_png`, `set_cell_valign` and others).
- Dead branches, always-false flags (`WPJ`, `if False`, `and False`) and no-op statements removed.
- Every text `open()` names `encoding="utf-8"`.
- `qa/tabcmp.py` and `qa/tabwords.py` read the source tables in one pass, table keys included.
- `qa/tabwords.py` has a docstring; `qa/review_merge.py` names gate 7.
- Fixed: `scripts/extract.py` lists the text the page analysis left out; `qa/greekctx.py` reads the pages and lane part `qa/greek.py` counts; `qa/gate.py` 2–6 no longer crash when `ex/` and `standard.json` are absent.
- Fixed later, on branch `nhutruong/agitated-lalande-2747f5`: `scripts/build.py` prints a list marker as `src.txt` has it (a `−` or `-` marker became `–`; the 5575 page prints the Symbol-font minus) and no longer turns `_{a b}` into `_{a,b}`; gate 5 checks list markers with `qa/listmarks.py`. Built from the same 5575 folder, `word/document.xml` differs only in the 278 markers.
- Fixed later, on branch `nhutruong/loving-antonelli-e0d268`: `qa/gate.py` starts every check with `PYTHONUTF8=1` and decodes its output as UTF-8 (and writes UTF-8 itself), so it runs on Windows without `PYTHONUTF8=1`; before, charset and unjoined lines showed FAIL with an empty detail (`UnicodeEncodeError`). `gate.py` was the only tool that starts a Python child. The "2 $10⋅^{−6}$" repair (it moved a sign and dropped a space at build time, unreported) moved from `scripts/build.py` `fix_subs` to a shared `scripts/subfix.py`, called by `extract.py` for table cells (`tables.json`) and by `clean.py` for paragraphs (`src.txt`); gate 5 has a check `exponent 10^n order` that fails on the old form left in `src.txt` or `tables.json` (a `@GRID` cell, a hand edit, a work folder made before: `sweep.py` repairs it), and the build only warns.

### Open findings

Most serious first. Numbers 1 and 2 were fixed (see Done).

3. `scripts/conv.py`, `analyse`: hidden text and chart labels are dropped. `extract.py` now prints them, but nothing carries them into part (b). Fix: note them in `HANDOFF.md`, or have gate 1 warn about them.
4. `scripts/conv.py`, `add_runs`: run alone, conv.py stops with `ValueError: All strings must be XML compatible` on a control character in the source text (TCVN 5575:2024, pages 1–30). Fix: strip C0 control characters except tab and list what was removed.
5. `scripts/conv.py`, header and `main`: stand-alone conv.py writes "TCVN 2737:2023" into every header and the title (on the roadmap). Fix: take `code` and `title` from `stdcfg.load()`.
6. `qa/structure.py`: the header and footer bands are a fixed 50 pt (`l["bbox"][1] < 50`) instead of `header_y` / `footer_y`. Fix: use `stdcfg.in_header_footer`.
7. `qa/eqsheet.py`: a display equation must end right of x = 500 pt (`r.x1 <= 500`), an A4 assumption. Fix: take the edge from the page width or the text block.
8. `scripts/extract.py`, image crops: always 300 dpi whatever `el.dpi` says (the old `300 if el.dpi < 300 else 300`). If `max(el.dpi, 300)` was meant, ask the owner.
9. Duplicated helpers: `nfc()` in `qa/charset.py`, `qa/spacing.py`, `qa/structure.py`; `prose()` in `qa/textdiff.py`, `qa/wsdiff.py`; `toks()` in `qa/textdiff.py`, `qa/reviewsheet.py`; the Symbol-font map in `qa/greek.py` (`SYM`) and `qa/wsdiff.py` (`SYMBOL`); the "Bảng" caption scan in `qa/tabcmp.py`, `qa/tabwords.py`; the `_{a}_{b}` merge in `scripts/clean.py` and `scripts/build.py`. A fix in one copy is easily missed in the other.
10. Minor: unread `rc` values in `qa/gate.py`; unread `prev_kind`, `last_par` in `conv.py` `flush` and `a0`, `b1` in `build.py` `apply_landscape`; `setup.sh` copies a `__pycache__` folder into the work folder when one exists; `conv.py` turns any `find_tables` error into a printed line rather than stopping.
11. `scripts/build.py`, `GLUE_SPLIT`: splits glued words ("Khôngđược" → "Không được") at build time, silently. The rule is allowed (`WORKFLOW.md` section 2, part (b) in `reference/outputs.md`), but the build prints no list of the splits it made, so part (b) depends on the agent noticing; the built-in list is from TCVN 2737 (on the roadmap). Fix: print each split applied, or move the list to `standard.json` `glue_split` only. Not changed.

### Not covered

`scripts/finalize.sh` and `finalize_word.ps1` (they start Word), `setup.sh` (syntax check only), `tests/lanes/run.sh` (needs zsh, Word on macOS and `finalize.sh`), `merge_figs.py` with a `merge_figs` setting, and `conv.py` after its crash on pages 1–30 (finding 4).
