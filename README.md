# pdf-to-word

[![CI](https://github.com/nhutruong-struct/pdf-to-word/actions/workflows/ci.yml/badge.svg)](https://github.com/nhutruong-struct/pdf-to-word/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

An agent plugin for **Claude Code** (and, experimentally, **Codex**) that turns a technical standard from PDF into a clean Word document **without changing a single word of its content**, and proves it.

- Equations become real Word equations (OMML), not pictures; tables become real Word tables, with empty cells kept empty.
- Figures are cropped from the source; the document gets a cover, header/footer and an automatic table of contents; a PDF is exported from the finished Word file.
- Every phase ends with an automatic comparison gate, and an **independent review** by an agent that did not build the file compares the result with the source.
- Anything that differs from the source is listed for a person to approve. Nothing is changed silently.

## Status and limits

Latest release: see [Releases](https://github.com/nhutruong-struct/pdf-to-word/releases/latest) and the [changelog](CHANGELOG.md). Supported now: Vietnamese technical standards (TCVN, TCXDVN, QCVN…) as a PDF with a **text layer**, on **macOS or Windows with Microsoft Word**, with **Claude Code** (desktop app or CLI). Not yet: scans (OCR), two-column layouts, other languages; on Codex the phases run by hand only (see the [roadmap](ROADMAP.md)). The workflow comes from two real conversions (TCVN 2737:2023 and TCVN 5574:2018); a full unattended run on 2.3 or later has not been measured yet.

## Requirements

- **macOS** or **Windows 10/11** with **Microsoft Word** desktop (equation conversion, table of contents, PDF export). On Windows also Git Bash (part of Git for Windows, which Claude Code uses as its shell): the `.sh` scripts run with `bash` in place of `zsh`, and Word is driven through COM by PowerShell.
- **Python 3.9+** as `python3` (on Windows `python` or `py` also works); `setup.sh` installs the pinned libraries into a `venv/` in each work folder.
- **Claude Code** with access to Opus and Sonnet, or **Codex**.
- A PDF with a text layer.

## Install

In a terminal:

```bash
claude plugin install pdf-to-word --marketplace nhutruong-struct/pdf-to-word
```

or inside a Claude Code session:

```text
/plugin install pdf-to-word --marketplace nhutruong-struct/pdf-to-word
```

That follows the default branch, `develop`. To follow **releases only**:

```bash
claude plugin marketplace add nhutruong-struct/pdf-to-word@master
```

```bash
claude plugin install pdf-to-word@pdf-to-word
```

**Upgrading from `struct-pdf-to-word`.** The plugin and its marketplace were renamed to `pdf-to-word`, and the commands are now `/pdf-to-word:…`. An installation under the old name gets no more updates: remove it, then install as above.

```bash
claude plugin uninstall struct-pdf-to-word@struct-pdf-to-word
```

```bash
claude plugin marketplace remove struct-pdf-to-word
```

Start a new Claude Code session afterwards. Updating, Codex and a local clone: [running.md](plugins/pdf-to-word/skills/convert-standard/reference/running.md#install-options) and [docs/development.md](docs/development.md).

## Quick start

Open a Claude Code session on **Sonnet, effort medium**, in **auto mode** or **accept edits** (a prompt pauses the run), and type:

```text
/pdf-to-word:coordinate-standard "~/Desktop/TCVN xxxx-yyyy.pdf"
```

1. The Coordinator creates the work folder `<file name> - work` next to the PDF and asks its decisions **once** (where to file the result, how to treat normalizations and suspected source errors).
2. It then runs every phase unattended as a background agent, checks each gate itself, sends defects back, runs the independent review and files the Word file and PDF.
3. It stops early only when a phase fails its gate twice or a step needs a decision it has not been given; otherwise it reports where the files are.

Other commands: `/pdf-to-word:convert-standard` (phases 0–6 and 8 by hand) and `/pdf-to-word:review-standard` (phase 7). Details, running the phases by hand and long standards: [running.md](plugins/pdf-to-word/skills/convert-standard/reference/running.md).

## Phases

| Phase | Work | Model | Effort |
|---|---|---|---|
| 0 | Prepare the work folder, count equations, tables and figures | Sonnet | medium |
| 1 | Extract, clean and structure the text | Sonnet | high |
| 2 | Retype every equation | **Opus** | high |
| 3 | Tables | **Opus** | high |
| 4 | Figures | Sonnet | high |
| 5 | Build the .docx, export the PDF, run every automatic check | Sonnet | high |
| 6 | Conclude every `REVIEW` line against the source page image | **Opus** | high |
| 7 | **Independent review** (a fresh agent, read-only) | **Opus** | high |
| 8 | Deliver and file | Sonnet | low |

Each phase has a gate (`qa/gate.py <phase>`) that must pass before the next one starts. Gates per phase: [WORKFLOW.md](plugins/pdf-to-word/skills/convert-standard/WORKFLOW.md).

## More

| Topic | Where |
|---|---|
| The workflow: phases, gates, verbatim rules | [WORKFLOW.md](plugins/pdf-to-word/skills/convert-standard/WORKFLOW.md) |
| What you get (work folder, review report, filing) | [reference/outputs.md](plugins/pdf-to-word/skills/convert-standard/reference/outputs.md) |
| Tokens and cost | [reference/running.md](plugins/pdf-to-word/skills/convert-standard/reference/running.md#tokens-and-cost) |
| Troubleshooting | [reference/troubleshooting.md](plugins/pdf-to-word/skills/convert-standard/reference/troubleshooting.md) |
| Sending lessons back to this repository | [reference/feedback.md](plugins/pdf-to-word/skills/convert-standard/reference/feedback.md) |
| Changes per release / what comes next | [CHANGELOG.md](CHANGELOG.md) · [ROADMAP.md](ROADMAP.md) |

## Contributing

Bug reports, conversion problems, new checks and new document types are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). Please **never upload copyrighted standards** (source PDFs, converted files or work folders) to issues or pull requests.

## License

[MIT](LICENSE). The license covers the plugin, not the documents you convert with it.
