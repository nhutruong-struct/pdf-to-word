# Development guide

Detail behind [CONTRIBUTING.md](../CONTRIBUTING.md): setup, what the checks cover, how to test a tool change, where things live, style, adding a pipeline, the changelog and the release steps. Coding agents also read [AGENTS.md](../AGENTS.md).

## Contents

- [Development setup](#development-setup)
- [Checks](#checks)
- [Testing a change to the tools](#testing-a-change-to-the-tools)
- [Where things live](#where-things-live)
- [Code and documentation style](#code-and-documentation-style)
- [Adding a new pipeline](#adding-a-new-pipeline)
- [Changelog](#changelog)
- [Releasing](#releasing)
- [Pull request checklist](#pull-request-checklist)

## Development setup

```bash
git clone https://github.com/nhutruong-struct/pdf-to-word.git
```

```bash
cd pdf-to-word
```

The clone checks out `develop`. Load the plugin from your clone without installing it:

```bash
claude --plugin-dir plugins/pdf-to-word
```

For Codex, add the clone as a local marketplace:

```bash
codex plugin marketplace add ./
```

To run the tools you need what the plugin needs: macOS or Windows with Microsoft Word for the build and PDF export, and Python 3.9+ (on Windows also Git Bash). The repository checks below need only Python.

## Checks

Run both before every pull request, from the repository root:

```bash
python3 tools/validate.py
```

```bash
claude plugin validate . && claude plugin validate plugins/pdf-to-word
```

`tools/validate.py` (also run by CI) checks that:

- every manifest parses as JSON, and the plugin name and version agree across the Claude manifest, the portable manifest and both marketplaces;
- the marketplace sources point at the plugin folder;
- each skill has front matter with `name` equal to its folder name and a `description`;
- each agent has front matter with `name` equal to its file name, a `description`, a `model` and a `tools` allowlist;
- every phase has its file in `convert-standard/phases/`, and every `phases/` or `reference/` file the docs name exists;
- every Python file in the plugin compiles;
- the `## (a)`, `## (b)`, `## (c)` headings that `qa/gate.py` looks for are still in the `HANDOFF.md` template.

## Testing a change to the tools

Test on a PDF you own, or a synthetic one, in a work folder **outside** the repository, and never on the only copy of a finished work folder.

1. Make a **copy** of a work folder (or create a new one with `setup.sh`):

   ```bash
   cp -R "<work folder>" "<scratch folder>/test - work"
   ```

2. Refresh the tools in the copy from your clone. `setup.sh` replaces `scripts/` and `qa/*.py` and never touches `ex/`, `standard.json`, `HANDOFF.md` or the data in `qa/` (`review_conclusions.tsv`, `qa/out/`, sheets):

   ```bash
   zsh plugins/pdf-to-word/skills/convert-standard/tools/setup.sh "<scratch folder>/test - work/src.pdf" "<scratch folder>/test - work"
   ```

3. Run the affected step and the gates of the phases it touches, from the copy:

   ```bash
   venv/bin/python qa/gate.py 5
   ```

4. Say in the pull request what you ran it on (document number and pages, or the synthetic PDF) and the gate result. Never attach the file.

A change to `build.py` or `finalize.sh` needs Word; say so if you could only test part of it.

## Where things live

Paths below `…/convert-standard/` are in `plugins/pdf-to-word/skills/convert-standard/`.

| Path | Content |
|---|---|
| `.claude-plugin/marketplace.json` | Claude Code marketplace |
| `.agents/plugins/marketplace.json` | Codex marketplace |
| `plugins/pdf-to-word/.claude-plugin/plugin.json` | Claude Code manifest |
| `plugins/pdf-to-word/plugin.json` | Portable manifest (Codex and others) |
| `plugins/pdf-to-word/skills/*/SKILL.md` | The three skills: `convert-standard` (phases 0–6 and 8), `coordinate-standard` (the Coordinator), `review-standard` (phase 7) |
| `plugins/pdf-to-word/agents/*.md` | The Coordinator's agents: `standard-phase-sonnet`, `standard-phase-opus`, `standard-reviewer` |
| `…/convert-standard/WORKFLOW.md` | The workflow's entry point: phases and gate (section 1), verbatim rules (2), context budget (3), index (4) |
| `…/convert-standard/phases/phase-<N>.md` | One file per phase (`0` to `8`): what to do and its gate |
| `…/convert-standard/reference/` | `src-syntax.md`, `standard-json.md`, `lessons.md`, `running.md` (setup, orchestration, install options, tokens), `outputs.md` (work folder, review report, filing), `troubleshooting.md`, `feedback.md` (lessons back to the plugin) |
| `…/convert-standard/tools/setup.sh` | Creates or refreshes a work folder |
| `…/convert-standard/tools/requirements.txt` | Pinned Python dependencies |
| `…/convert-standard/tools/templates/` | `standard.json` and `HANDOFF.md` templates |
| `…/convert-standard/tools/scripts/` | Extraction (`extract.py`, `conv.py`, `clean.py`), settings (`stdcfg.py`), build (`build.py`), Word automation (`finalize.sh`), figures (`merge_figs.py`), regex sweeps (`sweep.py`), image helpers (`zoom.py`, `pages.py`, `side.py`, `side2.py`, `grid.py`, `sheet.py`) |
| `…/convert-standard/tools/qa/` | The phase gate (`gate.py`) and the checks: `structure.py`, `spacing.py`, `charset.py`, `greek.py`, `greekctx.py`, `eqsheet.py`, `tabcmp.py`, `tabwords.py`, `textdiff.py`, `wraps.py`, `listmarks.py`; review helpers `reviewsheet.py`, `review_merge.py`; `outfile.py` (check output to `qa/out/`); `usage.py` (tokens per session and agent) |
| `tools/validate.py` | Repository checks (see [Checks](#checks)) |
| `docs/code-review.md` | Code review log: the last commit reviewed, cleanups done, open findings. Read it before a review and add an entry after |
| `.github/` | CI, issue templates, pull request template |

## Code and documentation style

- **Language.** Code, comments, docs, skills, commit messages, issues and pull requests are in **English**. Agents reply to the user in the user's language.
- **Vietnamese keywords in code are data.** Strings such as `Bảng`, `Hình`, `Phụ lục`, `CHÚ THÍCH`, `tiếp theo`, `kết thúc` and letter ranges such as `À-ỹđ` match the source documents. Never translate them.
- **Stable interfaces.** Skills and the Coordinator parse these; change them only with a major version:
  - `qa/gate.py` output: `CHECK <name>: PASS | FAIL | MANUAL | ACCEPTED` lines and a last line `GATE <n>: PASS | FAIL`;
  - the `## (a)`, `## (b)`, `## (c)` headings of `HANDOFF.md` and `REVIEW_REPORT.md`;
  - the `REVIEW` line ids of `textdiff.py` (`[r1a2b3c]`) and the columns of `qa/review_conclusions.tsv`;
  - the folder names `scripts`, `qa`, `ex`, `img`, used directly by the code.
- **Check scripts keep the context small.** A new check calls `outfile.capture(name, problem, summary)` (`qa/outfile.py`) before it prints anything, prints its counts and the first problem lines, writes the full list to `qa/out/<check>.txt` and prints everything with `--all`. `gate.py` runs it with `--all`. A new visual comparison shows crops, not whole pages.
- **Python** 3.9+, standard library plus the pinned dependencies in `tools/requirements.txt`. Scripts run from the work folder with `venv/bin/python` and find the work folder from their own path, not from the current directory.
- **Shell** scripts run under zsh on macOS (`#!/bin/zsh`) and under bash (Git Bash) on Windows, so they are written in the subset both accept: `[[ ]]`, `(( ))`, `x=$(( x + 1 ))`, no zsh glob qualifiers, `;` before a closing `}`. CI checks them with `zsh -n` and `bash -n`. Word automation on Windows is `scripts/finalize_word.ps1` (Windows PowerShell 5.1, ASCII only).
- **Skills** keep `name` equal to their folder name and a `description` that says what the skill does and when to use it. **Agents** keep a `tools` allowlist with only the tools they use.
- **Workflow docs.** A rule every phase shares goes into `WORKFLOW.md` sections 1–3; a rule for one phase goes into that phase's file; syntax and settings go into `reference/`. A lesson from a real conversion goes into `reference/lessons.md` under the document it came from, as one short bullet written for any document, or better, into a new check or option.
- **Writing.** Short sentences, concrete examples, no marketing. Commands in fenced code blocks, one command per block.

## Adding a new pipeline

For example scanned PDFs. Discuss it in an issue first. The expected shape:

- a new skill folder next to `convert-standard` (for example `skills/convert-scan/`) with its own `SKILL.md`;
- reuse the work folder, `HANDOFF.md`, the `src.txt` syntax, `build.py` and `qa/` wherever possible, so every pipeline ends in the same build, the same gates and the same independent review;
- phase 0 of `convert-standard` routes to the new pipeline when the PDF has no text layer;
- what the new pipeline cannot be sure of (low OCR confidence) becomes a `REVIEW` line, so the review still checks it;
- new checks get an entry in `qa/gate.py`.

## Changelog

[`CHANGELOG.md`](../CHANGELOG.md) follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), so every release shows at a glance what is new, what improved and what was fixed. **Every pull request adds its line** under the right heading of the `## Unreleased` section at the top (create the heading if it is not there yet):

| Heading | For |
|---|---|
| `### Added` | New features, scripts, options, checks |
| `### Changed` | Improvements to existing behaviour; docs and workflow changes |
| `### Fixed` | Bugs |
| `### Removed`, `### Deprecated`, `### Security` | Only when needed |

Write one bullet per change, in English, saying what changed and why, with the file or command it concerns and a measurement where there is one (for example "On TCVN 5574 the `REVIEW` lines fell from 405 to 356"). A pull request that mixes a fix and a feature gets one line under each heading. Never put a version number in the section yourself: the release does that.

## Releasing

Maintainers only. Releases follow [semantic versioning](https://semver.org/): a renamed skill, a changed `src.txt` syntax, a changed `standard.json` key or a changed gate or report format is a major version.

1. On a branch from `develop`, bump the version in **all three** manifests: `plugins/pdf-to-word/.claude-plugin/plugin.json`, `plugins/pdf-to-word/plugin.json`, and the plugin entry in `.claude-plugin/marketplace.json`. `tools/validate.py` fails if they differ.
2. In `CHANGELOG.md`, rename `## Unreleased` to `## X.Y.Z – YYYY-MM-DD`, add a one-line summary under it if the release has a theme, check that every line sits under the right heading, and start a new empty `## Unreleased` section above it.
3. Merge that pull request into `develop`.
4. Open the **release pull request** from `develop` into `master`, titled with the version, and merge it when CI passes.
5. Tag the **merge commit on `master`** and push the tag:

   ```bash
   git fetch origin && git tag vX.Y.Z origin/master && git push origin vX.Y.Z
   ```

6. Create the GitHub release from the tag. Its notes are the version's `CHANGELOG.md` section **verbatim** (summary line and `###` headings, without the `## X.Y.Z` line itself), extracted rather than retyped:

   ```bash
   awk -v v="X.Y.Z" 'index($0, "## " v " ") == 1 {f=1; next} /^## /{f=0} f' CHANGELOG.md > release-notes.md
   ```

   ```bash
   gh release create vX.Y.Z --title vX.Y.Z --notes-file release-notes.md && rm release-notes.md
   ```

Users on `@master` get the release with `claude plugin marketplace update pdf-to-word`.

## Pull request checklist

The [pull request template](../.github/pull_request_template.md) has a short version of this list.

- [ ] Branched from `develop`, pull request into `develop` (release pull requests: `develop` into `master`).
- [ ] `python3 tools/validate.py` and `claude plugin validate .` pass.
- [ ] The four rules above still hold; any new automatic content change is reported to part (b).
- [ ] `WORKFLOW.md`, `phases/`, `reference/`, `SKILL.md` and `README.md` updated if behaviour changed.
- [ ] Tested on a copy of a work folder or a synthetic PDF; the pull request says which (document number and pages, never the file).
- [ ] A line under the right heading of `## Unreleased` in `CHANGELOG.md` (`Added`, `Changed` or `Fixed`).
- [ ] Release pull requests only: version bumped in the three manifests and `## Unreleased` renamed to the version.
- [ ] No copyrighted document content in the diff.
