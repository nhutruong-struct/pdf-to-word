# HANDOFF – <document number>

Every session reads this file before working and updates it before ending. Keep it short: bulk data
lives in files (REVIEW conclusions in `qa/review_conclusions.tsv`, check output in `qa/out/`).
Workflow: WORKFLOW.md in the pdf-to-word plugin (sections 1–3, then `phases/phase-<N>.md`).

## Source counts (recorded in phase 0)
- Pages:
- First body page:
- Numbered equations:
- Tables (not counting continuations):
- Figures:

## Status
| Phase | Work | Model / effort | Status | Date |
|---|---|---|---|---|
| 0 | Prepare | Sonnet / medium | | |
| 1 | Extraction, structure, spacing, characters | Sonnet / high | | |
| 2 | Equations | Opus / high | | |
| 3 | Tables | Opus / high | | |
| 4 | Figures | Sonnet / high | | |
| 5 | Build, automatic checks, layout | Sonnet / high | | |
| 6 | Conclude every REVIEW line (`qa/review_conclusions.tsv`) | Opus / high | | |
| 7 | Independent review (new session) | Opus / high | | |
| 8 | Deliver, file | Sonnet / low | | |

Long standards: one row per lane and phase of phases 2, 3, 4, 6 (each lane's own `lanes/<k>/HANDOFF.md` has the details, `lanes.py join` copies them under `## Lane notes`), e.g. `2 (lane 1, pages 7–66)`, and one per review part.
The Status cell holds the gate result and one line of MANUAL conclusions, e.g. `GATE 2: PASS; 214 equation images compared`.

## Continue here
A phase that stops before it is done (about 150 turns, or the brief says so) writes here: what is done,
what is left, the page reached and the exact next step. The next session starts from this; clear it when the phase is done.

## (a) Content deviations from the source

## (b) Deliberate normalizations awaiting the user's approval

## (c) Suspected errors in the source (noted only)

## Run decisions

## Lessons for the plugin

## Usage
Turns and tokens of each session or agent (`venv/bin/python qa/usage.py --handoff`).
