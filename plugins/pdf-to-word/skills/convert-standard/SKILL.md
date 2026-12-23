---
name: convert-standard
description: Convert a technical standard (TCVN, TCXDVN, QCVN…) from a text-layer PDF into a clean Word .docx with real equations, real tables, cover, header and TOC, plus a PDF exported from Word, while keeping every word, symbol, formula and number verbatim. Runs phases 0–6 (0 prepare, 1 extraction, 2 equations, 3 tables, 4 figures, 5 build and checks, 6 REVIEW lines) and 8 of the workflow, one phase per session, via a work folder and HANDOFF.md; with --phase N [--pages A-B] (or as a phase agent) it runs exactly one phase, or one lane (page-range part) of it, for coordinate-standard. Use when the user asks to convert, rewrite or reformat a standard PDF into Word, or to continue such a conversion.
argument-hint: "<file.pdf | work folder> [--phase N] [--pages A-B]"
---

# Convert a standard from PDF to Word

The workflow is in `WORKFLOW.md`, next to this skill. **Before doing anything, read WORKFLOW.md sections 1–3** (phases, verbatim rules, working within the context budget) **and the current phase's file `phases/phase-<N>.md`**. Open a file in `reference/` (`src.txt` syntax, `standard.json`, lessons) only when the phase file points to it.

The tools are in `tools/`, next to this skill:
- `tools/setup.sh`
- `tools/scripts/`
- `tools/qa/`
- `tools/templates/`

Talk to the user in their language (the source standards are usually Vietnamese).

## Rules that must never be broken

- The format may change; **wording, equations, tables, symbols and numbers must stay exactly as in the source**.
- Do not add, drop or change a single character, even where the source looks wrong.
  - Empty cells stay empty.
  - Inconsistent spelling stays too.
- Every normalization (font error, inconsistent symbol, added punctuation, a cover line you created) goes into part **(b)** of `HANDOFF.md` for the user to approve. Never change anything silently.
- Suspected errors in the source go into part **(c)**, unfixed.
- Never trust text extracted from the PDF for math symbols. Always look at the source page image.
- Every `REVIEW` line from `qa/textdiff.py` must be checked by hand on the PDF. Never dismiss one because it "looks like noise".

## Working within the context budget

(WORKFLOW.md section 3.)
- Look at crops, not pages: `scripts/zoom.py`, `qa/eqsheet.py`, `qa/reviewsheet.py`. Open a whole page only when a crop is not enough.
- Check output is in `qa/out/`; read it with `grep` or a line range, never whole. Pipe other long output through `tail` or `grep`.
- Repeated fixes go through `scripts/sweep.py` (dry run, then `--apply --select`), not one hand edit after another.
- After about 150 turns, stop at a clean point and write `## Continue here` in `HANDOFF.md`; a new session continues from there.

## Steps

1. **Find the work folder and the phase.**
   - The argument is a PDF with no work folder yet: this is phase 0. Propose a work folder next to the PDF named `<file name> - work`, and ask the user if they have not said.
   - The argument is a work folder, or the current folder has `HANDOFF.md`: read `HANDOFF.md` and take the first unfinished phase. A work folder from plugin 2.7 or earlier numbers its phases 0, 1, 2, 3a, 3b, 4a, 4b, 5, 6: read them as 0, 1, 2, 3, 4, 5, 6, 7, 8 (the `Work` column of its status table says which is which).
2. **Say which model and effort to use for that phase**, per the table in section 1 of WORKFLOW.md:
   - phase 0: Sonnet / medium;
   - phases 1, 4 (figures) and 5 (build, automatic checks): Sonnet / high;
   - phases 2 (equations), 3 (tables) and 6 (`REVIEW` lines): Opus / high;
   - phase 8: Sonnet / low.

   If the session runs something else, suggest switching in one sentence, then continue with whatever the user chooses. On other agents, use the equivalent tier (strongest reasoning model for phases 2, 3 and 6).
3. **Phase 0:** run:
   ```bash
   zsh "<skill folder>/tools/setup.sh" "<file.pdf>" "<work folder>"
   ```
   On Windows run the `.sh` scripts with `bash` (Git Bash, the shell Claude Code uses there) in place of `zsh`; everything else is the same.
   Then follow `phases/phase-0.md`:
   - fill in `standard.json` (foreword copied verbatim from the PDF);
   - write the source's page, equation, table and figure counts into `HANDOFF.md`.
