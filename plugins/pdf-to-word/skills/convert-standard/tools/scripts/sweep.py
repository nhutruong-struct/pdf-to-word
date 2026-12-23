"""Regex find/replace over ex/src.txt and the cell texts of ex/tables.json, with a dry run.

usage: venv/bin/python scripts/sweep.py PATTERN REPLACEMENT [--apply] [--select 1,4-7] [--literal]
           [--files src,tables] [--lines REGEX] [--skip REGEX] [--ignore-case]
           [--context 30] [--limit 200]

Use it when the same mistake repeats (a lost space, a look-alike letter): one pattern replaces
many hand edits.  The default is a dry run that lists every hit with its context and a number;
--apply writes them, and --apply --select 1,4-7 writes only those hits.  Numbers are stable
between a dry run and an apply as long as the files did not change.

- src.txt: every match on a line is a hit; --lines/--skip restrict the lines swept.
- tables.json: every match inside a paragraph text ("t") of a cell is a hit, so ^ and $ are the
  paragraph edges.
- REPLACEMENT is a re template (\\1, \\g<name>; a backslash is written \\\\); with --literal it
  is plain text, so a LaTeX command such as \\mathrm needs no escaping.
- Before writing, each changed file is copied to <file>.bak-sweep; every apply is logged in
  qa/out/sweep.log.

Verbatim: restoring what the page image shows (a lost space) needs no approval; any other change
(a look-alike letter, a spelling) is a normalization: record it in HANDOFF.md part (b).
"""
import argparse
import datetime
import json
import os
import re
import shutil
import sys
from collections import namedtuple

S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = "ex/src.txt"
TABLES = "ex/tables.json"
LOG = "qa/out/sweep.log"
REMINDER = ("Verbatim: restoring what the page image shows (a lost space) needs no approval; "
            "any other change (a look-alike letter, a spelling) is a normalization: "
            "record it in HANDOFF.md part (b).")

# n: hit number, loc: file, where: line number or "<key> r<r0>c<c0>", start/end: offsets in text,
# old/new: matched and replacement text, text: the line or paragraph the hit lives in,
# key/ci/pi: table key, cell index and paragraph index (tables.json only).
Hit = namedtuple("Hit", "n loc where start end old new text key ci pi",
                 defaults=(None, None, None))


def path_of(rel):
    """Absolute path of a work-folder relative path (an absolute path is kept as it is)."""
    return rel if os.path.isabs(rel) else os.path.join(S, *rel.split("/"))


def split_ending(line):
    """Split a line into its content and its line ending."""
    for end in ("\r\n", "\n", "\r"):
        if line.endswith(end):
            return line[:-len(end)], end
    return line, ""


def read_lines(path):
    """Lines of a text file, each with its ending kept (UTF-8, no newline translation)."""
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    parts = text.split("\n")
    lines = [p + "\n" for p in parts[:-1]]
    if parts[-1]:
        lines.append(parts[-1])
    return lines


def compile_rx(text, flags, what):
    """Compile a regular expression, exiting with a readable message when it is invalid."""
    try:
        return re.compile(text, flags)
    except re.error as e:
        sys.exit(f"bad {what}: {e}")


