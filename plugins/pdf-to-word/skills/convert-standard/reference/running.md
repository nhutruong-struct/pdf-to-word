# Running the workflow: setup, folders, orchestration

Part of the pdf-to-word workflow. Read [`../WORKFLOW.md`](../WORKFLOW.md) sections 1–3 first.

## Setup and folders

**Machine requirements:**
- macOS or Windows 10/11 with **Microsoft Word** (desktop). Word provides its MathML-to-OMML stylesheet for equation conversion (`mathml2omml.xsl` on macOS, `MML2OMML.XSL` under `Program Files\Microsoft Office` on Windows; `MML2OMML_XSL` names it when Office is elsewhere), and is used to update the TOC and export the PDF: through AppleScript on macOS, through COM (PowerShell, built into Windows) on Windows.
- Python 3.9 or later (`python3`, or `python` / `py` on Windows).
- On Windows, Git Bash (it comes with Git for Windows, which Claude Code uses as its shell): the `.sh` scripts run with `bash` in place of `zsh`. `setup.sh` makes `venv/bin/python` a wrapper around the venv's `Scripts/python.exe` that runs Python in UTF-8 mode, so every other command is the same as on macOS.

**Install the plugin** `pdf-to-word`: see the repository `README.md`.
It provides:
- `/pdf-to-word:coordinate-standard`: runs all phases unattended through the plugin's agents (Claude Code);
- `/pdf-to-word:convert-standard`: phases 0–6 and 8;
- `/pdf-to-word:review-standard`: phase 7.

**Work folder** (one per standard, created by `setup.sh`):

```
<work folder>/
├── src.pdf          ← the source PDF
├── standard.json    ← settings for this standard (`reference/standard-json.md`)
├── HANDOFF.md       ← status, remaining work, normalizations awaiting approval
├── scripts/, qa/    ← tools (copied from the plugin; rerunning setup.sh refreshes them)
├── qa/out/          ← full output of the checks and the gate (read with grep or a line range)
├── qa/review_conclusions.tsv ← phase 6: one conclusion per REVIEW line
├── venv/            ← Python environment
└── ex/              ← intermediate data (created in phase 1, edited in phases 1–6)
```

The folder names `scripts`, `qa`, `ex`, `img` are used directly by the code; keep them lowercase.

**Standards library** (phase 8): a folder the user chooses (ask once if it is not known). Suggested layout:

```
<library>/<document number>/<year>/
├── 01. ORIGINAL/   <file_stem> (original).pdf
└── 02. FORMATTED/  <file_stem> (formatted).docx + .pdf
```

Follow the user's own layout and naming if their library already has one.

## Orchestration: one Coordinator, one agent per phase, unattended

Recommended (Claude Code, desktop app or CLI): open **one Coordinator session** (Sonnet 5.5, medium) and type:

```
/pdf-to-word:coordinate-standard "<file.pdf>"
```

The Coordinator:
1. Names its session after the PDF where the app offers a session-title tool ("TCVN 10304-2025 (ban goc).pdf" → "TCVN 10304-2025"; in the CLI, rename it with `/rename`), runs `setup.sh`, then asks **every decision once, at the start**: the library folder (and whether to back up and replace files already there), whether to keep the normalizations of part (b), and whether to keep suspected source errors of part (c) verbatim or fix obvious typos. The answers go in `HANDOFF.md` under `## Run decisions`.
2. Runs each phase as one of the plugin's **background agents**, with the model and effort from the table in `WORKFLOW.md` section 1, and starts the next phase itself as soon as the gate passes. Long standards run phases 2, 3, 4 and 6 in lanes side by side and phase 7 as parallel parts. Nobody has to click anything between phases.
   - Not `start_session`: the desktop app does not let a session start sessions on its own turns, only show cards for the user to click.
3. After each agent, **runs the gate itself** (`qa/gate.py <phase>`) and does not trust the agent's report.
   - Not passing: sends the defects back to that same agent.
   - Failing twice: stops and tells you (with a push notification where available).
4. Runs a **completely fresh** independent review agent (phase 7).
   - Findings in part (a): sends them back to phase 5 to fix, then has the reviewer re-check exactly what was fixed.
   - Parts (b) and (c): applies the decisions from step 1; changes go through phase 5 and a re-check the same way.
5. Runs phase 8 to file the result, then reports where the Word file is and what was done with each (b)/(c) item, so you can reverse any of them, and how many turns and tokens each agent used (`qa/usage.py`, also written to `HANDOFF.md` → `## Usage`).

