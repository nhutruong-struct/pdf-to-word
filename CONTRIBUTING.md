# Contributing to pdf-to-word

Thank you for helping. The goal is simple to state and hard to do: **turn a PDF into a clean, standard Word document without changing its content, and prove it**. Coding agents also read [AGENTS.md](AGENTS.md).

## Ways to help

- **Report a conversion problem** (document number, page, what the source shows, what the Word file shows, a small screenshot) or a **bug**, with the issue templates at <https://github.com/nhutruong-struct/pdf-to-word/issues/new/choose>.
- **Propose a feature**, a new check or a new document type. For a large change (OCR, Windows, a new pipeline) open an issue first, so the design is agreed before the code.
- **Send the lessons of a real conversion**: the Coordinator offers to open the pull request for you ([feedback.md](plugins/pdf-to-word/skills/convert-standard/reference/feedback.md)).
- **Improve the tools, skills or workflow**, or pick an item from the [roadmap](ROADMAP.md) or an issue labelled `good first issue` or `help wanted`.

## Copyright of source documents

Standards are copyrighted and this repository is public. **Never commit or attach** a source PDF, a converted `.docx` or `.pdf`, a work folder or any part of it (`ex/`, `HANDOFF.md`, `REVIEW_REPORT.md`, crop sheets), or more than a few words of a document's text. Use the document number and page, a small screenshot, and a **synthetic example** you made yourself. `.gitignore` already excludes `*.pdf`, `*.docx` and `*- work/`; do not force-add them.

## The rules that must not change

A pull request that weakens one of these will not be merged.

1. **Content is verbatim.** Wording, equations, tables, symbols and numbers stay exactly as in the source. Empty cells stay empty.
2. **No silent changes.** Any automatic transformation of content must be reported to part **(b)** of the report; suspected source errors go to part **(c)** and are never fixed without the user's decision.
3. **Checks over trust.** If a script can check it, the check belongs in `qa/` and `qa/gate.py`. An agent's report is not evidence; the gate is.
4. **Independent review.** Phase 7 always runs in a different session or agent from the one that built the file, and never edits the document.

## Branches and pull requests

- **`develop`** is the default branch; all work lands there through pull requests. **`master`** holds released versions and only receives release pull requests from `develop`.
- Both branches reject direct pushes, admins included. Branch from `develop` as `feature/…`, `fix/…` or `docs/…` and open the pull request into `develop`.
- CI (`.github/workflows/ci.yml`) runs the repository checks and a shell syntax check; its `validate` job must pass before a merge.
- One topic per pull request. Code, comments, docs, commits and pull requests are in English.

## Setup and checks

```bash
git clone https://github.com/nhutruong-struct/pdf-to-word.git
```

```bash
claude --plugin-dir plugins/pdf-to-word
```

Run both checks from the repository root before every pull request:

```bash
python3 tools/validate.py
```

```bash
claude plugin validate . && claude plugin validate plugins/pdf-to-word
```

Test a tool change on a copy of a work folder or a synthetic PDF, outside the repository, and say in the pull request what you ran it on (never attach the file). Steps, Codex setup, style and the pull request checklist: [docs/development.md](docs/development.md).

## Changelog

[`CHANGELOG.md`](CHANGELOG.md) follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). **Every pull request adds one line** under `## Unreleased`, under `### Added` (new features, checks, options), `### Changed` (improvements, docs, workflow) or `### Fixed` (bugs). Never put a version number there yourself.

## Releasing

Maintainers only; [semantic versioning](https://semver.org/). Commands and details: [docs/development.md](docs/development.md#releasing).

1. On a branch from `develop`, bump the version in all three manifests (`plugins/pdf-to-word/.claude-plugin/plugin.json`, `plugins/pdf-to-word/plugin.json`, `.claude-plugin/marketplace.json`) and rename `## Unreleased` in `CHANGELOG.md` to `## X.Y.Z – YYYY-MM-DD`, with a new empty `## Unreleased` above it.
2. Merge that pull request into `develop`.
3. Open the release pull request from `develop` into `master` and merge it when CI passes.
4. Tag the merge commit on `master` (`vX.Y.Z`) and push the tag.
5. Create the GitHub release from the tag, with that version's `CHANGELOG.md` section as its notes.

## Where things live

| Path | Content |
|---|---|
| `plugins/pdf-to-word/skills/` | The three skills: `convert-standard`, `coordinate-standard`, `review-standard` |
| `plugins/pdf-to-word/agents/` | The Coordinator's agents |
| `plugins/pdf-to-word/skills/convert-standard/` | `WORKFLOW.md`, `phases/`, `reference/`, and `tools/` (scripts, `qa/` checks, `setup.sh`) |
| `tools/validate.py` | Repository checks |
| `.github/` | CI, issue templates, pull request template |

The full table is in [docs/development.md](docs/development.md#where-things-live).
