"""Equation comparison sheets: each ex/eqs.txt equation cropped from src.pdf (top) above the
same equation cropped from the built PDF (bottom), five per image, written to qa/eq00.png, ...

usage: eqsheet.py out.pdf [--pages A-B] [--prefix qa/eq] [--rects FILE.json ...]

- --pages keeps only the equations on source (PDF) pages A to B (all are still located, so the
  output crops do not change); --prefix sets the image names (qa/eq<K>_00.png for a parallel
  reviewer of part K), so two runs never overwrite each other's images.

- eqs.txt lines are `key | (number) | LaTeX`; blank lines and lines starting with `#` are
  skipped, and only the first two `|` split a line, so the LaTeX may contain `|`.
- The source crop is the key's rectangle in ex/rects.json. Every `qa/out/eq-rects*.json` file,
  then each `--rects FILE.json` (repeatable), adds or overrides rectangles, `{"key": [page, x0,
  y0, x1, y1]}` in PDF points as in rects.json: for equations typed from text lines (keys with
  no band), a band split into two keys (`p117_2_b`) or a tighter crop, without editing
  rects.json, which `tabcmp.py` also reads.  `lanes.py join` copies the lanes' files there.
- With --pages, a key with no rectangle is placed by the page in its name (`p117_2_b`: 117).
- A numbered equation is found in the output by its number at the right margin, searching
  forward from the previous one.  Unnumbered equations are taken in src.txt order (`@MATH`
  lines included, so they are not mistaken for one another): each is the display formula (a
  block of lines set only in the math font) from the previous equation on and before the next
  numbered one whose letters best match its LaTeX.  Formulas set close together may share one
  block, and then one crop.
- A key missing from rects.json, or an equation not found in the output, gets a red strip
  instead of its crop; both are listed at the end.
"""
import glob
import json
import os
import re
import sys
import unicodedata
from collections import Counter

import fitz

S = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/"
GREEK = {"alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "varepsilon": "ε", "zeta": "ζ",
         "eta": "η", "theta": "θ", "vartheta": "θ", "kappa": "κ", "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ",
         "pi": "π", "rho": "ρ", "sigma": "σ", "tau": "τ", "upsilon": "υ", "phi": "φ", "varphi": "φ", "chi": "χ",
         "psi": "ψ", "omega": "ω", "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Xi": "Ξ", "Pi": "Π",
         "Sigma": "Σ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω"}


def load_eqs(path):
    eqs = []
    for line in open(path, encoding="utf-8"):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = [x.strip() for x in line.split("|", 2)]
        if len(parts) < 3:
            print(f"eqsheet: skipped, not `key | number | LaTeX`: {line.strip()[:60]}")
            continue
        eqs.append(tuple(parts))
    return eqs


def chars(text):
    """Letters and digits, math alphanumerics folded to plain ones (𝑄 -> Q)."""
    return Counter(c for c in unicodedata.normalize("NFKC", text) if c.isalnum())


def tex_chars(tex):
    tex = re.sub(r"\\([A-Za-z]+)", lambda m: GREEK.get(m.group(1), " "), tex)
    return chars(tex)


_LINES = {}


def page_lines(page):
    """Text lines of a page (cached: every equation searches the same pages)."""
    key = (id(page.parent), page.number)
    if key not in _LINES:
        _LINES[key] = [ln for blk in page.get_text("dict")["blocks"] for ln in blk.get("lines", [])]
    return _LINES[key]


def find_numbered(out, num, start):
    """(page index, Rect) of the line that is exactly the number, at or after start=(page, y)."""
    for exact in (True, False):
        for pi in range(start[0], len(out)):
            hits = []
            for ln in page_lines(out[pi]):
                tx = "".join(sp["text"] for sp in ln["spans"]).replace(" ", "")
                r = fitz.Rect(ln["bbox"])
                if (pi, r.y0) < start or r.x1 <= 500:
                    continue
                if tx == num if exact else tx.endswith(num):
                    hits.append(r)
            if hits:
                return pi, min(hits, key=lambda r: r.y0)
    return None


def math_blocks(page):
    """Rects of display formulas: runs of lines whose text is all in the math font."""
    rects = []
    for ln in page_lines(page):
        spans = [sp for sp in ln["spans"] if sp["text"].strip()]
        if spans and all("Math" in sp["font"] for sp in spans):
            rects.append((fitz.Rect(ln["bbox"]), "".join(sp["text"] for sp in spans)))
    rects.sort(key=lambda x: x[0].y0)
    blocks = []
    for r, t in rects:
        if blocks and r.y0 < blocks[-1][0].y1:   # overlapping lines: fraction, big brackets
            blocks[-1] = (blocks[-1][0] | r, blocks[-1][1] + t)
        else:
            blocks.append((r, t))
    return blocks


def score(block_text, tex):
    b, t = chars(block_text), tex_chars(tex)
    return sum((b & t).values()) - 0.5 * sum((b - t).values())


