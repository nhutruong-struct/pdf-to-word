# Workflow: converting a standard from PDF to Word (editorial copy)

Distilled from real conversions, starting with **TCVN 2737:2023** and **TCVN 5574:2018** (`reference/lessons.md` has the lessons of each).

**Input:** a standard as a PDF with a text layer (a PDF exported from Word, not a scan).

**Output:**
- one clean .docx:
  - equations are real Word equations (OMML), not pictures;
  - tables are real Word tables with all borders;
  - figures are cropped from the source PDF at high resolution;
  - cover, header/footer and an automatic table of contents;
- one .pdf exported from that same Word file;
- a review report.

> **Rule number 1:** the format may change, but **wording, equations, tables, symbols and numbers must stay exactly as in the source**. A wrong standard is dangerous.
> So the workflow has two equally heavy halves: **building the file** and **checking it against the source**. The check must be done by a **different agent session**, never the one that built the file.

**What to read.** This file holds the rules every phase shares (sections 1–3). Each phase has its own file in `phases/`; the syntax, settings, lessons and the rest are in `reference/` (section 4). A phase agent reads this file and its own phase file, and opens a reference file only when its phase file points to it.

---

## 1. Phases at a glance

| Phase | Work | Model | Effort | Output | Gate (must pass before the next phase) |
|---|---|---|---|---|---|
| 0 | Prepare the work folder, fill `standard.json` | Sonnet | medium | work folder, `standard.json`, `HANDOFF.md` | `setup.sh` finished, Word present, PDF has a text layer |
| 1 | Extract, clean, fix the structure of `src.txt` | Sonnet | high | `ex/src.txt` with the right structure | `structure.py`: `differences 0` for both clause numbers and Table/Figure captions. `spacing.py` and `charset.py` on `out.docx`, `wraps.py` on `src.txt`: nothing left, or each item checked and accepted |
| 2 | Equations: `eqs.txt` and inline symbols | **Opus** | high | `ex/eqs.txt` | Equation count matches. `eqsheet.py`: every equation matches the source image. `greek.py` matches |
| 3 | Tables | **Opus** | high | `@TABLE` / `@GRID` in `src.txt`, `table_fix` | `tabcmp.py` all tables `OK`, `@GRID` tables compared by eye. Empty cells stay empty |
| 4 | Figures | Sonnet | high | `@FIG` in `src.txt`, `merge_figs`, `scale=` | Every figure image present, every figure compared with the source page |
| 5 | Build, run every automatic check, fix, layout | Sonnet | high | `out_f.docx`, `out.pdf` | All automatic checks pass. Layout checked side by side |
| 6 | Conclude every `textdiff.py` `REVIEW` line against the source page image | **Opus** | high | `qa/review_conclusions.tsv` | Every `REVIEW` line has a row, by its id, in `qa/review_conclusions.tsv` |
| 7 | **Independent review** (new session) | **Opus** | high | `REVIEW_REPORT.md` (3 parts) | Part (a) is empty. Parts (b), (c) approved by the user |
| 8 | Deliver and file | Sonnet | low | files in the standards library | User confirms |

Phases are numbered 0 to 8. A work folder from plugin 2.7 or earlier numbers its phases 0, 1, 2, 3a, 3b, 4a, 4b, 5, 6: read them as 0, 1, 2, 3, 4, 5, 6, 7, 8 (the `Work` column of its status table says which is which).

Notes on model and effort:
- Opus and Sonnet mean the current model of each family, as the `opus` and `sonnet` aliases of the plugin's agents resolve it.
- **Never lower the model or the effort in phases 2, 3, 6, 7.** One wrong subscript or sign costs far more than the extra reasoning.
- **Why tables and figures, and build and `REVIEW` lines, are separate phases.** Each goes to the model that fits it. Tables (3) need every number and sign read from the image (Opus); figures (4) are mechanical cropping and merging (Sonnet). Phase 5 builds and fixes what the scripts find (Sonnet); phase 6 judges each `REVIEW` line against the page image (Opus). On TCVN 5574 a single Sonnet phase for build and `REVIEW` lines passed its gate while the review still found 33 content deviations among the 356 `REVIEW` lines it had judged.
- Use xhigh/max effort only for an especially tangled equation page or table, not for a whole session.
- **Do not use Haiku** (or any small model) for this workflow.
- Switch the model in the app's model picker (or `/model` in the CLI) before starting a phase.
- **Other agents (Codex and others):** use your strongest reasoning model at high effort for phases 2, 3, 6 and 7, and a solid mid-tier model for the rest.