4. **Phases 1–6:** follow `phases/phase-<N>.md` for that phase exactly.
   - Run every command inside the work folder, with `venv/bin/python`.
   - Move on only when this phase's **gate** passes (`qa/gate.py 1`, `2`, `3`, `4`, `5`, `6`).
   - Phase 1 already runs `spacing.py` and `charset.py` on `out.docx`: fix glued words and look-alike letters there (look-alike letters are a part (b) normalization), not in phase 5.
   - Phase 6: write one row per `REVIEW` line in `qa/review_conclusions.tsv` (id, page, verdict, reason), from the `qa/reviewsheet.py` sheets, as `phases/phase-6.md` shows.
5. **End of each phase:**
   - update `HANDOFF.md`: status (gate result and one line of MANUAL conclusions), `## Continue here` if the phase is not finished, parts (a)(b)(c). Keep it short; bulk data stays in `qa/`;
   - tell the user the next phase and the model and effort to use;
   - recommend a **new session** for it.

   Phases 0+1 and 2+3+4 may share a session for a short standard (under 40 pages). For a long one (over about 80 pages), run phases 2, 3 and 4 in sessions of about 60 pages each, and phase 6 in sessions of about 100 `REVIEW` lines each (WORKFLOW.md section 1).
6. **After phase 6:** do not review your own work. Tell the user to open a new session with Opus / high and run `/pdf-to-word:review-standard <work folder>` (on Codex: the `review-standard` skill in a new session).
7. **Phase 8** (only after the user has approved the review report, or, in a Coordinator run, after the review is clean and the `## Run decisions` policy has been applied): copy the files into the standards library as in `phases/phase-8.md`, then run `zip -d '<file>.docx' '*/'`.
   - Never overwrite an existing file without asking.
   - Back up the old file before replacing it.
8. **After phase 8:** offer the user to feed this conversion's lessons back into the plugin (pull request or issue), as `reference/feedback.md` says. Keep `HANDOFF.md` → `## Lessons for the plugin` up to date in every phase so the list is ready.

## Child mode (`--phase N`)

When the Coordinator starts you with `--phase N` (or the brief says "child mode"):
- Do **exactly phase N** (`0`, `1`, `2`, `3`, `4`, `5`, `6`, `8`), and edit only the files the brief gives you. Do not move to another phase.
- **`Lane: k`** in the brief (a lane of a long standard): the work folder is the lane folder `lanes/<k>/` and holds only your part; work there exactly as in a work folder and touch nothing outside it (other agents work in the other lanes at the same time). Your gate is `qa/gate.py N` in the lane folder.
- **`Pages: A-B`** in the brief (a chunk of a long standard in one folder): work only on the equations, tables or figures on those source pages and leave the rest as it is; your gate is `qa/gate.py N --pages A-B`. If the brief says you are the last chunk, `qa/gate.py N` without `--pages` must pass too; fix what it lists, even on earlier pages.
- Do not ask the user anything: the run is unattended and nobody may be at the screen. Record content decisions in `HANDOFF.md` parts (b)/(c) and mention them in the report; what you cannot settle is `BLOCKED`.
- Before reporting done:
  - run `venv/bin/python qa/gate.py N` (with `--pages A-B` for a chunk) until it prints `GATE N: PASS`;
  - check every `MANUAL` line by eye and write the conclusion in `HANDOFF.md`.
- A step that fails twice: stop and report `BLOCKED`.
- After about 150 turns, or when the brief's work is too much for one agent: stop at a clean point, write `## Continue here` in `HANDOFF.md` (done, left, page reached, next step) and report `Status: CONTINUE`. The Coordinator starts a fresh agent from there.
- End with this report block, sent to the Coordinator if the brief has `Report to`:

```text
PHASE REPORT
Phase: <N> – <work> [pages A-B] · Status: DONE | BLOCKED | CONTINUE
Gate: qa/gate.py <N> → <GATE line and the FAIL/MANUAL/ACCEPTED lines>
Manual checks: <each MANUAL line: what was checked, result, in one line>
Changed: <files edited>
New (b): <new normalizations awaiting approval, or none> · New (c): <new suspected source errors, or none>
Open: <remaining work / reason for BLOCKED>
Lesson: <...> | none
```

Keep the report under about 30 lines: counts and conclusions, not lists. Details go in files (`HANDOFF.md`, `qa/review_conclusions.tsv`, `qa/out/`) and the report names them.

When the Coordinator sends defects back: fix exactly those, rerun the gate, and report again in the same format.

## Editing a .docx that was already delivered

If the user has edited the .docx by hand, **do not rebuild over it**: their edits would be lost. Instead:
- edit exactly the right place in `word/document.xml`, leaving the rest of the file untouched;
- compare the paragraph before and after to be sure only that place changed;
- export the PDF again with Word;
- update `ex/src.txt` too, so the next build gives the same result.
