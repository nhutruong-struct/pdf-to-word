"""List markers of ex/src.txt against the built document: each list item must keep its marker.

usage: listmarks.py out_f.docx [ex/src.txt] [--all]   (paths relative to the work folder or absolute)
A list item is a src.txt line that starts with a marker and a space (`− …`, `– …`, `- …`, `• …`,
`a) …`, `1) …`), outside `@GRID` blocks; the build sets it as a paragraph that starts with the
marker and a tab.  textdiff.py compares words and numbers only, so a marker printed as another
sign ("−" set as "–") would pass it unseen.  Items are paired in order.
Each line: the src.txt line number, both markers as code points, and the start of the item.
Last line: "differences: n".  Never changes a file.
"""
import os, re, sys

S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import outfile  # full output to qa/out/listmarks.txt; --all prints it all
outfile.capture("listmarks", lambda l: l.startswith("L"), lambda l: l.startswith(("differences:", "items:")))

import docx  # noqa: E402

MARK = r"[a-zđ]\)|\d+\)|–|-|−|•"
LIST_RE = re.compile(r"^(%s)\s+(.*)$" % MARK)        # as scripts/build.py reads a list line
DOC_RE = re.compile(r"^(%s)\t" % MARK)               # as scripts/build.py sets it


def cp(mark):
    return " ".join(f"U+{ord(c):04X}" for c in mark) if len(mark) == 1 else mark


def src_items(path):
    items, grid = [], False
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f.read().split("\n"), 1):
            if line.startswith("@GRID"):
                grid = True
            if grid:
                grid = not line.startswith("@ENDGRID")
                continue
            m = LIST_RE.match(line)
            if m:
                items.append((n, m.group(1), m.group(2)))
    return items


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    docx_path, src_path = (args + ["ex/src.txt"])[:2]
    docx_path, src_path = (p if os.path.isabs(p) else os.path.join(S, p) for p in (docx_path, src_path))
    src = src_items(src_path)
    out = [m.group(1) for p in docx.Document(docx_path).paragraphs if (m := DOC_RE.match(p.text))]
    bad = [f"L{n}  src {cp(mk)}  docx {cp(got)}  | {text[:50]}"
           for (n, mk, text), got in zip(src, out) if mk != got]
    if len(src) != len(out):
        first = src[len(out)][0] if len(src) > len(out) else src[-1][0] if src else 0
        bad.append(f"L{first}  item count: src.txt {len(src)}, docx {len(out)} "
                   "(pairs after the first missing or extra item are shifted)")
    for line in bad:
        print(line)
    print(f"items: src.txt {len(src)}, docx {len(out)}")
    print(f"differences: {len(bad)}")


main()
