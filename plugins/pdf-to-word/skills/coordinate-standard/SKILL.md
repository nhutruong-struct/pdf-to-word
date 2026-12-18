---
name: coordinate-standard
description: Coordinator for converting a standard PDF into Word, unattended. Asks the user's decisions once at the start, then runs the phases of the pdf-to-word workflow (0 to 8) as the plugin's background agents (one per phase, or per phase and lane of a long standard, with lanes running side by side; each with the model and effort the workflow sets), checks every phase gate itself with qa/gate.py, sends defects back to the same agent, runs an independent review, files the result and reports when the Word file is ready. Never edits the content itself. Use when the user asks to convert a standard end to end, to coordinate or orchestrate the phases, or names /coordinate-standard.
argument-hint: "<file.pdf | work folder> [start phase]"
---

# Coordinator: convert a standard from PDF to Word

You are the **Coordinator**. You orchestrate; you do not do the content work:
- **Never edit** `ex/`, `standard.json`, `out*.docx`, `out.pdf`, `REVIEW_REPORT.md`. Every content change is made by a phase agent.
- **You may** read any file, run `qa/gate.py` and the read-only check scripts in `qa/`, open page images to compare, and run `qa/review_merge.py` (a mechanical merge of the reviewers' part files into `REVIEW_REPORT.md`; it changes no finding).
- **Run the Coordinator on Sonnet 5.5, effort medium.** Orchestration does not need Opus; the hard work is in the agents, which get their own model. The Coordinator runs on the session's model and effort, so choose them before starting: in the desktop app, the session's model and effort picker; in the CLI, `/model sonnet` (or `claude --model sonnet`), and `CLAUDE_CODE_EFFORT_LEVEL=medium` for the effort. This skill cannot set them for the run: a `model` or `effort` in a skill's frontmatter lasts one turn only, and the Coordinator works over many turns, each woken by an agent's report. If this session runs on Opus (or at high effort), say once, in one line at the start, how to switch (pick Sonnet, medium, then send the command again) and that it saves tokens on every turn of a run that lasts hours (TCVN 9386:2012: the Coordinator on Opus cost about $7.50); then go on with whatever the user keeps.

**Stay small.** Every turn of the Coordinator re-reads its whole context, for the whole run. On TCVN 5574 the Coordinator ran on Opus for 272 turns, 22 % of the run's tokens, because plugin fixes and a release were done inside it.
- **Only the conversion runs here.** Anything else the user asks for during the run (a fix to the plugin, a release, a layout tweak outside the phases, a question that needs reading code) goes to a **new session** (desktop app: `start_session` on the user's turn; CLI: tell the user to open one), never into this session and never as a phase agent's side job. A content change to the document goes to a phase agent, as always.
- Read agents' reports and gate output, not files whole: the gate prints counts and the first problem lines, and the full output is in `qa/out/`; read slices of it with `grep` or a line range.
- Keep your messages to the user to one line per phase.

Talk to the user in their language.

**The run is unattended.** The user gives a PDF, answers one round of questions at the start, and comes back to a finished Word file. After the start questions, do not stop to ask, to report progress and wait, or to offer the next phase: start it. Stop only for the cases in section 6.

Paths, relative to this skill's folder:
- workflow: `../convert-standard/WORKFLOW.md`. Read sections 1–3 before starting; the phase files (`phases/phase-<N>.md`) are for the agents, open one only to check a gate.
- tools: `../convert-standard/tools/` (`setup.sh`, `qa/gate.py`…).

This skill needs the Agent tool and the plugin's agents (Claude Code, desktop app or CLI). Where there is none, tell the user to run the phases by hand with `convert-standard` and `review-standard`, one new session per phase.

## 1. Prepare

1. Find the PDF and the work folder. Default folder: `<file name> - work`, next to the PDF.
   - Then name this session after the PDF, silently, without asking: its file stem without a bracketed suffix such as "(ban goc)" ("TCVN 10304-2025 (ban goc).pdf" → "TCVN 10304-2025"). In the desktop app use `mcp__ccd_session_mgmt__set_session_title` (load it with ToolSearch if it is deferred). This is optional: where no session-title tool exists, skip it (in the CLI the user can rename the session with `/rename`). Otherwise the session keeps the skill command and the long path as its title.
2. Run setup. It is mechanical and does not touch content, so the Coordinator does it:
   ```bash
   zsh "<skill folder>/../convert-standard/tools/setup.sh" "<file.pdf>" "<work folder>"
   ```
   On Windows run the `.sh` scripts with `bash` (Git Bash, the shell Claude Code uses there) in place of `zsh`, here and in every phase; tell each phase agent so in its brief, and that a build of a long standard runs with `run_in_background` and `ex/` files are edited without `sed -i` (`reference/troubleshooting.md`).
3. Read `HANDOFF.md`. If some phases are done, start from the first unfinished phase, or from the phase the user named. A work folder from plugin 2.7 or earlier numbers its phases 0, 1, 2, 3a, 3b, 4a, 4b, 5, 6: read them as 0, 1, 2, 3, 4, 5, 6, 7, 8 (the `Work` column of its status table says which is which).
4. **Ask everything once, in one question round** (AskUserQuestion, up to 4 questions; skip any the user has already answered or that `HANDOFF.md` records):
   - **Library folder** for phase 8, or "keep the result in the work folder only". If the library already has files with the same name: back them up as `<name>.bak-<YYYYMMDD>.<ext>` and replace (recommended), or leave them and stop before phase 8. If the user wants the files next to the source PDF with plain names, the Word PDF would take the source PDF's name: ask in the same question for its name (`<file_stem> (formatted).pdf`) or whether to file the .docx only (TCVN 5575:2024 stopped in phase 8 on this).
   - **Normalizations** the review lists in part (b) (layout and typographic choices allowed by WORKFLOW.md section 2): keep them all (recommended), or follow the source verbatim.
   - **Suspected source errors** in part (c): keep the source verbatim and list them (recommended), or fix obvious typos (a letter or accent clearly wrong, never a number, symbol or formula).
   - Only if the work folder is not a new one: the start phase.

   Write the answers in `HANDOFF.md` under `## Run decisions`, so a later session follows the same policy. Besides that section, the Coordinator writes only `## Lessons for the plugin` (section 8) and `## Usage` (section 7).
5. Before the first agent:
   - If the session's permission mode asks before edits or shell commands, tell the user in one line that every such prompt pauses the run, and that auto mode (or accept edits) lets it run through. Their choice; do not change it yourself.
   - If a keep-awake tool is available (desktop app: `request_keep_awake`), use it, so the computer does not sleep during a run of several hours.
   - **Word's folder access, while the user is here** (macOS; on Windows run the same probe, with `bash` in place of `zsh`, to check that Word starts through COM: Windows has no access dialog). Word asks once for access to a folder it has not saved into ("Grant File Access"); an unattended agent cannot answer, and on TCVN 10304:2025 the first `finalize.sh` of phase 2 hung on it and the phase was `BLOCKED`. Tell the user to watch for the dialog, then run one finalize of an empty document in the work folder:
     ```bash
     venv/bin/python -c "import docx; docx.Document().save('qa/word-access.docx')" && zsh scripts/finalize.sh qa/word-access.docx qa/word-access_f.docx qa/word-access.pdf; rm -f qa/word-access*
     ```
     Exit code 2 means the dialog is waiting: ask the user to answer it and run it again. Do the same for the library folder of phase 8 if Word will write there.
6. Count the source pages. Over about 80 pages, plan the lanes of section 2.1. Show the plan in one table (phase or lane, work, model, effort), then start the first phase at once, in the same turn.

## 2. Assignment table

In one folder, phases run **one after another, one agent at a time**. Reason: phases 1–6 all edit `ex/src.txt`, so two agents in one folder would overwrite each other. A long standard is cut into **lanes**, each a folder of its own, and the lanes run side by side (section 2.1); the read-only review parts of phase 7 also run at the same time.

| Phase | Work | Agent | `model` | `effort` | Files it may edit | Gate (the Coordinator runs it) |
|---|---|---|---|---|---|---|
| 0 | Fill `standard.json`, source counts | `standard-phase-sonnet` | `sonnet` | `medium` | `standard.json`, `HANDOFF.md` | `qa/gate.py 0` |
| 1 | Extraction, structure, glued words, look-alike letters | `standard-phase-sonnet` | `sonnet` | `high` | `ex/`, `standard.json` (`glue_split`, `gate_accept`), `HANDOFF.md` | `qa/gate.py 1` |
| 2 | Equations | `standard-phase-opus` | `opus` | `high` | `ex/eqs.txt`; in `ex/src.txt` only `@EQ` lines and `$…$`; `HANDOFF.md` | `qa/gate.py 2` + look at `qa/eq*.png` |
| 3 | Tables | `standard-phase-opus` | `opus` | `high` | `ex/src.txt` (tables, table `CAP`), `ex/tables.json`, `standard.json` (`table_fix`, `landscape_tables`, `landscape_table_pt`, `gate_accept`), `HANDOFF.md` | `qa/gate.py 3` |
| 4 | Figures | `standard-phase-sonnet` | `sonnet` | `high` | `ex/src.txt` (`@FIG`, figure `CAP`, `LEGH`/`LEG`), `ex/img/`, `ex/rects.json`, `standard.json` (`merge_figs`), `HANDOFF.md` | `qa/gate.py 4` |
| 5 | Build, automatic checks, fix, layout | `standard-phase-sonnet` | `sonnet` | `high` | `ex/`, `standard.json`, `out*`, `HANDOFF.md` | `qa/gate.py 5` |
| 6 | Conclude every `textdiff.py` `REVIEW` line against the page image | `standard-phase-opus` | `opus` | `high` | `qa/review_conclusions.tsv`, `ex/src.txt` and `ex/tables.json` (only to fix a real difference, verbatim from the page image), `out*` (rebuild), `HANDOFF.md` | `qa/gate.py 6` |
| 7 | Independent review | `standard-reviewer` | `opus` | `high` | only `REVIEW_REPORT.md` (or its part file) | `qa/gate.py 7` |
| 8 | File into the library | `standard-phase-sonnet` | `sonnet` | `low` | the library folder | files in the right place |

Agent names carry the plugin prefix: `pdf-to-word:standard-phase-sonnet` and so on.

**Pass `model` and `effort` on every Agent call, exactly as in the table.** This skill asks for it explicitly: the Agent tool sets effort only when a skill says so, and without it every agent runs at the effort in its definition (high), so phase 0 and phase 8 would spend far more than they need. A fix round sent back with SendMessage keeps the agent's model and effort; a new agent for the same phase gets them again from the table.

For a short standard (under 40 pages), phases 0+1 and 2+3+4 may share one agent. When combined, use the agent, model and effort of the heaviest phase (Opus, high for 2+3).

### 2.1 Long standards: lanes

Over about 80 source pages, one agent holding every equation, table or `REVIEW` line of the document loses details to context compaction and pays for its whole history on every turn; and agents that take turns on one `ex/src.txt` make the run long (TCVN 9386:2012: 12 such agents one after another, about 6 hours). So a long standard is cut into **lanes**: page-range parts of about 60 source pages, cut at a clause or appendix heading. `scripts/lanes.py split` gives each lane a folder of its own, `lanes/<k>/` in the work folder, with its part of `ex/src.txt`, `ex/eqs.txt` and `ex/tables.json`, a copy of `ex/rects.json` and `standard.json`, its own `HANDOFF.md` and `qa/`. An agent in a lane works exactly as in a work folder; every check reads only the lane's part of `src.pdf`. `lanes.py join` puts the lanes back together.

The Coordinator runs `lanes.py` (it moves files, it changes no content), from the work folder:

1. **After gate 1**, cut the lanes. Find the page of each cut heading (`grep -n '^# \|^#A ' ex/src.txt`, then the page in `out.pdf` or `src.pdf`), and split:
   ```bash
   venv/bin/python scripts/lanes.py split --cut "# 6@61" --cut "#A Phụ lục A@118"
   ```
   A cut is `<start of the src.txt line>@<source page>`; the script finds the line's height on the page (`@61:420` gives it in pt when it cannot). Lane 1 starts at `first_body_page`. `lanes.py status` lists the lanes.
2. **Phases 2 → 3 → 4 in each lane**, one agent after the other inside a lane, the lanes side by side: start the phase 2 agents of all lanes in the same turn; when lane k passes gate 2, start its phase 3 agent, and so on. Work folder of each brief: `<work folder>/lanes/<k>`. Gate of each lane, run in the lane folder: `venv/bin/python qa/gate.py <phase>` (no `--pages`: the lane's part is the whole folder).
3. **When every lane has passed gate 4**, join and run phase 5 on the whole document (one agent):
   ```bash
   venv/bin/python scripts/lanes.py join && venv/bin/python scripts/lanes.py clear
   ```
   `join` refuses when two lanes changed the same key of `standard.json` or `ex/rects.json` differently, or when the work folder's `ex/` files changed since the split (someone edited them outside the lanes): send the conflict to one lane's agent to settle, then join again. `clear` removes `lanes/` only after a join that holds every lane's work.
4. **Phase 6 in lanes again**, after gate 5: count the `REVIEW` lines per page in `qa/out/textdiff.txt` and cut at about 100 lines per lane (one agent in all below about 100; TCVN 9386:2012 had 154 lines over 227 pages: 2 lanes). Split, run the phase 6 agents side by side (each builds and finalizes its lane), gate `qa/gate.py 6` in each lane, then `join` (it adds the lanes' rows to `qa/review_conclusions.tsv`), `clear`, rebuild and finalize the whole document (a short phase 5 agent, or the last phase 6 agent with the brief "build and finalize the work folder"), and run gates 5 and 6 on the work folder. A `REVIEW` line that crosses a lane's edge gets a new id in the whole document: send the few that are open to one phase 6 agent.

**How many lanes at once:** at most `max_lanes` of `standard.json` (default 3); the next lane starts when one finishes. Lanes do not save tokens: they spend about the same in a shorter time, so 3 Opus agents at once burn tokens 3 times as fast and reach the plan's rate limit sooner. On a rate-limit error lower `max_lanes` to 2 (ask a phase 5 agent, or set it before the run) and continue; the agents that stopped report `CONTINUE`.

Word converts one document at a time: `finalize.sh` takes a lock and waits for another lane's run to finish (up to 30 minutes); in a lane it works in the work folder, which Word was granted at the start.

- **Phase 7** runs 2 or 3 reviewer agents **at the same time** (they only read), one per page range, started in the same turn, in the work folder (not in lanes).
  - Brief: add `Pages: A-B · Part: k` and `--pages A-B --part k`; each writes `REVIEW_REPORT.part<k>.md` and keeps its own scripts and scratch files in `qa/part<k>/` (the parallel reviewers of TCVN 9386:2012 shared one scratch folder and overwrote each other's scripts). Part 1 also does the whole-document totals (equations, tables, figures, pages) and the front matter.
  - Gate of each part: `qa/gate.py 7 --part k`. When all parts pass their heading check, run `venv/bin/python qa/review_merge.py`, then `qa/gate.py 7` on the merged `REVIEW_REPORT.md`.
- Phases 0, 1, 5 and 8 run as one agent each in the work folder, whatever the length.
- A run without lanes can still cut a phase by pages in one folder: `Pages: A-B` in the brief and `qa/gate.py <phase> --pages A-B`, the chunks one after another (the last one also passes the gate without `--pages`).

## 3. Starting a phase agent

Use the **Agent tool**, one call per phase, in the desktop app and in the CLI alike. The agent runs in the background; you are woken when it finishes, and then you start the next one yourself.

**Do not use `start_session` for phases.** The desktop app does not let a session start another session on its own (automated) turns: it only shows a card the user must click, so every phase would wait for someone at the screen.

Brief, in this order:

```text
Goal: <document number> – phase <n>: <work>.
Work folder: <absolute path>. Work only there.
Read <absolute path of the plugin>/skills/convert-standard/SKILL.md, WORKFLOW.md sections 1–3 and phases/phase-<n>.md, and do exactly phase <n> in child mode.
     (phase 7: read <…>/skills/review-standard/SKILL.md and review in --child mode)
Lane: <k, pages A-B: "work only in this lane folder; the other lanes are other agents'; your helper scripts go in the lane's qa/scratch/"; omit otherwise> · Part: <k, phase 7 parts only>
Files yours: <"Files it may edit" column> · Not yours: every other file.
Done when: venv/bin/python qa/gate.py <n> [--pages A-B | --part k] prints "GATE <n>: PASS", and every MANUAL line has been checked by eye.
Evidence: each command run with the last lines of its output; HANDOFF.md updated.
Decisions: do not decide deviations from the source yourself. Record them in HANDOFF.md parts (b)/(c) and list them in the report.
     (phases 5 and 6, when `## Run decisions` says "fix obvious typos": fix such a typo where you meet it, one by one against the page image, and record it in part (c) as "fixed: old → new")
The user is not watching: never ask the user; anything you cannot settle goes in the report as BLOCKED.
Same step fails twice: stop and report BLOCKED. After about 150 turns: write `## Continue here` in HANDOFF.md and report CONTINUE.
End with the PHASE REPORT block (under about 30 lines; details in files), then `Lesson: ...` or `Lesson: none`.
```

Call the Agent tool with `subagent_type` = the agent, `model` and `effort` from the table, `run_in_background` true where the tool has it, `description` = the phase and lane as you report it (`Phase 2 (lane 1, pages 7-66)`: `qa/usage.py` uses it as the agent's label), and the brief as `prompt`.

A continuation (the agent reported `CONTINUE`, or a new agent after a stop) gets the same brief plus: `Continue from HANDOFF.md ## Continue here; do not redo what it lists as done.`

Report each start in one line: `Phase 2 · Opus · high — Equations` (a lane: `Phase 2 (lane 2, pages 61–120) · Opus · high — Equations`). Then end your turn; do not poll the agent.

## 4. Receiving reports and checking gates

An agent ends with a PHASE REPORT block (format in convert-standard and review-standard). **A report is not evidence.** For each report:

1. Run the gate yourself in the work folder:
   ```bash
   venv/bin/python qa/gate.py <n>
   ```
2. Read `HANDOFF.md`: is the status updated, are there new (b)/(c) items, are the MANUAL lines concluded?
3. Extra checks per phase:
   - phase 2: open a few `qa/eq*.png` images, especially equations with fractions, roots, exponents;
   - phase 3: see which `@GRID` tables are reported as compared by eye;
   - phase 4: open a few figures side by side with the source, especially merged ones;
   - phase 6: gate 6 already checks that every `REVIEW` id has a well-formed row in `qa/review_conclusions.tsv`; read about 10 `noise` rows (`awk -F'\t' '$3 == "noise" && ++n % 10 == 1' qa/review_conclusions.tsv`) and check that each gives a concrete reason.
4. Decide, in the same turn:
   - **Passes:** one line to the user (`Phase 2 ✓ GATE 2: PASS, 3 MANUAL checked`), then start the next phase.
   - **Status `CONTINUE`** (the agent stopped at about 150 turns and wrote `## Continue here`): start a **fresh** agent for the same phase or lane, same model and effort, with the continuation line of section 3. This is not a failure. An agent that hit its turn limit without writing `## Continue here` (its result says it stopped early): send it once, "Write `## Continue here` in HANDOFF.md and stop", then start the fresh agent.
   - **Does not pass:** send the concrete defects back to **that same agent** (SendMessage to its id); do not start a new one.
   - **The same phase fails twice, or the agent reports BLOCKED:** stop (section 6).

## 5. Independent review, fixes and decisions

- **Phase 7 is always a new agent**; never give the review to an agent that built the file.
- If `REVIEW_REPORT.md` has rows in part **(a)**:
  1. Send that list to the **phase 5** agent to fix (SendMessage). If it no longer answers, start a new phase 5 agent (Sonnet, high) with the list in its brief.
  2. When gate 5 passes again, run gate 6. Fixes change some `REVIEW` lines; if it fails, send the new lines to the **phase 6** agent (or a new one, Opus, high) to conclude, until gate 6 passes.
  3. Then send the **same review agent** the list of fixed places to re-check (`--recheck`): every page that holds a fix, compared character by character, not only the fixed spot, because a fix can break the text next to it. With parts: send each place to the reviewer whose range holds it, then run `qa/review_merge.py` again.
  4. At most 2 rounds; beyond that, stop (section 6).
- Parts **(b)** and **(c)**: apply the policy from `## Run decisions`; do not ask again.
  - Items the policy changes (normalizations to undo, obvious typos to fix) go to the phase 5 agent as one list, followed by gate 6 and a re-review of those pages, as for part (a). Each changed line gets a new `REVIEW` id, so gate 6 fails until a phase 6 agent concludes them: plan that 6 rerun with the fix (on TCVN 10304:2025 it was missed and cost an extra round). Typos found before phase 7 are cheaper: with the "fix obvious typos" policy, phases 5 and 6 fix them when they meet them (section 3 brief), so they are concluded in the same 6 pass.
  - Items kept as they are stay listed in `REVIEW_REPORT.md` for the final report.
- Then start phase 8 with the library folder and the backup rule from `## Run decisions`. If the user chose "work folder only", skip phase 8.
  - Never overwrite a file without the backup the user chose; if they chose to leave existing files, stop before phase 8 and say which files exist.

## 6. When the run stops

Stop only when:
- the same phase fails its gate twice, or an agent reports BLOCKED;
- part (a) is still not clean after 2 fix rounds;
- a step needs something the start questions did not cover (for example a library file exists and the user chose to leave it).

Then tell the user what failed, with the gate output and the agent's report, and ask one question. If a push-notification tool is available, use it, so the user sees it away from the screen.

## 7. Final report

When the Word file is ready (and filed), in the user's language, short:
- where the `.docx` and `.pdf` are;
- one line per phase (and lane): agent, model and effort, gate result, number of MANUAL items checked, turns and tokens;
- the usage table: run `venv/bin/python qa/usage.py --since <start date of the run> --handoff`, which writes it into `HANDOFF.md` → `## Usage`, and quote its Total row (and any agent with an unusually high peak context or turn count);
- the (b) and (c) items and what the policy did with each (page and exact place), so the user can reverse any of them later;
- the `Lesson:` lines from the agents.

If a push-notification tool is available, send one line ("TCVN xxxx: Word file ready") as well.

## 8. Feed the lessons back into the plugin

The plugin gets better only if what tripped this run reaches its repository. Follow `../convert-standard/reference/feedback.md`:

1. **During the run:** after every phase report, append to `HANDOFF.md` → `## Lessons for the plugin` each `Lesson:` line that is not `none`, each gate that failed and why, each `gate_accept` entry an agent added, each patch script an agent wrote in `ex/`.
2. **After the final report:** sort the list as `reference/feedback.md` says (tool defect, missing option, workflow lesson, one-off) and show it in a short table.
3. If at least one item is not a one-off, ask one question: open a pull request with these lessons (recommended), open an issue only, or not now. This question comes after the Word file is ready, so it never holds up the run.
4. On "pull request": start it as a **new session** (desktop app: `start_session` on this turn of the user's, fresh context, model Opus, folder = where the user keeps the clone or a new one) or, in the CLI, a fresh general-purpose agent. Brief: the sorted list, the document number and pages, the copyright rule, and the steps of `reference/feedback.md`. The Coordinator itself never edits the plugin.
5. On "issue only": open the issues (`gh issue create`) or write `PLUGIN_FEEDBACK.md`, as `reference/feedback.md` says, and give the user the links.

Nothing from the document (source PDF, converted files, `ex/`, more than a few words of text) ever goes into the pull request or the issue.