def parse_args():
    p = argparse.ArgumentParser(
        prog="sweep.py",
        description="Regex find/replace over ex/src.txt and the cell texts of ex/tables.json, "
                    "with a dry run that lists every hit.")
    p.add_argument("pattern", metavar="PATTERN", help="Python re pattern")
    p.add_argument("replacement", metavar="REPLACEMENT",
                   help="re replacement template (\\1, \\g<name> work); see --literal")
    p.add_argument("--literal", action="store_true",
                   help="take REPLACEMENT as plain text (backslashes kept, no group references)")
    p.add_argument("--apply", action="store_true",
                   help="write the changes (default: dry run, nothing written)")
    p.add_argument("--select", metavar="1,4-7",
                   help="only these hit numbers (as printed by the dry run; ranges allowed)")
    p.add_argument("--files", default="src,tables", metavar="src,tables",
                   help="comma list of src (ex/src.txt) and/or tables (ex/tables.json); default both")
    p.add_argument("--lines", metavar="REGEX",
                   help="only src.txt lines matching REGEX are swept (e.g. ^> for symbol explanations)")
    p.add_argument("--skip", metavar="REGEX", help="src.txt lines matching REGEX are not swept")
    p.add_argument("--ignore-case", action="store_true", help="compile the pattern with re.I")
    p.add_argument("--context", type=int, default=30, metavar="N",
                   help="characters of context each side in the listing (default 30)")
    p.add_argument("--limit", type=int, default=200, metavar="N",
                   help="max hits printed (default 200; the count is always complete)")
    return p.parse_args()


def parse_select(text):
    """'1,4-7' -> {1, 4, 5, 6, 7}."""
    out = set()
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        m = re.fullmatch(r"(\d+)\s*-\s*(\d+)", part)
        if m:
            first, last = int(m.group(1)), int(m.group(2))
            if first > last:
                sys.exit(f"bad --select range: {part}")
            out.update(range(first, last + 1))
        elif part.isdigit():
            out.add(int(part))
        else:
            sys.exit(f"bad --select entry: {part}")
    if not out:
        sys.exit("--select is empty")
    return out


def src_hits(path, rx, repl, lines_rx, skip_rx):
    """Hits in ex/src.txt, in line and position order (numbers are set by main)."""
    hits = []
    for ln, line in enumerate(read_lines(path), 1):
        body, _ = split_ending(line)
        if lines_rx is not None and not lines_rx.search(body):
            continue
        if skip_rx is not None and skip_rx.search(body):
            continue
        for m in rx.finditer(body):
            old, new = m.group(0), m.expand(repl)
            if new == old:
                continue
            hits.append(Hit(0, SRC, ln, m.start(), m.end(), old, new, body))
    return hits


def table_hits(data, rx, repl):
    """Hits in the paragraph texts of ex/tables.json, in file order (numbers are set by main)."""
    hits = []
    for key, table in data.items():
        if not isinstance(table, dict):
            continue
        for ci, cell in enumerate(table.get("cells") or []):
            if not isinstance(cell, dict):
                continue
            where = f"{key} r{cell.get('r0', '?')}c{cell.get('c0', '?')}"
            for pi, para in enumerate(cell.get("paras") or []):
                text = para.get("t") if isinstance(para, dict) else None
                if not isinstance(text, str):
                    continue
                for m in rx.finditer(text):
                    old, new = m.group(0), m.expand(repl)
                    if new == old:
                        continue
                    hits.append(Hit(0, TABLES, where, m.start(), m.end(), old, new, text,
                                    key, ci, pi))
    return hits


def show(hit, ctx):
    """One listing line for a hit: number, location, context around old -> new."""
    def esc(text):
        return text.replace("\r\n", "⏎").replace("\n", "⏎").replace("\r", "⏎")

    left = hit.text[max(0, hit.start - ctx):hit.start]
    right = hit.text[hit.end:hit.end + ctx]
    return (f"{hit.n:>4}  {hit.loc}:{hit.where}  "
            f"…{esc(left)}[{esc(hit.old)}→{esc(hit.new)}]{esc(right)}…")


def apply_src(path, hits):
    """Replace the given hits in ex/src.txt, right to left so the offsets stay valid."""
    lines = read_lines(path)
    by_line = {}
    for h in hits:
        by_line.setdefault(h.where, []).append(h)
    for ln, group in by_line.items():
        body, ending = split_ending(lines[ln - 1])
        for h in sorted(group, key=lambda h: h.start, reverse=True):
            body = body[:h.start] + h.new + body[h.end:]
        lines[ln - 1] = body + ending
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("".join(lines))


