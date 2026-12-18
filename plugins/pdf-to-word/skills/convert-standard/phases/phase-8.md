# Phase 8. Deliver and file

Part of the pdf-to-word workflow. Read [`../WORKFLOW.md`](../WORKFLOW.md) sections 1–3 first.
Also needed: the library layout in `../reference/running.md`; afterwards `../reference/feedback.md`.

After the user approves parts (b) and (c) (in a Coordinator run: after the `## Run decisions` policy has been applied):
1. Copy `src.pdf` to `01. ORIGINAL/<file_stem> (original).pdf` in the library (`../reference/running.md`).
2. Copy `out_f.docx` and `out.pdf` to `02. FORMATTED/<file_stem> (formatted).docx/.pdf`.
3. Run `zip -d "<file>.docx" '*/'`, because OneDrive/SharePoint may reject a .docx whose zip still has directory entries.
4. Keep the work folder (especially `ex/` and `standard.json`) to fix and rebuild later.
