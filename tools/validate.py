#!/usr/bin/env python3
"""Repository checks for pdf-to-word. Run from anywhere: python3 tools/validate.py

Checks:
- every manifest parses as JSON;
- plugin name and version agree across the Claude manifest, the portable manifest and both marketplaces;
- marketplace sources point at the plugin folder;
- each skill has front matter with name == folder name and a description;
- each agent has front matter with name == file name, a description, a model and a tools allowlist;
- every phase has its file in convert-standard/phases/, and every phases/ or reference/ file the docs name exists;
- every Python file in the plugin compiles;
- the report headings that qa/gate.py looks for are still in the HANDOFF template.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "pdf-to-word"
errors = []


def err(msg):
    errors.append(msg)


def load(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        err(f"missing: {path.relative_to(ROOT)}")
    except json.JSONDecodeError as e:
        err(f"invalid JSON: {path.relative_to(ROOT)}: {e}")
    return {}


def front_matter(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        err(f"no front matter: {path.relative_to(ROOT)}")
        return {}
    fields = {}
    for line in m.group(1).splitlines():
        k, sep, v = line.partition(":")
        if sep and not line.startswith((" ", "\t")):
            fields[k.strip()] = v.strip()
    return fields


claude_manifest = load(PLUGIN / ".claude-plugin" / "plugin.json")
portable_manifest = load(PLUGIN / "plugin.json")
claude_market = load(ROOT / ".claude-plugin" / "marketplace.json")
codex_market = load(ROOT / ".agents" / "plugins" / "marketplace.json")

name = claude_manifest.get("name")
version = claude_manifest.get("version")
if name != PLUGIN.name:
    err(f"plugin name {name!r} differs from folder {PLUGIN.name!r}")
if not re.fullmatch(r"\d+\.\d+\.\d+", version or ""):
    err(f"plugin version {version!r} is not X.Y.Z")
for key in ("name", "version", "description", "license"):
    if portable_manifest.get(key) != claude_manifest.get(key):
        err(f"plugin.json {key} differs from .claude-plugin/plugin.json")

entries = [p for p in claude_market.get("plugins", []) if p.get("name") == name]
if len(entries) != 1:
    err(".claude-plugin/marketplace.json must list the plugin exactly once")
else:
    e = entries[0]
    if e.get("version") != version:
        err(f".claude-plugin/marketplace.json version {e.get('version')!r} != plugin version {version!r}")
    if (ROOT / e.get("source", "")).resolve() != PLUGIN:
        err(".claude-plugin/marketplace.json source does not point at the plugin folder")

entries = [p for p in codex_market.get("plugins", []) if p.get("name") == name]
if len(entries) != 1:
    err(".agents/plugins/marketplace.json must list the plugin exactly once")
else:
    e = entries[0]
    src = e.get("source", {})
    path = src.get("path") if isinstance(src, dict) else src
    if not path or not path.startswith("./") or (ROOT / path).resolve() != PLUGIN:
        err(".agents/plugins/marketplace.json source.path must be ./plugins/pdf-to-word")
    if "policy" not in e or "category" not in e:
        err(".agents/plugins/marketplace.json entry needs policy and category")

skills = sorted((PLUGIN / "skills").glob("*/SKILL.md"))
if not skills:
    err("no skills found")
for s in skills:
    fm = front_matter(s)
    if fm.get("name") != s.parent.name:
        err(f"{s.relative_to(ROOT)}: name {fm.get('name')!r} != folder {s.parent.name!r}")
    if len(fm.get("description", "")) < 40:
        err(f"{s.relative_to(ROOT)}: description missing or too short")

for a in sorted((PLUGIN / "agents").glob("*.md")):
    fm = front_matter(a)
    if fm.get("name") != a.stem:
        err(f"{a.relative_to(ROOT)}: name {fm.get('name')!r} != file {a.stem!r}")
    for key in ("description", "model"):
        if not fm.get(key):
            err(f"{a.relative_to(ROOT)}: missing {key}")

for py in sorted(PLUGIN.rglob("*.py")):
    try:
        compile(py.read_text(encoding="utf-8"), str(py), "exec")
    except SyntaxError as e:
        err(f"Python syntax: {py.relative_to(ROOT)}:{e.lineno}: {e.msg}")

for a in sorted((PLUGIN / "agents").glob("*.md")):
    if not front_matter(a).get("tools"):   # without it an agent loads every MCP tool schema
        err(f"{a.relative_to(ROOT)}: missing tools (allowlist)")

convert = PLUGIN / "skills" / "convert-standard"
for phase in map(str, range(9)):   # phases 0-8
    if not (convert / "phases" / f"phase-{phase}.md").exists():
        err(f"missing phase file: phases/phase-{phase}.md")
docs = [convert / "WORKFLOW.md", *convert.glob("phases/*.md"), *convert.glob("reference/*.md"),
        *(PLUGIN / "skills").glob("*/SKILL.md"), *(PLUGIN / "agents").glob("*.md")]
for doc in docs:
    for ref in set(re.findall(r"\b((?:phases|reference)/[\w.-]+\.md)\b", doc.read_text(encoding="utf-8"))):
        if "<" not in ref and not (convert / ref).exists():
            err(f"{doc.relative_to(ROOT)}: refers to missing {ref}")

handoff = PLUGIN / "skills" / "convert-standard" / "tools" / "templates" / "HANDOFF.md"
text = handoff.read_text(encoding="utf-8") if handoff.exists() else ""
for head in ("## (a)", "## (b)", "## (c)"):
    if head not in text:
        err(f"HANDOFF.md template lost the heading {head!r} used by the reports")

if errors:
    print("FAIL")
    for e in errors:
        print(f"  - {e}")
    sys.exit(1)
print(f"OK: {name} {version}, {len(skills)} skills")
