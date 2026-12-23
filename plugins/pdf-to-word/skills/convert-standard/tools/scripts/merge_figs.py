"""Merge a figure the PDF split into several pieces into one picture cropped from the source page.

usage: merge_figs.py            (run from anywhere; edits ex/src.txt, writes ex/img/m<page>_<n>.png)

standard.json "merge_figs": {"<caption prefix>": option}, e.g. {"Hình D.1": null, "Hình F.15a": "Mặt bằng"}.
For each caption (a continuation caption "(tiếp theo)" / "(kết thúc)" is a figure of its own and
is not matched) the group is the run of lines just above it that belong to the figure: `@FIG`
pieces, `@C` / `> **…**` sub-captions, plain text lines that start with a sub-figure label
("a) …", "(b) …"), `@T` lines, legends (`LEGH`, `LEG`) and notes (`NOTE`).
- The new picture spans the text width of the page, from the top of the first piece (or of the
  option's text, e.g. "Mặt bằng", when the figure starts with a label above the first piece) down
  to just above the first legend or note line, or to just above the caption when there is none.
- In src.txt the lines from the first piece (or the option's start) down to that point become
  one `@FIG` line; legends, notes and the caption stay as text.
- The source rectangle of the new key is added to ex/rects.json.
Rerunning it is harmless: a caption whose group has one `@FIG` only is left as it is.
"""
import json
import os
import re
import sys

import fitz

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EX = ROOT + "/ex"
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import stdcfg

CFG = stdcfg.load()
# lines that belong to a figure; a plain text line counts when it starts with a sub-figure label
# ("a) …", "(b) …"), as when the labels of a split figure are printed as text between its pieces
GROUP = re.compile(r"(@FIG |@C |> \*\*|NOTE |LEGH |LEG |@T |CHÚ DẪN|\d+ – |\(?[a-zđ]\) )")
LEGEND = re.compile(r"(NOTE |LEGH |LEG |CHÚ DẪN)")
MARGIN = 38          # pt kept clear of the page edges


def plain(line):
    """Text of a src.txt line as it is printed: no directive, markup or math delimiters."""
    t = re.sub(r"^(CAP|NOTE|LEGH|LEG|@C|@T|>+)\s+", "", line)
    t = re.sub(r"\$[^$]*\$", " ", t).replace("**", "").replace("*", "")
    return " ".join(t.split())


def find_y(page, text, after):
    """Top of the first occurrence of text (or of its first words) below y=after, or None."""
    words = text.split()
    for n in (len(words), 3, 2, 1):
        probe = " ".join(words[:n])
        if not probe:
            continue
        hits = [b for b in page.search_for(probe) if b.y0 > after]
        if hits:
            return min(hits, key=lambda b: b.y0).y0
    return None


def main():
    rects = json.load(open(EX + "/rects.json", encoding="utf-8"))
    doc = fitz.open(ROOT + "/src.pdf")
    out = open(EX + "/src.txt", encoding="utf-8").read().split("\n")
    for key, opt in CFG["merge_figs"].items():
        cap_re = re.compile(r"^CAP \**" + re.escape(key) + r"(?![\w.])")
        ci = [i for i, l in enumerate(out) if cap_re.match(l) and not re.search(r"\((tiếp theo|kết thúc)\)", l)]
        if len(ci) != 1:
            sys.exit(f"merge_figs.py: {len(ci)} captions start with {key!r} (need exactly 1)")
        i = ci[0]
        j = i
        while j > 0 and GROUP.match(out[j - 1]):
            j -= 1
        figs = [(k, out[k].split()[1]) for k in range(j, i) if out[k].startswith("@FIG ")]
        if len(figs) < 2:
            print(f"{key}: {len(figs)} @FIG piece above the caption, nothing to merge")
            continue
        missing = [f for _, f in figs if f not in rects]
        if missing:
            sys.exit(f"merge_figs.py: {key}: no rectangle in rects.json for {missing}")
        pages = {rects[f][0] for _, f in figs}
        if len(pages) != 1:
            sys.exit(f"merge_figs.py: {key}: pieces on several pages {sorted(pages)}; merge by hand")
        pno = pages.pop()
        page = doc[pno - 1]
        y0 = min(rects[f][2] for _, f in figs)
        start = figs[0][0]
        if opt:
            yo = find_y(page, opt, y0 - 80)
            if yo is None:
                sys.exit(f"merge_figs.py: {key}: start text {opt!r} not found on page {pno}")
            y0 = yo - 3
            start = next((k for k in range(j, figs[0][0] + 1) if opt in out[k]), j)
        stop = next((k for k in range(start, i) if LEGEND.match(out[k]) and k > figs[0][0]), i)
        last_piece = max(rects[f][4] for k, f in figs if k < stop)
        y1 = find_y(page, plain(out[stop]), last_piece - 2)
        if y1 is None:
            y1 = last_piece
            print(f"{key}: {plain(out[stop])[:30]!r} not found below the pieces; cropped at the last piece")
        rect = fitz.Rect(MARGIN + 2, y0 - 1, page.rect.width - MARGIN, y1 - 2)
        n = sum(1 for k in rects if k.startswith(f"m{pno}_")) + 1
        name = f"m{pno}_{n}"
        page.get_pixmap(dpi=300, clip=rect).save(f"{EX}/img/{name}.png")
        rects[name] = [pno, rect.x0, rect.y0, rect.x1, rect.y1]
        later = [f for k, f in figs if k >= stop]
        print(f"{key}: page {pno}, {[round(v) for v in rect]}, {len(figs) - len(later)} pieces -> @FIG {name}"
              + (f"; pieces below the legend left as they are: {later}" if later else ""))
        out[start:stop] = [f"@FIG {name}"]
    open(EX + "/src.txt", "w", encoding="utf-8").write("\n".join(out))
    json.dump(rects, open(EX + "/rects.json", "w", encoding="utf-8"), ensure_ascii=False)


main()