Splitting into sessions:
- **One new session (or agent) per phase.** Sessions are linked through the work folder and `HANDOFF.md`; a later session does not need the history of an earlier one.
  - A very long session (hundreds of turns) is expensive: every turn re-reads the whole context, and it tends to lose details to summarization. Section 3 says when to hand over.
- A short standard (under 40 pages) may combine phases 0+1 in one session and phases 2, 3 and 4 in another.
- **A long standard (over about 80 pages) is cut into lanes**, so no session holds 170 pages of equations, tables or `REVIEW` lines at once, and the parts run side by side instead of one after another:
  - after phase 1, `scripts/lanes.py split` cuts the work folder into lanes of about 60 source pages (at clause or appendix headings), each a folder `lanes/<k>/` with its part of `ex/src.txt`, `ex/eqs.txt` and `ex/tables.json` and its own `HANDOFF.md`. In a lane, phases 2 → 3 → 4 run one after another, exactly as in a work folder; the lanes run at the same time (at most `max_lanes`, default 3). Every check reads only the lane's part of `src.pdf`, so the lane's gates are run without `--pages`. `lanes.py join` puts the lanes back together, and phase 5 runs on the whole document;
  - phase 6 is cut into lanes again, by about 100 `REVIEW` lines each, and joined before the last gates 5 and 6 of the whole document;
  - lanes spend about the same tokens in a shorter time: several Opus agents at once reach a plan's rate limit sooner (lower `max_lanes` then). `reference/running.md` and the coordinate-standard skill (section 2.1) give the commands;
  - without lanes, a phase can still be cut by pages in one folder, the chunks one after another: each runs its gate with `--pages A-B`, the last one also without it;
  - phase 7 runs 2 or 3 reviewers **at the same time**, one per page range (they only read), each writing `REVIEW_REPORT.part<k>.md`; `qa/review_merge.py` merges them into `REVIEW_REPORT.md`.
- **Phase 7 is always its own session.** On TCVN 2737 it was the separate review session that caught errors the building session had missed.

Recommended in Claude Code: one **Coordinator** session (`/pdf-to-word:coordinate-standard "<file.pdf>"`, Sonnet, medium) runs every phase as a background agent and checks every gate itself; see `reference/running.md`. Each phase can also be run by hand with `/pdf-to-word:convert-standard "<work folder>"`.

### Automatic gate: `qa/gate.py`

```bash
venv/bin/python qa/gate.py <phase> [--pages A-B] [--part K] [--all]
```

- `<phase>` is `0` to `7` (phase 8, filing, has no gate). The ids of plugin 2.7 and earlier, `3a`, `3b`, `4a`, `4b`, are still read as `3`, `4`, `5`, `6`, and `5 --part K` as `7 --part K`, with a note; the old combined `3` and `4` are gone (`3` and `4` are now tables and figures).
- In a lane folder (`lane.json`) the gate checks the lane's part of the source against the lane's output; phases 2 to 6 run there, the others only in the work folder.
- `--pages A-B` (phases 2, 3, 4, 6) checks only what lies on source pages A to B: the chunk's equation numbers appear in order in the output, its `@EQ` keys are in `eqs.txt`, its tables match, its figure images exist, its `REVIEW` lines are concluded. The last chunk also runs the gate without `--pages`.
- `--part K` (phase 7) checks one reviewer's `REVIEW_REPORT.part<K>.md`.

