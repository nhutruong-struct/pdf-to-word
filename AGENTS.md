# Working on pdf-to-word

Guidance for coding agents (Claude Code, Codex, others) working **on this repository**. For using the plugin, see `README.md`.

- The plugin lives in `plugins/pdf-to-word/`. The workflow it implements starts at `plugins/pdf-to-word/skills/convert-standard/WORKFLOW.md` (sections 1–3 are the rules every phase shares); each phase has its own file in `phases/`, and the `src.txt` syntax, `standard.json` keys, lessons and orchestration are in `reference/`. Read WORKFLOW.md sections 1–3 and `reference/src-syntax.md` before changing the tools.
- Content must stay verbatim. Never add a transformation that changes source text without reporting it to part (b) of the report. Read the rules in `CONTRIBUTING.md`.
- Code, comments, docs and skills are in English. Vietnamese strings in the scripts (`Bảng`, `Hình`, `Phụ lục`, `CHÚ THÍCH`, letter ranges like `À-ỹđ`) are data that match source documents: never translate them.
- Keep the `qa/gate.py` output format and the `## (a)`, `## (b)`, `## (c)` report headings stable; skills depend on them.
- Version lives in three places (`.claude-plugin/plugin.json`, `plugin.json`, `.claude-plugin/marketplace.json`); bump them together. Every pull request adds its line under `## Unreleased` in `CHANGELOG.md` (`### Added`, `### Changed` or `### Fixed`); a release renames that section to the version.
- Branch from `develop` and open pull requests into `develop`; `master` only receives release pull requests from `develop`. Both branches reject direct pushes.
- Commit and open pull requests as nhutruong-struct (repo-local `user.name` "Nhu Truong" and the `101889353+nhutruong-struct@users.noreply.github.com` email, never the global account) - the owner's identity for this repo.
- Add no `Co-Authored-By` trailer and no "Generated with Claude Code" line to commits or pull request bodies - the owner wants no Claude attribution.
- Never commit source PDFs, converted documents or work folders (copyright).
- A code review starts from the latest entry of `docs/code-review.md` (review what changed since its commit, re-check its open findings, skip the cleanups it lists as done) and ends with a new entry there.
- Before finishing: `python3 tools/validate.py`, and `claude plugin validate .` if Claude Code is available.
