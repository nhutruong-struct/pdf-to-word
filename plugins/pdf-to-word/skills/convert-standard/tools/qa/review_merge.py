"""Merge the reports of a review split by page range into one REVIEW_REPORT.md.

usage: venv/bin/python qa/review_merge.py
Reads REVIEW_REPORT.part<k>.md (k = 1, 2, …) in the work folder, written by reviewers that each
took a page range (review-standard --pages A-B --part k), and writes REVIEW_REPORT.md:
- sections with the same heading are merged, in the order they first appear;
- the numbered rows of a section whose heading starts with (a), (b) or (c) go into one table,
  renumbered 1, 2, …; the other lines of that section follow under "Part k";
- every other section (Summary, Layout, Conclusion for each REVIEW line…) keeps each part's text
  under "### Part k (pages A–B)".
Mechanical only: no row is changed or dropped, so the Coordinator may run it.  It overwrites
REVIEW_REPORT.md only if that file is missing or was written by this script; rerun it after
every re-check of a part.  Then run qa/gate.py 5.
"""
import glob, os, re, sys

S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARK = "<!-- merged by qa/review_merge.py: edit the part files, then merge again -->"
ROW = re.compile(r"^\|\s*\d+\s*\|")
SEP = re.compile(r"^\|[\s:|-]+\|\s*$")
KEYS = ("(a)", "(b)", "(c)")


def parse(text):
    """(title, preamble lines, [(heading, body lines)])."""
    title, pre, secs = "", [], []
    for line in text.splitlines():
        if line.startswith("## "):
            secs.append((line[3:].strip(), []))
        elif secs:
            secs[-1][1].append(line)
        elif line.startswith("# ") and not title:
            title = line[2:].strip()
        else:
            pre.append(line)
    return title, pre, secs


def strip_blank(lines):
    while lines and not lines[0].strip():
        lines = lines[1:]
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    return lines


files = [f for f in glob.glob(os.path.join(S, "REVIEW_REPORT.part*.md")) if re.search(r"part\d+\.md$", f)]
files.sort(key=lambda f: int(re.search(r"part(\d+)\.md$", f).group(1)))
if not files:
    sys.exit("no REVIEW_REPORT.part<k>.md in the work folder")
out_path = os.path.join(S, "REVIEW_REPORT.md")
if os.path.exists(out_path) and MARK not in open(out_path, encoding="utf-8").read():
    sys.exit("REVIEW_REPORT.md exists and was not written by review_merge.py: move it away first")

parts = []
for f in files:
    k = re.search(r"part(\d+)\.md$", f).group(1)
    title, pre, secs = parse(open(f, encoding="utf-8").read())
    m = re.search(r"pages?\s+(\d+\s*[–-]\s*\d+)", title)
    label = f"Part {k}" + (f" (pages {m.group(1)})" if m else "")
    parts.append((label, title, pre, secs))

doc = re.split(r"\s+–\s+part\s+\d+", parts[0][1], flags=re.I)[0] or "Review report"
out = [f"# {doc} – merged from {len(parts)} parts", MARK, ""]
for label, title, pre, _ in parts:
    out.append(f"- {label}: {title}")
    out += [l for l in strip_blank(pre)]
headings = []   # in order of first appearance, part 1 first; the same heading text merges
for _, _, _, secs in parts:
    for h, _ in secs:
        if h not in headings:
            headings.append(h)
for h in headings:
    out += ["", f"## {h}"]
    bodies = [(label, [b for hh, b in secs if hh == h]) for label, _, _, secs in parts]
    bodies = [(label, [l for b in bs for l in b]) for label, bs in bodies]
    if h.startswith(KEYS):   # one table, rows renumbered; other lines after it, by part
        head, rows, rest = [], [], []
        for label, body in bodies:
            lines = [l for l in body if l.strip()]
            for i, l in enumerate(lines):
                if ROW.match(l):
                    rows.append(l)
                elif l.startswith("|") and (SEP.match(l) or (i + 1 < len(lines) and SEP.match(lines[i + 1]))):
                    if len(head) < 2 and (not head or SEP.match(l)):
                        head.append(l)   # header and separator of the first part that has them
                else:
                    rest.append((label, l))
        if rows:
            out += head
            out += [ROW.sub(f"| {n} |", r, count=1) for n, r in enumerate(rows, 1)]
        last = None
        for label, l in rest:
            if label != last:
                out += ["", f"{label}:"]
                last = label
            out.append(l)
    else:
        for label, body in bodies:
            if strip_blank(body):
                out += ["", f"### {label}", *strip_blank(body)]
open(out_path, "w", encoding="utf-8").write("\n".join(out).rstrip() + "\n")
print(f"REVIEW_REPORT.md: {len(parts)} parts merged")