Each output line reads `CHECK <name>: PASS | FAIL | MANUAL | ACCEPTED`; the last line is `GATE <n>: PASS | FAIL`.
- A check shows at most 6 lines of detail. The full output is in `qa/out/gate-<phase>.txt`, and each check script writes its own to `qa/out/<check>.txt` (`textdiff`, `tabcmp`, `spacing`, `charset`). `--all` prints everything.
- **MANUAL** does not fail the gate, but must be checked by eye, with the conclusion written in `HANDOFF.md`. Examples: equation images, `@GRID` tables, empty cells, figures, layout.
- Each `REVIEW` line of `textdiff.py` ends with an id such as `[r1a2b3c]`. Gate 6 fails until every id has a row in `qa/review_conclusions.tsv` (`phases/phase-6.md`).
- **ACCEPTED** is an exception already checked by eye and declared with its reason under `gate_accept` in `standard.json`.
  - Examples from TCVN 2737: Table 4 repeats its header row on every page; Table F.10 has the exponent 10⁵ read as "105".
- Equations are counted automatically in both the source and the output; no hand counting.
- Gates 5 and 6 also compare the spaces of `out.pdf` with the visible spaces of `src.pdf` (`qa/wsdiff.py`: words as printed, punctuation kept, Symbol-font letters read as Greek). Each place where only the spaces differ (a space the build added, as in "(1) P" for "(1)P", or lost) fails the check until it is fixed (`no_space` in `standard.json`, `src.txt`) or, checked on the page, accepted under `gate_accept` → `"spacing source"` by the key the line prints.
- Gates 5 and 6 also compare the paragraph breaks of `out_f.docx` with the line geometry of `src.pdf` (`qa/paras.py`): a source paragraph split in two (TCVN 1651-2:2018) or two paragraphs joined (TCVN 4453:1995) passes `textdiff.py`, which ignores breaks. Each place fails the check until `src.txt` is fixed or, checked on the page, it is accepted under `gate_accept` → `"paragraphs"` by its key.

---

## 2. Verbatim rules (every phase)

1. **Add nothing, drop nothing, change nothing**: letters, symbols, marks (`*`, `–`, `;`), upper/lower case, **even where the source looks wrong**.
   - Example: the `*` in "СНиП 2.01.07-85*" is part of the document number and must stay.
2. **Empty cells in a source table stay empty.** Do not fill in "–" or anything else.
3. **The source's spelling stays**, inconsistencies included. Example: TCVN 2737 writes both "lô gia" and "lôgia".
   - The only allowed fix is splitting words glued together by extraction, e.g. "giátrị" into "giá trị".
4. **Suspected errors in the source** (e.g. "L = 3" repeated twice in Table G.1 item 2a of TCVN 2737) only go into part (c) of the report. **Never fix them yourself.**
5. **Obvious errors in the source** may be proposed for correction, but must go into part (b) for the user to approve. **Never change anything silently.**
   - Font errors, e.g. Cyrillic "т" typed for "m", or "∈" typed for "ε".
   - Inconsistent symbols, e.g. W_K in the text but W_k in the equation.
   - Missing punctuation.
   - Anything added: a cover line you created, punctuation you added.
6. **When the PDF's text layer differs from what is visible**, follow **what is visible on the page**, and record it in (b) for the user to approve.
   - Example: the caption of Figure C.1 in TCVN 2737 has "z0" in the text layer, but the page shows "Z0 = Z1".
   - Example: Cyrillic "т" looks exactly like "m".
7. **Where bold/italic runs meet, or where an equation sits inside a sentence**, check the spaces on both sides.
8. **The report** (end of phase 6 and phase 7) always has 3 separate parts:
   - **(a)** content deviations from the source: must be zero, or each one listed with its page;
   - **(b)** deliberate normalizations, waiting for the user's approval;
   - **(c)** suspected errors in the source itself, noted only.

---

## 3. Working within the context budget (every phase)

Every turn of a session re-reads its whole context, so what enters the context is paid for again on every later turn. On TCVN 5574 a phase averaged 200–240k tokens of context per turn, mostly page images and long script output. These rules keep the check as strict and the context small.