The Coordinator stays small: it runs on Sonnet (medium), keeps its own turns short, and sends work outside the conversion (a plugin fix, a release, an ad-hoc layout tweak) to a new session instead of doing it itself. On TCVN 5574 the Coordinator ran on Opus for 272 turns, 22 % of the whole run, because plugin fixes and a release were done inside it.

Token use of a run (or of any Claude Code folder) can be measured at any time:

```bash
venv/bin/python qa/usage.py [--since 2026-12-07] [--tools]
```

It reads the transcripts Claude Code keeps for the work folder (`~/.claude/projects/<work folder path with every other character as "-">`, the Coordinator's agents under `<session>/subagents/`); when there is no such folder (a Coordinator started from the desktop app or another folder, such as the source PDF's folder), it reads the sessions whose transcript names the work folder, in any spelling a transcript uses (on Windows JSON-escaped backslashes and Vietnamese letters as UTF-8, or forward slashes). Folders or `.jsonl` files given on the command line are read instead. It prints one row per session or agent: model, turns, context at the start and at the peak, input (cache reads), output, images; `--handoff` writes the table into `HANDOFF.md` → `## Usage`.

For a run without stops, use a permission mode that does not ask before every edit or command (auto mode, or accept edits), and keep the computer awake. On macOS Word may ask once for access to a folder it has not saved into before.

The Coordinator **never edits content itself**. In one folder, phases run **one after another**, because phases 1–6 all edit `ex/src.txt`. A long standard is cut into lanes, folders of their own that run side by side (below); the read-only review parts of phase 7 also run side by side.

You can still run each phase by hand with `/pdf-to-word:convert-standard "<work folder>"`.

## Coordinator details

- **Start.** Open a Claude Code session on **Sonnet, effort medium** and choose a permission mode that does not ask before every edit or command (**auto mode** or **accept edits**); every prompt pauses the run until someone answers it. The Coordinator creates the work folder `<file name> - work` next to the PDF.
- **The one round of questions:**
  - where to file the result (a library folder, or "keep it in the work folder"), and whether to back up and replace files already there;
  - what to do with the **normalizations** the review lists in part (b): keep them (recommended) or follow the source verbatim;
  - what to do with **suspected source errors** in part (c): keep the source verbatim and list them (recommended), or fix obvious typos (never a number, symbol or formula);
  - the start phase, only for a work folder that already has progress.