def display_items(eqs):
    """Display equations in document order: (key or None, number, LaTeX) for every `@EQ key`
    and `@MATH` line of src.txt; eqs.txt keys src.txt does not use come last."""
    table = {name: (num, tex) for name, num, tex in eqs}
    items, used = [], set()
    for line in open(S + "ex/src.txt", encoding="utf-8"):
        m = re.match(r"@EQ (\S+)", line)
        if m and m.group(1) in table:
            items.append((m.group(1),) + table[m.group(1)])
            used.add(m.group(1))
            continue
        m = re.match(r"@MATH(?:\[[^\]]*\])?\s+(\([^)]*\))?\s*(.*)$", line.rstrip("\n"))
        if m:
            items.append((None, m.group(1) or "", m.group(2)))
    return items + [e for e in eqs if e[0] not in used]


def locate(out, items):
    """(page index, crop Rect) of each item in the output PDF, or None."""
    found = [None] * len(items)
    pos = (0, -1.0)
    for k, (name, num, tex) in enumerate(items):
        if num:
            hit = find_numbered(out, num, pos)
            if hit:
                found[k] = (hit[0], fitz.Rect(40, hit[1].y0 - 30, 560, hit[1].y1 + 30))
                pos = (hit[0], hit[1].y0)
    # unnumbered: in order, each the best-matching display formula after the previous item
    blocks = {}
    after = (0, -1.0)
    for k, (name, num, tex) in enumerate(items):
        if num:
            if found[k]:
                after = (found[k][0], found[k][1].y1 - 30)   # the number line; crops carry 30 pt margins
            continue
        nxt = next((found[j] for j in range(k + 1, len(items)) if found[j] and items[j][1]), None)
        hi = (nxt[0], nxt[1].y0 + 30) if nxt else (len(out), 0.0)
        best = None
        for pi in range(after[0], min(hi[0] + 1, len(out))):
            if pi not in blocks:
                blocks[pi] = math_blocks(out[pi])
            for r, t in blocks[pi]:
                if not after < (pi, r.y0) < hi:
                    continue
                sc = score(t, tex)
                if sc > 0 and (best is None or sc > best[0]):
                    best = (sc, pi, r)
        if best:
            found[k] = (best[1], fitz.Rect(40, best[2].y0 - 8, 560, best[2].y1 + 8))
            after = (best[1], best[2].y0 - 0.01)   # the next item may share this block
    return found


def main():
    args = sys.argv[1:]
    prefix, pages = "qa/eq", None
    if "--prefix" in args:
        i = args.index("--prefix")
        prefix = args[i + 1]
        del args[i:i + 2]
    extra = []
    while "--rects" in args:
        i = args.index("--rects")
        extra.append(args[i + 1])
        del args[i:i + 2]
    if "--pages" in args:
        i = args.index("--pages")
        a, b = (int(x) for x in args[i + 1].split("-"))
        pages = (a, b)
        del args[i:i + 2]
    src = fitz.open(S + "src.pdf")
    out = fitz.open(os.path.join(S, args[0]))
    rects = json.load(open(S + "ex/rects.json", encoding="utf-8"))
    extra = sorted(glob.glob(S + "qa/out/eq-rects*.json")) + extra
    for f in extra:
        rects.update(json.load(open(os.path.join(S, f), encoding="utf-8")))
    eqs = load_eqs(S + "ex/eqs.txt")
    items = display_items(eqs)
    hits = locate(out, items)
    where = {}
    for (name, num, tex), h in zip(items, hits):
        if name is not None and name not in where:
            where[name] = h
    found = [where.get(name) for name, num, tex in eqs]
    pairs, no_rect, not_found = [], [], []
    for k, (name, num, tex) in enumerate(eqs):
        a = b = None
        pno = None
        if name in rects:
            pno, *r = rects[name]
            a = src[pno - 1].get_pixmap(dpi=130, clip=fitz.Rect(r) + (-2, -4, 2, 4))
        else:
            m = re.match(r"[pm](\d+)", name)   # a lane-local or split key: the page in its name
            pno = int(m.group(1)) if m else None
        if pages and pno is not None and not pages[0] <= pno <= pages[1]:
            continue
        if a is None:
            no_rect.append(name)
        if found[k]:
            b = out[found[k][0]].get_pixmap(dpi=130, clip=found[k][1])
        else:
            not_found.append(f"{name} {num}".strip())
        pairs.append((f"{name} {num}".strip(), a, b))
    per = 5
    for g in range(0, len(pairs), per):
        grp = pairs[g:g + per]
        width = max(max(a.width if a else 200, b.width if b else 200) for _, a, b in grp)
        height = sum((a.height if a else 20) + (b.height if b else 20) + 30 for _, a, b in grp)
        o = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, width, height), False)
        o.clear_with(255)
        y = 0
        for lab, a, b in grp:
            for pix in (a, b):
                if pix:
                    pix.set_origin(0, y)
                    o.copy(pix, pix.irect)
                    y += pix.height + 4
                else:   # red strip: no source rect, or not found in the output
                    o.set_rect(fitz.IRect(0, y + 4, 200, y + 16), (255, 0, 0))
                    y += 20
            y += 26
        o.save(os.path.join(S, f"{prefix}{g // per:02d}.png"))
    print(len(pairs))
    if no_rect:
        print("no rect in rects.json" + (" or --rects" if extra else "") + ":", ", ".join(no_rect))
    if not_found:
        print("not found in the output:", ", ".join(not_found))


main()