1. **Look at crops, not pages.** To compare a place, crop it: `scripts/zoom.py` for one region of both PDFs, `qa/eqsheet.py` for equations, `qa/reviewsheet.py` for `REVIEW` lines and review findings (8 places per image, source left, output right). Open a whole page (`scripts/side2.py`, `scripts/pages.py`) only when a crop is not enough: the layout check, a figure, a table's borders. Never open the same page image twice; note what you saw.
2. **Script output goes to files.** `qa/gate.py` and the heavy checks print counts and the first problem lines; the full output is in `qa/out/` (section 1). Read it with `grep` or a line range (`sed -n '40,80p' qa/out/textdiff.txt`), never whole. Run other commands quietly too: pipe long output through `tail`, `grep` or `head`.
3. **Repeated fixes are sweeps.** When the same defect repeats (a lost space before "(", a look-alike letter), use `scripts/sweep.py PATTERN REPLACEMENT`: a dry run lists every hit with context and a number, `--apply --select 1,3-5` writes only the hits that are real. Check the hits against the page as for a hand edit; the verbatim rules (section 2) still apply: a change other than restoring what the page shows goes into part (b).
4. **Hand over before the session gets long.** After about **150 turns** (tool calls), or when earlier work has been summarized away, stop at a clean point: write the state into `HANDOFF.md` under `## Continue here` (what is done, what is left, the exact next step, the page reached) and end with the report status `CONTINUE`. A fresh session or agent picks it up from `HANDOFF.md`; it costs a fraction of carrying the whole history.
5. **In a lane** (a folder `lanes/<k>/` with a `lane.json`, section 1) work only in that folder: its `ex/`, `standard.json`, `HANDOFF.md` and `qa/`. The work folder and the other lanes belong to other agents working at the same time. Build, finalize and run the gates in the lane as in a work folder; `finalize.sh` waits while another lane has Word busy. Keep your own helper scripts and scratch files in the folder's `qa/scratch/` (in a lane, the lane's), never in a session scratchpad: the agents of a run share it, and on TCVN 5575:2024 one lane overwrote another lane's helper script there.
6. **Keep `HANDOFF.md` short.** It holds the status, the source counts, `## Continue here`, parts (a)(b)(c), `## Run decisions`, `## Lessons for the plugin` and `## Usage`. Bulk data lives in files: `REVIEW` conclusions in `qa/review_conclusions.tsv`, check output in `qa/out/`, MANUAL conclusions as one line each.

---

## 4. Where the rest is

| File | Content | Read by |
|---|---|---|
| `phases/phase-0.md` | Prepare: `setup.sh`, `standard.json`, source counts | phase 0 |
| `phases/phase-1.md` | Extraction, structure, glued words, look-alike letters | phase 1 |
| `phases/phase-2.md` | Equations | phase 2 |
| `phases/phase-3.md` | Tables | phase 3 |
| `phases/phase-4.md` | Figures | phase 4 |
| `phases/phase-5.md` | Build, `finalize.sh`, automatic checks, layout | phase 5 |
| `phases/phase-6.md` | Concluding every `REVIEW` line | phase 6 |
| `phases/phase-7.md` | Independent review (with the `review-standard` skill) | phase 7 |
| `phases/phase-8.md` | Deliver and file | phase 8 |
| `reference/src-syntax.md` | `ex/src.txt` syntax: headings, `@EQ`, `@TABLE`, `@GRID`, `@FIG`… | phases 1–6 |
| `reference/standard-json.md` | `standard.json` keys, `gate_accept` | phases 0, 1, 3–6 |
| `reference/lessons.md` | Lessons from real conversions (TCVN 2737, 5574, 10304, 9386, 5575) | the phase files point to the relevant ones |
| `reference/running.md` | Machine setup, work folder and library layout, the Coordinator | the user, the Coordinator |
| `reference/outputs.md` | Work folder layout, `REVIEW_REPORT.md` parts, library filing | the user, phase 8 |
| `reference/troubleshooting.md` | Word access prompts, stopped runs, `setup.sh` warnings, old work folders | the user, the Coordinator |
| `reference/feedback.md` | Feeding lessons back into the plugin after a conversion | the Coordinator, phase 8 |
