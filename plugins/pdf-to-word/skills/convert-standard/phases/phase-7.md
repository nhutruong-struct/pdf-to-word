# Phase 7. Independent review — Opus 5.5, high, new session

Part of the pdf-to-word workflow. Read [`../WORKFLOW.md`](../WORKFLOW.md) sections 1–3 first.

Open a new session in the work folder and run `/pdf-to-word:review-standard`. The steps are in that skill.

The review session:
- **does not read** the history of earlier sessions;
- uses only `src.pdf`, `out_f.docx`, `out.pdf` and `HANDOFF.md`;
- reruns every automatic check, then looks by eye at:
  - **every** `REVIEW` line (with `qa/reviewsheet.py` sheets, as in phase 6);
  - **every** equation;
  - **every** `@GRID` table;
  - empty cells;
  - document numbers in the normative references;
  - the ends of sentences with inline symbols;
- **never edits the files**. It only writes `REVIEW_REPORT.md` with parts (a)(b)(c), each finding with its page and exact place.

**Long standards** (over about 80 pages): 2 or 3 reviewers run at the same time, each on a page range (`review-standard --pages A-B --part k`). Each writes `REVIEW_REPORT.part<k>.md` with the same headings and passes `qa/gate.py 7 --part k`. Then:

```bash
venv/bin/python qa/review_merge.py
```

merges the parts into `REVIEW_REPORT.md` (rows of (a), (b), (c) renumbered, nothing dropped), and `qa/gate.py 7` checks the merged report. A re-check updates the part file, then the merge runs again.

If part (a) has findings: go back to phase 5 to fix them, then re-review every page that holds a fix, character by character over the whole page, not only the fixed spot.
