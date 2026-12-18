# Phase 4. Figures — Sonnet 5.5, high

Part of the pdf-to-word workflow. Read [`../WORKFLOW.md`](../WORKFLOW.md) sections 1–3 first.
Also needed: `../reference/src-syntax.md` (`@FIG`), `../reference/standard-json.md` (`merge_figs`).

- **Figures:** `@FIG key` where the figure goes; `@FIG key scale=0.9` shrinks one that would leave half a page empty.
- A figure the PDF splits into several pieces is declared under `merge_figs` in `standard.json`, then run:
  ```bash
  venv/bin/python scripts/merge_figs.py
  ```
- Text inside a figure is part of the cropped image; legends (`LEGH`/`LEG`) and notes below it stay text.

Gate (after rebuilding as in phase 2): `venv/bin/python qa/gate.py 4`. Every `@FIG` key has its image in `ex/img/`; the figure count equals the count recorded in phase 0 (in a lane: the figures on its pages; `ex/img/` is shared by the lanes, and every key carries its page, so lanes never write the same image); compare every figure with the source page side by side (`scripts/zoom.py` on the figure's area; `scripts/side2.py` at low resolution when the whole page is needed): no piece missing, nothing cropped short. The table numbers are checked again automatically, so a figure edit that breaks a table is caught.
