# Feeding lessons back into the plugin

Part of the pdf-to-word workflow. Read [`../WORKFLOW.md`](../WORKFLOW.md) sections 1–3 first.

Every conversion trips over something: a layout the tools do not handle, a check that misfires, a step that fails twice. Once the Word file is done, those trips are what makes the plugin better for the next document. Collect them during the run and, at the end, offer the user to send them to the plugin repository (`nhutruong-struct/pdf-to-word`).

**During the run**, keep `HANDOFF.md` → `## Lessons for the plugin` up to date: one line per trip, with the phase, what happened and how it was solved.

**At the end** (after phase 8, or after the final report when there is no phase 8), look through the work folder for:
- the `Lesson:` lines of every phase and the `## Lessons for the plugin` list;
- steps that failed twice or were `BLOCKED`, and how they were unblocked;
- `gate_accept` entries: each one is a check that misfired or a real exception the check could learn;
- patch scripts and files in `ex/` that the plugin did not create (`ex/*.py`, `ex/rebuild.sh`…): each one is a missing option or a tool defect;
- the same manual fix repeated many times (a sweep of `src.txt`, a hand-typed `@GRID` table);
- `REVIEW` lines or review findings that a script could have caught.

Sort each item:

| Kind | Goes to | Example |
|---|---|---|
| Tool defect or missing check | `tools/scripts/`, `tools/qa/` (+ `gate.py`) | `spacing.py` reporting `L_y` as glued words |
| Missing option | `build.py` + `standard.json` / `src.txt` syntax (`src-syntax.md`, `standard-json.md`) | landscape tables, `@EQ key left` |
| Workflow lesson for any document | `reference/lessons.md`, under "Lessons from <document>" | `\bar` instead of `\overline` |
| One-off of this document | nothing | a misprint in one table |

Then ask the user **one question**: open a pull request with the lessons (recommended when there is at least one item of the first three kinds), open an issue only, or not now. Never publish without their yes: the repository is public.

**Copyright.** The source and the converted files are copyrighted. A pull request or issue never contains `src.pdf`, `out*.docx`, `out.pdf`, files from `ex/`, or more than a few words of the document's text. Describe the pattern, give the document number and page, and show it with a synthetic example (`$μ$= 0,01`, a two-row table you typed yourself).

**Pull request** (needs the GitHub CLI `gh`, signed in):
1. Work in a clone outside the work folder: `gh repo clone nhutruong-struct/pdf-to-word` if the user can push to it, else `gh repo fork nhutruong-struct/pdf-to-word --clone`. Branch from `develop` (`fix/…`, `feature/…` or `docs/…`).
2. Follow `CONTRIBUTING.md` and `AGENTS.md`: English, the rules that must not change, and a line under `## Unreleased` in `CHANGELOG.md`. The version in the three manifests is bumped by the release pull request, not by this one.
3. Test a tool change on a **copy** of the work folder (rerun `setup.sh` on the copy to pick up the changed tools, then the gates), never on the finished work folder itself.
4. Run `python3 tools/validate.py` and `claude plugin validate .`, then open the pull request into `develop`, listing each lesson, where it came from (document number, page) and how it was tested.
5. In the Claude desktop app this is a task of its own: start it as a new session the user can follow (on the user's own turn, right after their yes), with the sorted list in the brief.

**Issue only** (or no `gh`): one issue per kind, with the "Conversion problem", "Bug report" or "Feature request" template (`gh issue create`). Without `gh`, write the text to `PLUGIN_FEEDBACK.md` in the work folder and give the user the link https://github.com/nhutruong-struct/pdf-to-word/issues/new/choose.
