"""Wrapped lines left unjoined in ex/src.txt: a line that ends without closing punctuation,
followed by a line that starts with a lowercase letter, a digit or `$`, or with a reference to a
table, figure or appendix ("Bảng F.1 thì …", "Hình 3 …", "Phụ lục B …": a sentence that wrapped
before the reference; a caption is a `CAP` line and never counts).

usage: wraps.py [ex/src.txt] [--all]   (path relative to the work folder or absolute)
A source paragraph that wraps onto the next PDF line must be one src.txt line.  Left as two lines,
it becomes two paragraphs (or a NOTE line and a plain one), and no other check sees it:
textdiff.py ignores paragraph breaks and type style.  Example (synthetic):
    NOTE CHÚ THÍCH: Giá trị lấy theo
    bảng 5 khi không có số liệu.
Prefixes `NOTE `, `> `, `>> `, `>>> ` are read through, so "NOTE + plain line" and the reverse are
found.  Directive lines (`@…`, `CAP`, `#`, `TERM…`, `SYM`, `LEG…`, `%%`), `@GRID` blocks and lines
starting with a bold clause number (`**7.2.1**`) are skipped.
Each line: the start of the second line as a Python literal (the key for gate_accept "wraps"),
the line number, the end of the first line and the start of the second.
Last line: "unjoined: n".  Never changes a file.
"""
import os, re, sys

S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import outfile  # full output to qa/out/wraps.txt; --all prints it all
outfile.capture("wraps", lambda l: l.startswith(("'", '"')), lambda l: l.startswith("unjoined:"))

DIRECTIVE = ("@", "CAP ", "#", "TERM", "SYM ", "LEG", "%%")
PREFIX = re.compile(r"^(NOTE |>{1,3} )")
CLAUSE = re.compile(r"^\*\*\d+(\.\d+)*\*\*")
CLOSING = ".:;!?"
REF = re.compile(r"(Bảng|Hình|Phụ lục)\s+[A-Z]?\.?\d")   # Vietnamese keywords: data, never translate
KEY = 30   # characters of the second line used as its key


def key(line):
    """The gate_accept "wraps" key of a second line: its first KEY characters, prefix removed."""
    return PREFIX.sub("", line).strip()[:KEY]


def ends_open(line):
    """True if the line (prefix, bold markers and a closing `$` removed) ends without closing punctuation."""
    t = re.sub(r"[*\s]+$", "", PREFIX.sub("", line))
    if t.endswith("$"):
        t = t[:-1].rstrip()
    return bool(t) and t[-1] not in CLOSING


def starts_low(line):
    """True if the line (prefix and bold markers removed) starts with a lowercase letter, a digit or `$`."""
    t = PREFIX.sub("", line)
    if CLAUSE.match(t):
        return False
    t = t.lstrip("*")
    return bool(t) and (t[0].islower() or t[0].isdigit() or t[0] == "$" or REF.match(t) is not None)


def find(lines):
    """[(line number of the first line, first line, second line)]."""
    hits, prev, grid = [], None, False
    for n, line in enumerate(lines, 1):
        if line.startswith("@GRID"):
            grid = True
        if grid:
            grid = not line.startswith("@ENDGRID")
            prev = None
            continue
        if not line.strip() or line.startswith(DIRECTIVE):
            prev = None
            continue
        if prev and ends_open(prev[1]) and starts_low(line):
            hits.append((prev[0], prev[1], line))
        prev = (n, line)
    return hits


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else "ex/src.txt"
    path = path if os.path.isabs(path) else os.path.join(S, path)
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    hits = find(lines)
    for n, first, second in hits:
        print(f"{key(second)!r:34} L{n}  …{first.rstrip()[-40:]}  ⏎  {second[:50]}")
    print(f"unjoined: {len(hits)}")


main()
