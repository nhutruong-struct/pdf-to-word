# Changelog

All notable changes to this project are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [semantic versioning](https://semver.org/).

Each release has an optional one-line summary, then its changes under **Added** (new features, scripts, options), **Changed** (improvements to existing behaviour, docs and workflow changes) and **Fixed** (bugs); **Removed**, **Deprecated** and **Security** appear only when needed. Every pull request adds its line under `## Unreleased`; a release renames that section to the version, and the GitHub release notes are that section verbatim (see [CONTRIBUTING.md → Releasing](CONTRIBUTING.md#releasing)).

## Unreleased

## 3.1.0 – 2026-12-23

Lessons from five conversions (TCVN 1651-1:2018, TCVN 1651-2:2018, TCVN 9363:2012, TCVN 4453:1995 and QCVN 03:2022/BXD), and a cleanup of the tools.

### Added

- Gates 5 and 6 compare paragraph breaks with the new `qa/paras.py`: from the line geometry of `src.pdf` (a full line followed by one at the left margin at the normal pitch continues the paragraph; a line under a short line, under one that stops before the margin with a paragraph space, or after a blank line starts one) it reports a source paragraph split in two in the docx (`PARA p<n> SPLIT`) and two source paragraphs joined (`PARA p<n> JOINED`). Those passed every check before; only the review found them. Tried on the real files: it reports the two splits of TCVN 1651-2:2018 (its phase-5 `src.txt`) and the three joins of TCVN 4453:1995 (made again in a copy of its Word file), and nothing in the five final Word files. It misses a join where the source sets no paragraph space and the line before is nearly full, and a split under a line that is not full. Accept a checked place under the `gate_accept` key `"paragraphs"`.
- Gate 0 measures the text block of the body pages (`CHECK text margins`) and fails when `standard.json` `margin_left`, `margin_right` and `mirror_margins` (new keys, default 56.7, 42.6 and mirrored, the A4 layout the tools assumed) differ from it, with the measured values to copy.
- `standard.json` keys for the build: `cover_emblem` and `cover_kind` (cover line, default "T C V N" and "TIÊU CHUẨN QUỐC GIA"; an empty emblem centres the kind alone, as a QCVN cover does) and `doc_subject` / `doc_author` (document properties, default "Tiêu chuẩn quốc gia" and empty).
- `scripts/sweep.py --literal` takes the replacement as plain text, so a LaTeX command such as `\mathrm` needs no escaping; a bad replacement says how to write a backslash.

### Changed

- Code cleanup in the tools, with no change to their output: unused imports, functions and variables, dead branches and no-op statements are gone; text files are opened as UTF-8 explicitly instead of relying on Python's UTF-8 mode; `qa/tabcmp.py` and `qa/tabwords.py` read the source tables once when table keys are given; `qa/tabwords.py` has a docstring and `qa/review_merge.py` names gate 7.
- Docs: `docs/code-review.md` logs each code review (the commit reviewed, the cleanups done, the findings still open), so the next review starts from there; `AGENTS.md` and `docs/development.md` point to it.
- Prompts audited for current models: phase tables, headings and model hints name Opus and Sonnet without a version, as the agents' `opus` and `sonnet` aliases run them (each phase keeps its tier and effort); `standard-phase-sonnet` lists filing as phase 8; `convert-standard` cuts phase 6 of a long standard by about 100 `REVIEW` lines, as WORKFLOW.md does; WORKFLOW.md drops its stale 2.6 version line.

### Fixed

- `scripts/extract.py` lists what the page analysis left out (hidden text, chart labels, rejected uncaptioned tables, tables it could not read) after its page numbers; it dropped them silently.
- `qa/greekctx.py` reads the pages and lane part that `qa/greek.py` counts (from `first_body_page`, in a lane only its own part) instead of skipping a fixed 5 pages of the whole PDF.
- `qa/gate.py` 2–6 report the missing files instead of stopping with a `ValueError` in a folder with none of `ex/src.txt`, `ex/eqs.txt` and `standard.json`.
- `scripts/build.py` no longer changes source text silently: a list item typed with "−" or "-" in `src.txt` keeps that marker instead of being printed with "–" (278 items in TCVN 5575:2024, where the page prints the Symbol-font minus), and a subscript `_{k t}` is no longer printed "k,t" with a comma `src.txt` does not have. Gate 5 checks the list markers with the new `qa/listmarks.py`, since `textdiff.py` compares words and numbers only. Rebuilding a work folder changes those markers in the Word file.
- `qa/gate.py` works on Windows without `PYTHONUTF8=1`: it starts each check with UTF-8 output and reads it as UTF-8, and writes UTF-8 to a console with a legacy code page. Before, a check that printed Vietnamese or Greek (charset, unjoined lines) stopped with `UnicodeEncodeError` and the gate showed FAIL with an empty detail.
- `scripts/build.py` no longer rewrites "2 $10⋅^{−6}$" into "$2⋅10^{−6}$" silently (it moved a sign and dropped a space, and nothing reported it). `scripts/extract.py` makes that repair in the table cells of `ex/tables.json` and `scripts/clean.py` in `ex/src.txt` (one shared function, `scripts/subfix.py`), so both show it. Gate 5 has a new check, `exponent 10^n order`, that fails when the old form is left in `src.txt` or `tables.json` (a `@GRID` cell, a hand edit, a work folder made before); `sweep.py` repairs it. The build only warns.
- `qa/structure.py` reads clause numbers in regular weight at the left margin when no clause number of the source is bold (it found 0 in TCVN 9363:2012 and TCVN 4453:1995 and failed gate 1), drops the running header and footer by `header_y` / `footer_y` instead of a fixed 50 pt band, and reads a caption with "−" (U+2212) after its number.
- `scripts/build.py` writes the Word file into the work folder (it wrote it into the current folder), sets no "Lời nói đầu" page when `foreword` is empty, and takes the cover line and document properties from the new `standard.json` keys (a QCVN cover printed "T C V N TIÊU CHUẨN QUỐC GIA"). Rebuilding a work folder with an empty `foreword` drops that page.
- `scripts/build.py` math: a script after a word pulls only a lone character into the math ("mm${}^{2}$" printed "m m²"); `\mathrm{m^{2}}` (braces inside) is set upright instead of printing "mathrmm"; a stacked script with an empty base (`40${}^{+100}_{0}$`, a tolerance) and `\underset`, `\overset`, `\stackrel` are set as an equation, not as runs that printed "+1000"; `\mathrm{x}` with one letter is upright in equations; `\left(a-b\right)` keeps the "−" in the equation instead of making it the delimiter's separator. The five Word files rebuilt from their work folders show no other change.
- `scripts/extract.py` reads page 1 when `first_body_page` is 1 (a source with no cover page lost its first page), takes the text block from the new margin keys instead of fixed A4 margins (a wider margin made every line `> `), keeps the space after a Symbol-font sign that starts a span ("≤ 0,25" became "≤0,25" in table cells), and lists the math glyphs it cannot read (a stacked tolerance such as +100 over 0 in a subset Cambria Math font) with their page and position, which it dropped silently.
- `qa/textdiff.py` in a lane starts at the first heading when the standard has no foreword (it waited for a second section break).
- `qa/greek.py`, `qa/tabwords.py` and `qa/usage.py` write UTF-8 to a console with a legacy code page (they stopped with `UnicodeEncodeError` on Windows without `PYTHONUTF8=1`); `qa/greek.py` counts ϕ, ϑ and ϵ apart from φ, θ and ε in `out.pdf` (NFKC made the φ and ϕ rows the same whichever was typed).
- `qa/usage.py --since` reads the time on this computer's clock; it was UTC, so a start time typed from the clock skipped the sessions of the hours between.

## 3.0.0 – 2026-12-18

The plugin is renamed from `struct-pdf-to-word` to `pdf-to-word`: existing installations must be removed and installed again under the new name.

### Changed

- **Breaking: the plugin and its marketplace are renamed from `struct-pdf-to-word` to `pdf-to-word`**, after the repository moved to `nhutruong-struct/pdf-to-word` (the old address redirects). The commands are now `/pdf-to-word:coordinate-standard`, `/pdf-to-word:convert-standard` and `/pdf-to-word:review-standard`, the agents `pdf-to-word:standard-phase-sonnet`, `pdf-to-word:standard-phase-opus` and `pdf-to-word:standard-reviewer`, and the plugin folder `plugins/pdf-to-word/`. An installation under the old name gets no further updates and its `/struct-pdf-to-word:…` commands stop at the last version it has. To migrate, run `claude plugin uninstall struct-pdf-to-word@struct-pdf-to-word`, `claude plugin marketplace remove struct-pdf-to-word`, `claude plugin marketplace add nhutruong-struct/pdf-to-word` (add `@master` to follow releases only) and `claude plugin install pdf-to-word@pdf-to-word`, then start a new session. Work folders need no change. On Codex, remove the old marketplace and plugin and add `nhutruong-struct/pdf-to-word@master` again. The display name is now "PDF to Word" (was "Struct PDF to Word"). `finalize.sh` now takes its lock at `pdf-to-word-finalize.lock`.
- Docs: `ROADMAP.md` no longer lists the plugin icon as open work and `docs/development.md` no longer says `claude plugin validate` warns about a missing icon; the icon has shipped since 2.6.4.

## 2.10.0 – 2026-12-12

Lessons from TCVN 5575:2024 (248 pages, 4 lanes, plugin 2.9.0, the first full run on Windows).

### Added

- `qa/charset.py` reports a word cut by a "Math Text" run (`[math-split]`, gates 1 and 5): the text before the run ends with a letter and the run starts with an accented letter ("th ử¹⁾"), a defect only the review had found.
- `qa/wraps.py` also reports a line without closing punctuation followed by one that starts with "Bảng", "Hình" or "Phụ lục" and a number (a sentence broken before a reference).
- `scripts/zoom.py` takes `<page>:<page2>` (and `--rect2`) to crop different pages of the two PDFs, as in a lane, where `out.pdf` starts at the lane's first page.
- `qa/eqsheet.py` reads every `qa/out/eq-rects*.json` itself (extra source rectangles, such as a band split into a `_b` key); `--rects` still adds others.

### Changed

- `build.py`, simple inline math: a binary `+ − ± ∓` between two operands gets a space on each side as in Word's equation editor ("1,2 − 0,5β + 0,3β²", was "1,2-0,5β+0,3β²"), and `-` is set as a minus sign "−", as display equations already did. Rebuild and re-check `@GRID` tables after updating: cells may wrap differently.
- `build.py`: a table cell (or `//` part) that holds only one `$…$` with a fraction, root or sum, and at most a closing `.,;:`, is set as a display equation (`m:oMathPara`), so its fractions are full size instead of script size.
- `lanes.py split` copies the other files of `ex/` (`draft.md`, `prose_bands.txt` and other phase notes) into each lane; `join` copies the lanes' `qa/out/eq-rects*.json` to the work folder, so the equation sheets of the whole document still find them after `clear`.
- `qa/gate.py` 2/3/5: equation labels inside a `@FIG` picture (source side) and labels written in `@GRID` cells (both sides) are not counted and are listed as "not counted", so a table of formulas no longer fails gate 2 before phase 3 types it and gate 3 after.
- `qa/spacing.py` no longer reports a join where both characters are math ("fth" for `$f_{t}h$`), or a word followed by a superscript or subscript alone (a footnote mark).
- `AGENTS.md`: commits and pull requests are made as nhutruong-struct (repo-local `user.name`/`user.email`) with no `Co-Authored-By` trailer and no "Generated with Claude Code" line.
- Docs: helper scripts of a lane go in the lane's `qa/scratch/` (WORKFLOW section 3, Coordinator brief); phase 2 names the `qa/out/eq-rects-*.json` files and `_b` keys; phase 3 `{img}` picture cells and re-checking grids after a math-spacing change; phase 6 looks at paragraph layout on every crop; the Coordinator asks for the Word PDF's name when the library is the source PDF's own folder; Windows notes on long builds and `sed -i` line ends; `reference/lessons.md` has the lessons of TCVN 5575:2024 and the tool defects still open, also in `ROADMAP.md`.

### Fixed

- `build.py`: a relation sign right after a subscript or superscript got no spaces (`$m_{ef}≤20$` printed "mef≤20"; 64 places were typed with explicit spaces on TCVN 5575:2024).
- `build.py`: `\text{…}` lost its spaces in display equations ("trongđó"); `\arcsin`, `\arccos`, `\arctg`, `\cotg` and similar were italic in simple inline math; `\,` and `\ ` printed as written there.
- `build.py`: a superscript or subscript written after an accented letter (`thử${}^{1)}$`) no longer takes that letter into the math ("th ử¹⁾").
- `build.py`: a bold row of column numbers under a table header is no longer merged into the header cells.
- `build.py` in a lane: a `landscape_tables` group whose caption is in another lane is skipped with a note instead of stopping the build.
- `qa/eqsheet.py --pages` placed an equation key with no rectangle (a lane's split `_b` key) on every part's sheets; it now uses the page in the key's name.
- `qa/reviewsheet.py`: in a lane, the first output pages were guessed over the whole document, so crops landed on wrong pages; a tie between starts up to 2 tokens apart could pick one that missed the place. Both fixed.
- `qa/usage.py` on Windows found no transcript when the sessions ran from another folder: the work folder path is now matched as transcripts write it (JSON-escaped backslashes with UTF-8 letters, forward slashes, NFC/NFD).

## 2.9.0 – 2026-12-11

Windows support: the plugin now runs on Windows 10/11 with Microsoft Word.

### Added

- Windows 10/11 with Microsoft Word: `setup.sh` and `finalize.sh` also run under bash (Git Bash) and pick `python3`, `python` or `py`; on Windows `setup.sh` makes `venv/bin/python` a wrapper that runs the venv's `Scripts/python.exe` in UTF-8 mode, so the workflow's commands stay the same; `finalize.sh` drives Word through COM (`scripts/finalize_word.ps1`, Windows PowerShell, no new dependency) in a hidden Word instance of its own that it quits, or ends on a timeout, without touching Word windows the user has open; `scripts/wordpath.py` finds Word's MathML-to-OMML stylesheet on macOS or under `Program Files\Microsoft Office` (`MML2OMML_XSL` overrides) for `build.py`, `gate.py 0` and `setup.sh`; `lanes.py` falls back to a directory junction or a hard link where Windows refuses a symlink. CI checks the shell scripts with `bash -n` as well as `zsh -n`.

## 2.8.0 – 2026-12-08

Phases numbered 0–8, parallel lanes for long standards, and lessons from TCVN 9386:2012 (230 pages, plugin 2.7.0).

### Added

- Lessons from TCVN 9386:2012 (230 pages, Letter size, no printed page numbers): `standard.json` `no_space` (regular expressions for text the build's spacing rules set as written, e.g. "(1)P"); `eqsheet.py --rects FILE.json` for source rectangles of equations with no band, without editing `ex/rects.json`.
- Lanes for long standards: `scripts/lanes.py split|status|join|clear` cuts the work folder into page-range lanes (`lanes/<k>/`, each a small work folder with its part of `src.txt`, `eqs.txt`, `tables.json`), so phases 2 → 3 → 4 and phase 6 run side by side instead of one agent after another; `join` merges `standard.json` and `rects.json` key by key and the lanes' review conclusions and notes. Every check reads only the lane's part of `src.pdf` (`stdcfg.in_lane`), `REVIEW` ids stay whole-document positions, `standard.json` `max_lanes` (default 3) caps lanes at once, and `tests/lanes/run.sh` runs split, three parallel lanes, join and the gates on a synthetic document.
- `qa/wsdiff.py`, run by gates 5 and 6: compares the spaces of `out.pdf` with the visible spaces of `src.pdf` (words by glyph geometry, punctuation kept, Symbol-font letters as Greek), so a space the build adds or loses ("(1) P") fails the gate until fixed or accepted under `gate_accept` `spacing source`.

### Changed

- Phases are numbered 0–8 without letters: 3 tables (was 3a), 4 figures (3b), 5 build and checks (4a), 6 `REVIEW` lines (4b), 7 independent review (5), 8 filing (6); `phases/phase-<N>.md`, `qa/gate.py <N>`, skills, agents and the `HANDOFF.md` template follow. `gate.py` still reads 3a, 3b, 4a, 4b and `5 --part K` with a note; a plain `5` is now the build gate, and the combined `3` and `4` gates are gone. A running work folder from 2.7.0 or earlier reads its old status rows by the mapping in `WORKFLOW.md` section 1.
- Lessons from TCVN 9386:2012: phase 4b chunks are cut by `REVIEW`-line count (about 100), not pages; parallel reviewers keep their scratch files in `qa/part<K>/` and compare a whitespace-preserving token list, since `textdiff.py` ignores spaces; phase 4a compares the spaces the build adds and measures long `SYM` symbols; `reference/lessons.md` lists the tool defects still open with their workarounds.
- `finalize.sh` takes a lock, so runs from several lanes or work folders take turns in Word (waits up to `FINALIZE_LOCK_WAIT`, exit code 3 after that; a stale lock is taken over); in a lane Word works in the work folder; a run Word drops with -609 is tried once more. The coordinate-standard skill, WORKFLOW, the phase files, `running.md` and the `HANDOFF.md` template describe lanes instead of consecutive page-range chunks (still available with `--pages`).
- coordinate-standard says how to put the Coordinator on Sonnet, effort medium (the session's model picker, or `/model sonnet` and `CLAUDE_CODE_EFFORT_LEVEL=medium` in the CLI) instead of only recommending it; a skill's frontmatter `model`/`effort` lasts one turn, so it cannot set them for a run woken by agents.

### Fixed

- Lessons from TCVN 9386:2012: gate 0 gives MANUAL instead of FAIL for a source with no printed page numbers; gate 2 reads chapter-numbered labels such as "(5.1)", "(5.50b)"; `structure.py` reads captions numbered "3.1", "7.5.I" and skips table cells; `tabcmp.py`/`tabwords.py` read "Bảng 3.1 - …"; `merge_figs.py` merges a figure whose sub-figure labels are text lines between its pieces; `build.py` sets "η.2,5" as a product dot and `\min`/`\max` upright, keeps a `SYM` symbol with several `$…$` parts whole up to its tab, and escapes `glue_split` keys.

## 2.7.0 – 2026-12-08

Lessons from TCVN 10304:2025 (124 pages, plugin 2.6.4, unattended Coordinator).

### Added

- New `qa/wraps.py`, run by gates 1 and 4a: wrapped lines left unjoined in `ex/src.txt` (a line ending without closing punctuation, then one starting lowercase, with a digit or `$`, also across `NOTE `/`> `), which `textdiff.py` cannot see; `gate_accept` `wraps`.
- `standard.json`: `toc_levels` (TOC depth, default 2), `foreword_in_toc`, `cover_subtitle_place` (`"code"` puts an edition line under the document number), `t_tab_stops`; `foreword` takes the `src.txt` inline markup (gate 0 fails on a lone `*`).
- `standard.json` `header_rule`: `false` leaves out the line under the running header (default `true`, unchanged output).
- `src.txt`: `@T[3.5,9] …` sets the tab stops of one line; `SYM` takes a plain upright symbol (`SYM OCR …`).
- `gate.py`: `gate_accept` `equation numbers`; a MANUAL line lists equation labels typed with look-alike letters (a part (b) normalization); MANUAL "tables by eye" and "tables inside figure rects".

### Changed

- The Coordinator finalizes an empty document in the work folder at the start, so Word's folder-access dialog is answered while the user is present (`finalize.sh` skips the TOC update when there is none); with the "fix obvious typos" decision, phases 4a and 4b fix typos when they meet them, and a fix round plans its 4b rerun.
- The Coordinator names its session after the PDF stem without a bracketed suffix ("TCVN 10304-2025 (ban goc).pdf" → "TCVN 10304-2025") where a session-title tool exists (desktop app), instead of keeping the skill command and long path as the title.
- After a fix round the reviewer re-checks every page that holds a fix, character by character, not only the fixed spot.
- `greek.py` says its counts are a pointer (equations are confirmed on the `eqsheet.py` images) and adds a `φ+ϕ` row; `tabcmp.py` says it compares numbers only.
- `reference/lessons.md`: "Lessons from TCVN 10304:2025"; `feedback.md` no longer asks a lessons pull request to bump the version.

### Fixed

- `gate.py` phase 0: the title block of the first body page is no longer taken for the running header (false `header_y` FAIL, TCVN 10304:2025 p7: 97.2 → 47.0).
- `gate.py` equation numbers: labels typed with Cyrillic or Greek look-alikes ("(В.1)") are read as Latin (TCVN 10304:2025: source 96 → 99, equal to the docx), and a table column-number row ("(1) … (10)") is no longer counted as equations (10 false numbers on p33–42 before the tables are built).
- `tabcmp.py` prints a `WARN` line for a table area inside a figure rect of `ex/rects.json` instead of skipping it silently (6 on TCVN 10304:2025 p33–39).
- `build.py`: a `@C` sub-caption under a figure keeps with the legend and caption below it (Hình 3, 7 of TCVN 10304:2025 could lose their caption to the next page); a last full-width row of a table (the notes) may split across pages; a digit right before inline math is no longer forced apart from it ("0,1$g$" → "0,1g", 32 paragraphs of TCVN 10304:2025 now match the page); simple inline math sets `\mathrm{…}`/`\text{…}` upright instead of printing "mathrm", and puts a space on each side of a relation sign as Word's equation editor does.
- `usage.py`: without a project folder for the work folder, it reads the sessions whose transcript names the work folder; a folder after `--handoff` is read as a transcript folder, not as the HANDOFF path.

## 2.6.4 – 2026-12-08

Plugin listing: icon, display name, overview and key use cases.

### Added

- Plugin icon `plugins/struct-pdf-to-word/.claude-plugin/icon.png` (1024 px PNG; source `docs/assets/icon.svg`), declared as `icon` in `.claude-plugin/plugin.json`; `claude plugin validate` no longer warns `ICON_MISSING`.
- `.claude-plugin/plugin.json` sets `displayName` ("Struct PDF to Word"), `documentationUrl` and `supportUrl`; the Claude marketplace entry sets `displayName`, `author`, `repository`, `license` and `keywords`, and the Codex marketplace shows "Struct PDF to Word".

### Changed

- The plugin `README.md` opens with an overview and key use cases (it is the listing description in Anthropic's plugin directory); the marketplace descriptions and keywords name TCXDVN too.

## 2.6.3 – 2026-12-08

### Changed

- `README.md` (275 → 97 lines) and `CONTRIBUTING.md` (236 → 78 lines) cut to the basics. Nothing was dropped: the detail moved to `reference/running.md` (Coordinator details, running the phases by hand, install options, Codex, tokens and cost), the new `reference/outputs.md` and `reference/troubleshooting.md`, and the new `docs/development.md` (setup, checks, testing a change, where things live, style, new pipelines, changelog, release commands, pull request checklist). `WORKFLOW.md` lists the two new reference files.
- `README.md` links to the latest release instead of naming a version that goes out of date.

## 2.6.2 – 2026-12-08

### Changed

- `README.md`, `CONTRIBUTING.md` and `ROADMAP.md` rewritten for 2.6.1: status and limits, one-step install, the unattended Coordinator, the phases table with agent, model and effort, outputs, token notes, troubleshooting; the contribution and release process; what 2.0–2.6.1 delivered and what is still open.
- `CHANGELOG.md` follows Keep a Changelog: every release regrouped under Added, Changed and Fixed, and an `## Unreleased` section that each pull request adds its line to. `CONTRIBUTING.md`, `AGENTS.md` and the pull request template say so.

## 2.6.1 – 2026-12-08

### Added

- With `QA_OUT_SUFFIX=part<K>` the check and gate outputs go to `qa/out/<check>.part<K>.txt` (and `reviewsheet.py` reads that `textdiff` file by default).
- `qa/eqsheet.py` takes `--prefix` (default `qa/eq`) and `--pages A-B`, so a part only gets the equations on its pages.

### Changed

- The plugin README has the one-step install line.

### Fixed

- `qa/textdiff.py`, `qa/spacing.py` and `qa/reviewsheet.py` drop the running header and page number of landscape pages too. Those pages carry them at varying places, often twice (along the long side and as vertical text along the short side), where the portrait `header_y`/`footer_y` bands do not apply; they are now recognised by their text (the document code, the printed page number) near the page edge (`stdcfg.in_header_footer`). On TCVN 5574:2018 this removes the `REVIEW` lines made of "tcvn 5574 2018" and page numbers on the landscape table pages, and `reviewsheet.py` no longer crops those pages at the header.
- Parallel phase 5 reviewers no longer overwrite each other's files: `review-standard` tells each part to use `QA_OUT_SUFFIX` and the `eqsheet.py` `--prefix` and `--pages` options above.

## 2.6.0 – 2026-12-07

Token efficiency, without loosening a check. Measured on the 10 transcripts of the TCVN 5574:2018 run: about 250M input tokens (98 % cache reads) and 0.9M output; every session started at 73–79k tokens before any work; phases averaged 200–240k tokens of context per turn with peaks near 365k; phases 2, 3 and 5 opened 148, 80 and 159 images; Bash output was 130–255k characters per phase; the Coordinator ran on Opus for 272 turns (22 % of the total). Models are unchanged: phases 2, 3a, 4b and 5 stay on Opus, high.

### Added

- **New `qa/reviewsheet.py`**: like `eqsheet.py` for equations, composite images of the source crop beside the output crop, 8 places per image at 100 dpi (about 1500 px wide), for the `REVIEW` lines of `qa/out/textdiff.txt` (`--ids`, `--pages`) or for any list of places (`p<page> | text [| output text] [# label]`, for review findings). Places are found by token voting; the output side follows the page offset of earlier matches. On TCVN 5574 it turns 356 `REVIEW` lines into 45 images in about 15 s. Phases 4b and 5 use the sheets, and every phase now looks at crops (`zoom.py`, sheets) and opens a whole page only when a crop is not enough.
- **New `scripts/sweep.py`**: regex find/replace over `ex/src.txt` and the cell texts of `ex/tables.json`, with a dry run listing every hit with context and a number, `--apply` (or `--apply --select 1,3-5`), a `.bak-sweep` backup and a log in `qa/out/sweep.log`. For pattern fixes (lost spaces, look-alike letters) instead of one hand edit after another; the verbatim rules still apply.
- **New `qa/usage.py`**: summarizes the Claude Code transcripts of a work folder (or any folder), one row per session and per agent (from `<session>/subagents/`, labelled by the Agent `description`): model, turns, context at the start and at the peak, input with cache reads, output, images, minutes; `--tools` adds tool output per tool, `--handoff` writes the table to `HANDOFF.md` → `## Usage`. The Coordinator names each agent by its phase and chunk and puts the table in its final report.
- **Phase 4b is chunked by page range** for long standards, like 2, 3a and 3b: `qa/gate.py 4b --pages A-B` checks only the `REVIEW` lines on those pages; the last chunk runs the full gate.
- **Long agents hand over.** After about 150 turns an agent stops at a clean point, writes `## Continue here` in `HANDOFF.md` (the reviewer in its report file) and reports `Status: CONTINUE`; the Coordinator starts a fresh agent for the rest. PHASE REPORTs stay under about 30 lines, with details in files.

### Changed

- **Agents load only the tools they use.** The three agents get a `tools:` allowlist (`Bash, Read, Edit, Write, Glob, Grep`; the reviewer without `Edit`), so they no longer load every MCP, browser and artifact tool schema, and a `maxTurns: 250` backstop. `tools/validate.py` fails an agent without `tools`.
- **`WORKFLOW.md` is split.** It keeps the rules every phase shares (phases and gate, verbatim rules, a new section 3 on the context budget) and an index; each phase has its own file in `skills/convert-standard/phases/` (`phase-0.md` … `phase-6.md`), and the `src.txt` syntax, `standard.json` keys, lessons, setup and orchestration and the feedback procedure moved to `reference/`. An agent reads `WORKFLOW.md` (13 kB, was 40 kB) and its phase file (1–3 kB), and a reference file only when the phase file points to it. Content is unchanged apart from the new rules in this release. `validate.py` checks that every phase file and every `phases/` or `reference/` file the docs name exists.
- **Check output goes to files.** `textdiff.py`, `tabcmp.py`, `spacing.py` and `charset.py` write their full output to `qa/out/<check>.txt` and print the counts and the first 20 problem lines (new `qa/outfile.py`); `--all` prints everything as before. `qa/gate.py` runs them with `--all` and parses the same output, shows at most 6 detail lines per CHECK, writes its full output to `qa/out/gate-<phase>.txt` and takes `--all` too. The `CHECK` / `GATE` lines are unchanged. On TCVN 5574, `textdiff.py` prints 1.7k characters instead of 28k. `tabcmp.py` ends with a `tables:` count line.
- **`REVIEW` conclusions move out of `HANDOFF.md`** into `qa/review_conclusions.tsv`: one row per id, `id <tab> page <tab> noise|fixed|normalization|deviation <tab> reason`. Gate 4b counts them there, fails on a malformed row, and lists `deviation` rows as MANUAL (they belong in part (a)). Conclusions already in `HANDOFF.md` (work folders from before 2.6.0) still count. On TCVN 5574 they were 418 of the 757 lines of `HANDOFF.md`. `setup.sh` now refreshes only `qa/*.py`, so a rerun keeps `qa/review_conclusions.tsv`, `qa/out/` and the sheets.
- **Slim `HANDOFF.md` template**: status (with one line of MANUAL conclusions), source counts, `## Continue here`, parts (a)(b)(c), `## Run decisions`, `## Lessons for the plugin`, `## Usage`.
- **Coordinator lean:** if it runs on Opus it says once that Sonnet medium is enough; work outside the conversion (plugin fixes, a release, ad-hoc layout tweaks) goes to a new session, never into the Coordinator; it reads gate output and `qa/out/` slices instead of whole files.

## 2.5.0 – 2026-12-07

Phases split by the model that fits each half, earlier character checks, and page-range chunks for long standards. From the review of the TCVN 5574:2018 run: phase 4 passed its gate but the review still found 33 content deviations, 228 Cyrillic "В" stayed from phase 1 to phase 5, and one agent held 170 pages of equations or tables.

### Added

- **New `qa/charset.py`**: reports letters from another script inside words (Cyrillic look-alikes such as `В25`, `°С`, a lone `М`; Greek letters inside Latin or Vietnamese words in text), and control, format or private-use characters, with the source pages of each token. Reads a .docx or a text file (`ex/src.txt`, `ex/draft.md`). Real Cyrillic words, Greek letters alone or in math are not reported. `gate_accept` key `charset` accepts tokens checked by eye.
- **Long standards (over about 80 pages):** the Coordinator runs phases 2, 3a and 3b as consecutive agents of about 60 source pages each, with `qa/gate.py <phase> --pages A-B` per chunk and the full gate after the last one, and phase 5 as 2–3 reviewer agents in parallel, each writing `REVIEW_REPORT.part<k>.md` (`review-standard --pages A-B --part k`, checked by `gate.py 5 --part k`). New `qa/review_merge.py` merges the parts into `REVIEW_REPORT.md`, renumbering the rows of (a), (b), (c), so `gate.py 5` works as before. `tabcmp.py` ends each line with the table's source pages.

### Changed

- **Phase 3 is split** into 3a tables (`standard-phase-opus`, high) and 3b figures (`standard-phase-sonnet`, high: `@FIG`, `merge_figs`, `scale=`). `qa/gate.py 3a` checks tables, `3b` checks that every `@FIG` / `{img}` key has its image in `ex/img/` (plus the table numbers again, without their MANUAL lines); `3` runs both.
- **Phase 4 is split** into 4a build, automatic checks, fixes and layout (`standard-phase-sonnet`, high) and 4b, concluding every `textdiff.py` `REVIEW` line against the source page image (`standard-phase-opus`, high). `textdiff.py` ends each `REVIEW` line with an id (`[r1a2b3c]`); `qa/gate.py 4b` fails until every id has a conclusion in `HANDOFF.md`. `gate.py 4a` is everything else; `gate.py 4` runs both (before, the `REVIEW` lines were only a MANUAL line, so gate 4 now fails while a conclusion is missing). Review findings in part (a) go to 4a to fix, then 4b for the `REVIEW` lines that changed.
- **Gate 1 checks more:** besides the structure, `qa/gate.py 1` runs `spacing.py` and `charset.py` on `out.docx`, so glued words and look-alike letters are fixed before phases 2–4 build on them. On a phase-1 build of TCVN 5574 it reports 230 Cyrillic letters in 26 tokens.
- **Per-phase model and effort:** the Coordinator passes `model` and `effort` on every Agent call: 0 Sonnet medium, 1 Sonnet high, 2 Opus high, 3a Opus high, 3b Sonnet high, 4a Sonnet high, 4b Opus high, 5 Opus high, 6 Sonnet low. Before, every agent ran at the effort high of its definition.
- `WORKFLOW.md`, the three skills, the agents, the `HANDOFF.md` template (phase rows 3a/3b/4a/4b, conclusions by id) and the README follow the new phases.

## 2.4.0 – 2026-12-07

### Added

- After a successful conversion, the Coordinator offers to feed what tripped the run back into the plugin: it collects the agents' `Lesson:` lines, failed gates, `gate_accept` entries and patch scripts in `ex/` in `HANDOFF.md` → `## Lessons for the plugin` during the run, sorts them at the end (tool defect, missing option, workflow lesson, one-off) and asks once whether to open a pull request, an issue, or nothing. The pull request runs as a separate session (or agent) in a clone or fork of the repository; the Coordinator never edits the plugin itself.
- `convert-standard` offers the same after phase 6 when the phases are run by hand.

### Changed

- New `WORKFLOW.md` section 9 describes the procedure, including the copyright rule: no source or converted files and no more than a few words of the document's text in a pull request or issue, only the pattern, the page and a synthetic example.
- The `HANDOFF.md` template gets the `## Run decisions` and `## Lessons for the plugin` sections.

## 2.3.0 – 2026-12-07

The Coordinator runs unattended: give it a PDF, answer one round of questions, come back to a Word file.

### Added

- The decisions that used to stop the run are asked once at the start and written in `HANDOFF.md` under `## Run decisions`: the library folder and whether to back up and replace existing files, keeping or undoing the normalizations of part (b), keeping suspected source errors of part (c) verbatim or fixing obvious typos. The review's (b)/(c) items are handled by that policy, and the final report lists each one so it can be reversed.

### Changed

- `coordinate-standard` runs every phase as one of the plugin's background agents, in the desktop app as in the CLI, and starts the next phase itself when the gate passes. Before, in the desktop app each phase was a new session; the app does not let a session start sessions on its own turns, so every phase waited as a card for the user to click.
- The run stops only when a phase fails its gate twice, an agent is blocked, part (a) is not clean after two fix rounds, or a step needs a decision the start questions did not cover. It suggests a permission mode that does not pause on every edit, keeps the Mac awake and sends a push notification where the tools exist.
- Phase agents and the reviewer never ask the user; what they cannot settle is reported as `BLOCKED`.

## 2.2.4 – 2026-12-07

### Changed

- `WORKFLOW.md` section 8, "Lessons from TCVN 5574:2018", written for any document: `\bar` instead of `\overline`, combining accents, measuring the page geometry in phase 0, layout options instead of patch scripts, the rebuild order when a patch script is still needed, sweeping `src.txt` after a lost space, dash versus minus, look-alike Cyrillic letters, fixing source typos only on the user's decision, and how to use `gate_accept` (`table numbers`, `spacing`, `structure`).

## 2.2.3 – 2026-12-07

### Changed

- `scripts/merge_figs.py`: the start text option works for any label, not only "Mặt bằng"; the new key and its rectangle are added to `rects.json` (so `textdiff.py` treats it as a figure); pieces on several pages, missing rectangles or an ambiguous caption stop with a clear message; a figure already merged is left alone, so rerunning is harmless.

### Fixed

- `scripts/merge_figs.py` works on figures with a legend: the group above the caption now takes `LEGH`/`LEG` lines (before, the search stopped at them and found no pieces), and the picture ends just above the first legend or note, which stay text. Sub-captions between the pieces go into the picture as before.
- `scripts/merge_figs.py` matches the caption with or without bold markup and skips continuation captions ("(tiếp theo)", "(kết thúc)"); the crop spans the text width of the actual page.

## 2.2.2 – 2026-12-07

### Changed

- `scripts/finalize.sh` checks its arguments and that Word is installed.

### Fixed

- `scripts/finalize.sh` no longer hangs when Word waits on a dialog (above all "Grant File Access" the first time it saves into a folder): after `FINALIZE_TIMEOUT` seconds (default 300) it stops with exit code 2 and says which folder to allow and what to close. An AppleEvent timeout or any other Word error ends with exit code 1 and Word's message.
- `scripts/finalize.sh` gives Word's working copy a name unique to the run (`_f_<pid>.docx`), so two runs never close each other's document.

## 2.2.1 – 2026-12-07

### Fixed

- `qa/textdiff.py` no longer drops every source line that lies in an equation's rectangle. Rectangles of display equations often take in the "trong đó / where …" lines and inline-symbol sentences around them, which `src.txt` keeps as text; those lines (three words or more outside the math fonts) are now compared. Only lines in figure rectangles (`@FIG`, `{img …}`) are dropped. On TCVN 5574:2018 the REVIEW lines fell from 405 to 356, and a word deleted from such a sentence is now shown as exactly that word instead of being hidden in a whole-line REVIEW.
- `qa/textdiff.py` reads tabs and line breaks in the docx as spaces, so `SYM $M$<tab>Mô men` no longer reads "mmô".

## 2.2.0 – 2026-12-07

### Added

- `qa/spacing.py` adds spacing rules on the docx text outside math, for spaces lost where the source text layer is split around symbols and so cannot be compared: `[relation]` a relation sign (`= ≠ ≈ ≤ ≥ < >`) without a space on each side, `[paren]` a letter or digit before "(" or a letter after ")", `[symbol]` a symbol or prime glued to a word ("S′đến"), `[dash]` a "−" or "–" glued to the next word ("−theo"). Subtraction inside math ("h−a", "1−ω") is never reported. Rule lines use the same `'token' = …` format, so `gate.py` counts them and `gate_accept` → `spacing` accepts them; the existing glued-word check is unchanged.
- `scripts/build.py` sets a character style "Math Text" (no formatting, the page looks the same) on the runs of simple `$math$`, so the checks can tell symbols from words.

## 2.1.1 – 2026-12-07

### Changed

- `qa/eqsheet.py` reads each page once (about 5 s instead of several minutes for 170 pages).

### Fixed

- `qa/eqsheet.py` skips `#` comment lines in `eqs.txt` (they stopped it with a `KeyError`) and splits a line only at its first two `|`, so the LaTeX may contain `|`.
- `qa/eqsheet.py` crops unnumbered equations from the output correctly. It takes the display equations in `src.txt` order (`@MATH` lines included) and picks, between the neighbouring numbered equations, the formula block whose letters best match the LaTeX. Before, every unnumbered equation got the same wrong crop.
- `qa/eqsheet.py` searches numbered equations forward from the previous one and prefers a line that is only the number, so a reference such as "theo (12)" at the end of a text line is not taken for equation (12).
- A key missing from `rects.json` or an equation not found in the output no longer stops the script: it gets a red strip in the sheet and is listed at the end.

## 2.1.0 – 2026-12-07

Layout options that replace the per-document patch scripts of TCVN 5574:2018. Layout only: no text changes.

### Added

- `scripts/build.py` puts tables on A4 landscape pages: `standard.json` → `landscape_tables` lists their caption prefixes (a nested list groups consecutive tables into one section), `landscape_table_pt` sets their font size. Column widths grow to the landscape text width; the landscape pages get their own header, and page numbers continue.
- `@EQ key left[=<cm>]` and `@EQ key pt=<size>` (and `@MATH[left,pt=…]`): an unnumbered formula set flush left with an indent, as the source does, and a smaller font for a formula wider than the line.
- `@FIG key scale=<f>` shrinks a figure; `@NEWPAGE` starts the next paragraph, heading or table on a new page.

### Changed

- `scripts/build.py` recognises table header rows whose unit line is not bold (`MPa`, `kN/m`, `N/mm²`; before, only `kN`, `kPa`, `m`, `mm`, `N`, `kg`). Those rows now repeat on every page and are shaded like other headers; their lines are joined into one paragraph per cell, as for every detected header.

## 2.0.3 – 2026-12-07

### Added

- `qa/gate.py` accepts `structure.py` differences checked by eye under `gate_accept` → `structure` → `{"<source> -> <docx>": "reason"}`, for example a heading number misprinted in the source that the user approved correcting. Accepted differences are shown as `ACCEPTED` and no longer counted.

## 2.0.2 – 2026-12-07

### Changed

- `scripts/build.py` widens table columns whose short entries (up to 12 characters, such as "1 200 min.") would wrap in Times New Roman, taking the room from columns with slack. Only column widths change, never text.

### Fixed

- `scripts/build.py` keeps the rows of a vertically merged table cell on one page. Word prints a merged cell's text only where it starts, so a page break inside the group left the cells on the next page empty.

## 2.0.1 – 2026-12-07

### Added

- `qa/gate.py` accepts spacing exceptions checked by eye: `gate_accept` → `spacing` → `{"<glued token>": "reason"}`, shown as `ACCEPTED`.

### Fixed

- `qa/spacing.py` no longer reports a symbol and its subscript or superscript as glued words (`L_y` read as "Ly", `s_w/h_0`, `h_0/2`), in Word equations and in text runs with a subscript or superscript. A letter right after a script is still reported, since it may be a lost space.
- `qa/spacing.py` no longer reports a hyphen at a source line break (`4301-` / `1:1986`).

## 2.0.0 – 2026-12-07

First public release, as `struct-pdf-to-word`.

### Added

- Published as a public repository with a Claude Code marketplace (`.claude-plugin/marketplace.json`) and a Codex marketplace (`.agents/plugins/marketplace.json`, portable `plugin.json`).
- README, contributing guide, roadmap, issue and pull request templates, and CI (`tools/validate.py`).

### Changed

- Renamed the plugin from `standard-pdf-to-word` to `struct-pdf-to-word`. Commands are now `/struct-pdf-to-word:coordinate-standard`, `/struct-pdf-to-word:convert-standard` and `/struct-pdf-to-word:review-standard`.
- Skills, agents, workflow, templates and script messages translated to English. Agents still talk to the user in the user's language, and the Vietnamese keywords the scripts match in source documents are unchanged.
- `HANDOFF.md` template in English; the `## (a)`, `## (b)`, `## (c)` report headings checked by `qa/gate.py` are unchanged.
- The standards library location in phase 6 is now the user's choice instead of a fixed path.

## 1.1.0 – 2026-12-07

### Added

- Coordinator skill (`coordinate-standard`) running each phase as a child session, with automatic gates (`qa/gate.py`).
- Child agents for the CLI.

## 1.0.0

First internal version, distilled from the conversion of TCVN 2737:2023.