- **Unattended run.** The Coordinator runs the gate itself after every agent (an agent's report is not evidence), sends defects back to the same agent, keeps the computer awake and sends push notifications where the tools exist.
- **Long standards** (over about 80 pages) run in **lanes**. After phase 1 the Coordinator cuts the work folder into lanes of about 60 source pages at clause or appendix headings (`scripts/lanes.py split --cut "# 6@61" …`); each lane is a folder `lanes/<k>/` with its part of `ex/` and its own `HANDOFF.md`, and every check there reads only the lane's part of `src.pdf`. Phases 2 → 3 → 4 run one after another inside a lane, the lanes side by side, each gated in its folder with `qa/gate.py <phase>`. `lanes.py join` puts them back together for phase 5; phase 6 runs in lanes again (about 100 `REVIEW` lines each), then a last join, build and gates 5 and 6 on the whole document. The review runs as 2–3 reviewers in parallel whose parts `qa/review_merge.py` merges.
  - **How many at once:** `max_lanes` in `standard.json` (default 3). Lanes cut the time, not the tokens: about the same tokens are spent in a shorter time, so three Opus agents at once reach a plan's rate limit three times as fast. Lower it to 2 when the run hits rate limits.
  - **Word** converts one document at a time: `finalize.sh` takes a lock, so a lane's finalize waits while another lane's runs (`FINALIZE_LOCK_WAIT`, default 1800 s). In a lane Word works in the work folder, which it was granted at the start.
  - `tests/lanes/run.sh` in the plugin's repository runs split, three lanes in parallel, join and the gates end to end on a synthetic document.
- **Review fixes.** Findings in part (a) go back to phase 5, then 6, then the reviewer re-checks exactly those places; at most two rounds.
- **It stops early only** when a phase fails its gate twice, an agent reports `BLOCKED`, part (a) is still not clean after two fix rounds, or a step needs a decision the start questions did not cover. It then says what failed and asks one question.
- **Final report.** Where the Word file and PDF are, every (b)/(c) item and what was done with it, and the turns and tokens of each agent.

## Running the phases by hand

For Codex, or to follow every step: open one new session per phase. Each session reads and updates `HANDOFF.md` in the work folder, so it never needs the previous session's history.

| Phase | Session | Command |
|---|---|---|
| 0 | Sonnet, medium | `/pdf-to-word:convert-standard "<file.pdf>"` |
| 1 | Sonnet, high | `/pdf-to-word:convert-standard "<work folder>"` |
| 2, 3 | Opus, high | `/pdf-to-word:convert-standard "<work folder>" --phase 2` (then `--phase 3`) |
| 4, 5 | Sonnet, high | `/pdf-to-word:convert-standard "<work folder>" --phase 4` (then `--phase 5`) |
| 6 | Opus, high | `/pdf-to-word:convert-standard "<work folder>" --phase 6` |
| 7 | Opus, high, **new session** | `/pdf-to-word:review-standard "<work folder>"` |
| 8 | Sonnet, low | `/pdf-to-word:convert-standard "<work folder>" --phase 8` (after the review is approved) |

Without `--phase`, `convert-standard` continues from the first unfinished phase recorded in `HANDOFF.md`. A standard under 40 pages may combine phases 0+1 and 2+3+4 in one session each. Phases 2, 3, 6 and 7 never run on a smaller model or a lower effort, and Haiku is not used for this workflow: one wrong subscript or sign costs far more than the extra reasoning.

Gate output is stable and read by the Coordinator: one `CHECK <name>: PASS | FAIL | MANUAL | ACCEPTED` line per check and a last line `GATE <n>: PASS | FAIL`. `MANUAL` lines do not fail the gate but must be checked by eye; `ACCEPTED` is an exception declared with its reason under `gate_accept` in `standard.json`.

## Install options

Claude Code, one step: `claude plugin install pdf-to-word --marketplace nhutruong-struct/pdf-to-word` (or `/plugin install …` inside a session). This adds the marketplace from the default branch, `develop`, where reviewed work lands before a release. To follow **releases only**, add the marketplace at `master` and install from it:

```bash
claude plugin marketplace add nhutruong-struct/pdf-to-word@master
claude plugin install pdf-to-word@pdf-to-word
```

Update later, then start a new Claude Code session:

```bash
claude plugin marketplace update pdf-to-word
claude plugin update pdf-to-word@pdf-to-word
```

**Codex (experimental).** The repository carries a Codex marketplace (`.agents/plugins/marketplace.json`) and a portable `plugin.json`:

```bash
codex plugin marketplace add nhutruong-struct/pdf-to-word@master
```

Then install `pdf-to-word` from the plugin list (`/plugins` in the Codex CLI, or the Plugins directory in the app) and ask Codex to use the `convert-standard` skill on the PDF. On Codex the phases run by hand: `convert-standard` for phases 0–6 and 8, and `review-standard` in a new session for phase 7. The Coordinator and the three agents need Claude Code. Use the strongest reasoning model at high effort for phases 2, 3, 6 and 7. If something does not work on Codex, [open an issue](https://github.com/nhutruong-struct/pdf-to-word/issues/new/choose).

The plugin also ships three agents that the Coordinator starts: `standard-phase-sonnet` (phases 0, 1, 4, 5, 8), `standard-phase-opus` (phases 2, 3, 6) and `standard-reviewer` (phase 7, read-only).

## Tokens and cost

A conversion is long agent work. The first real conversion with this workflow (TCVN 5574:2018, before 2.6.0) used about **250 million input tokens**, 98 % of them cache reads, and 0.9 million output tokens. Release 2.6.0 cuts the main sources of that cost without loosening a check:

- **Tool allowlists.** The agents load only `Bash, Read, Edit, Write, Glob, Grep` (the reviewer without `Edit`), not every MCP, browser and artifact tool schema.
- **Small reads.** An agent reads `WORKFLOW.md` (the shared rules) and its own phase file, not the whole workflow.
- **Check output to files.** Check scripts write their full output to `qa/out/<check>.txt` and print only counts and the first problem lines.
- **Crops, not pages.** Equations, `REVIEW` lines and review findings are compared on composite sheets of source and output crops (`qa/eqsheet.py`, `qa/reviewsheet.py`).
- **Sweeps.** A repeated fix goes through `scripts/sweep.py` (dry run, then `--apply --select`), not one hand edit after another.
- **Hand-over.** A long agent stops after about 150 turns, writes `## Continue here` in `HANDOFF.md`, and a fresh agent continues.
- **A lean Coordinator** on Sonnet, medium. Work outside the conversion (a plugin fix, a release) goes to a new session, never into the Coordinator.

Measure a run with `venv/bin/python qa/usage.py --since 2026-12-07 --tools` (see above; `--tools` adds tool output per tool). A full unattended run on 2.3 or later has not been measured yet.