def apply_tables(path, data, hits):
    """Replace the given hits in the paragraph texts of ex/tables.json and write it back."""
    by_para = {}
    for h in hits:
        by_para.setdefault((h.key, h.ci, h.pi), []).append(h)
    for (key, ci, pi), group in by_para.items():
        para = data[key]["cells"][ci]["paras"][pi]
        text = para["t"]
        for h in sorted(group, key=lambda h: h.start, reverse=True):
            text = text[:h.start] + h.new + text[h.end:]
        para["t"] = text
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def main():
    args = parse_args()
    flags = re.M | (re.I if args.ignore_case else 0)
    rx = compile_rx(args.pattern, flags, "pattern")
    if args.literal:   # only the backslash is special in a template
        args.replacement = args.replacement.replace("\\", "\\\\")
    try:
        rx.sub(args.replacement, "")
    except re.error as e:
        sys.exit(f"bad replacement: {e} (a backslash is written \\\\ in a template; "
                 "or add --literal to take the replacement as plain text)")
    lines_rx = compile_rx(args.lines, 0, "--lines pattern") if args.lines else None
    skip_rx = compile_rx(args.skip, 0, "--skip pattern") if args.skip else None
    names = [n.strip() for n in args.files.split(",") if n.strip()]
    for name in names:
        if name not in ("src", "tables"):
            sys.exit(f"bad --files entry: {name} (use src, tables)")

    src_path, tables_path = path_of(SRC), path_of(TABLES)
    src_list, tab_list, data = [], [], None
    if "src" in names:
        if os.path.exists(src_path):
            src_list = src_hits(src_path, rx, args.replacement, lines_rx, skip_rx)
        else:
            print(f"note: {SRC} not found, skipped")
    if "tables" in names:
        if os.path.exists(tables_path):
            with open(tables_path, encoding="utf-8") as f:
                data = json.load(f)
            tab_list = table_hits(data, rx, args.replacement)
        else:
            print(f"note: {TABLES} not found, skipped")

    hits = [h._replace(n=i) for i, h in enumerate(src_list + tab_list, 1)]
    total = len(hits)
    selected = parse_select(args.select) if args.select else None
    if selected is not None:
        for n in sorted(selected):
            if not 1 <= n <= total:
                sys.exit(f"no hit number {n} (hits: 1-{total})")

    shown = [h for h in hits if selected is None or h.n in selected]
    limit = max(0, args.limit)
    for h in shown[:limit]:
        print(show(h, args.context))
    if len(shown) > limit:
        print(f"... {len(shown) - limit} more hits not shown")
    print(f"hits: {total} (src.txt {len(src_list)}, tables.json {len(tab_list)})")

    if not args.apply:
        print("dry run: nothing written. Rerun with --apply (or --apply --select 1,3-5) to write.")
        return

    src_sel = [h for h in shown if h.loc == SRC]
    tab_sel = [h for h in shown if h.loc == TABLES]
    backups = []
    if src_sel:
        shutil.copyfile(src_path, src_path + ".bak-sweep")
        backups.append(SRC + ".bak-sweep")
        apply_src(src_path, src_sel)
    if tab_sel:
        shutil.copyfile(tables_path, tables_path + ".bak-sweep")
        backups.append(TABLES + ".bak-sweep")
        apply_tables(tables_path, data, tab_sel)

    log_path = path_of(LOG)
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    stamp = datetime.datetime.now().isoformat(timespec="seconds")
    sel_text = "all" if selected is None else ",".join(str(n) for n in sorted(selected))
    with open(log_path, "a", encoding="utf-8") as f:
        f.write("\t".join([stamp, repr(args.pattern), repr(args.replacement),
                           f"applied {len(shown)} of {total}", sel_text]) + "\n")

    backup = ", ".join(backups) if backups else "none (no file changed)"
    print(f"applied {len(shown)} hits: {SRC} {len(src_sel)}, {TABLES} {len(tab_sel)}; "
          f"backup {backup}; logged in {LOG}")
    print(REMINDER)


if __name__ == "__main__":
    main()
