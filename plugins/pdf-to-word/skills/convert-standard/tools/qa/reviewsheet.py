"""Review sheets: each place to check cropped from src.pdf (left) beside the same place in the
built PDF (right), eight per image, written to qa/rv00.png, qa/rv01.png, ...

usage: reviewsheet.py out.pdf [ITEMS] [--ids r1a2b3c,r4d5e6f] [--pages A-B] [--per 8]
                              [--dpi 100] [--prefix qa/rv]

- out.pdf is the built PDF (relative to the work folder or absolute); the source is always
  src.pdf.  ITEMS is a text file of places (default qa/out/textdiff.txt, or
  textdiff.<suffix>.txt with QA_OUT_SUFFIX set; `-` for stdin); other lines are ignored, so
  a whole textdiff output can be passed.  Two kinds of line are read:
  `REVIEW p<page> ...<ctx> | SRC: <src> | OUT: <out> [r1a2b3c]`, labelled with its id, and
  `p<page> | <source text> [| <output text>] [# <label>]`, labelled with the text after `#`
  (else `p<page>-<n>`).  --ids keeps only REVIEW items with those ids, --pages only items whose
  source page is in A-B.
- A place is found by voting: every target token votes for the start position where it would
  sit, votes are smoothed over +-2 tokens, and the best start wins when it reaches 40 % of the
  target (2 votes minimum, 1 for a single token).  The source is searched on the item's page and
  its neighbours, the output on every page, preferring pages near where the source page maps
  to (the median page offset of the last confident matches; before the first one, the page's
  share of the source pages, counted from the lane's first page in a lane, whose out.pdf holds
  only its own part).
- The source's running header and page number are dropped, on landscape pages too (by their
  text near the page edge, see stdcfg.in_header_footer), so a place is never matched to them.
- At the default 100 dpi an image is about 1500 px wide, which a model reads without
  downscaling.
- A place not found on a side gets a red strip instead of its crop; both are listed at the end.
  Each image is printed with its labels, then the places not found, then
  `places: <n>, images: <m>`.
"""
import argparse
import glob
import math
import os
import re
import sys
import unicodedata
from collections import Counter

import fitz

S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(S, "scripts"))
import stdcfg
sys.path.insert(0, os.path.join(S, "qa"))
from outfile import out_name

CFG = stdcfg.load()

TOK = re.compile(r"\d+(?:,\d+)*|[A-Za-zÀ-ỹđĐ]+")
GREEK = re.compile("[\u0370-\u03ff]")
REVIEW = re.compile(r"^REVIEW p(\d+) \.\.\.(.*?) \| SRC: (.*?) \| OUT: (.*?) \[(r[0-9a-f]{6})\]\s*$")
PLACE = re.compile(r"^p(\d+)\s*\|")
PAGES = re.compile(r"\s*(\d+)\s*-\s*(\d+)\s*")


def toks(t):
    """Lowercase NFC tokens of a text, without single letters and Greek letters (as textdiff.py)."""
    t = unicodedata.normalize("NFC", t)
    return [w.lower() for w in TOK.findall(t)
            if not (len(w) == 1 and w.isalpha()) and not GREEK.search(w)]


def ascii_label(text):
    """Label text with every non-ASCII character replaced by '?' (sheet labels use helv)."""
    return "".join(c if ord(c) < 128 else "?" for c in text)


def parse_items(lines):
    """Places to check, in file order: dicts with label, page (1-based), src/out tokens, rid."""
    items = []
    for line in lines:
        line = line.rstrip("\r\n")
        m = REVIEW.match(line)
        if m:
            page, ctx, src, out, rid = m.groups()
            items.append({"label": rid, "page": int(page),
                          "src": toks(ctx + " " + src), "out": toks(ctx + " " + out),
                          "rid": rid})
            continue
        m = PLACE.match(line)
        if not m:
            continue
        page = int(m.group(1))
        body = line[m.end():]
        label = None
        if "#" in body:
            body, label = body.split("#", 1)
            label = ascii_label(label.strip())
        parts = body.split("|", 2)
        src_text = parts[0].strip()
        out_text = parts[1].strip() if len(parts) > 1 else ""
        src = toks(src_text)
        out = toks(out_text) if out_text else list(src)
        items.append({"label": label or f"p{page}-{len(items) + 1}", "page": page,
                      "src": src, "out": out, "rid": None})
    return items


_WORDS = {}


def page_tokens(doc, pno, drop_header=False):
    """[(token, Rect)] of page pno (0-based), cached; the source drops header and footer words."""
    key = (id(doc), pno, drop_header)
    if key not in _WORDS:
        page = doc[pno]
        words = []
        for x0, y0, x1, y1, word, *_rest in page.get_text("words"):
            if drop_header and stdcfg.in_header_footer(CFG, page, (x0, y0, x1, y1), word, pno + 1):
                continue
            r = fitz.Rect(x0, y0, x1, y1)
            for tok in toks(word):
                words.append((tok, r))
        _WORDS[key] = words
    return _WORDS[key]


def build_index(doc, pages, drop_header=False):
    """token -> [(page index, position)] over the given pages."""
    index = {}
    for pno in pages:
        for k, (tok, _r) in enumerate(page_tokens(doc, pno, drop_header)):
            index.setdefault(tok, []).append((pno, k))
    return index


def locate(doc, target, pages, expect, drop_header=False, index=None, penalty=0.0):
    """(page index, Rect) of the best match of the target tokens, or None.

    Every target token votes for the start position it would sit at; votes are smoothed over
    +-2 tokens and the best start wins when it reaches 40 % of the target (2 votes minimum,
    1 for a single token).  Among those, a start loses `penalty` votes per page away from expect;
    ties go to the page closest to expect, then to the start with the most unsmoothed votes (the
    smoothing gives the starts up to 2 tokens off the same score), then to the smallest start.  Returns (page, Rect,
    votes / target length).
    """
    if not target:
        return None
    pages = list(pages)
    if index is None:
        index = build_index(doc, pages, drop_header)
    allowed = set(pages)
    votes = Counter()
    for j, tok in enumerate(target):
        for pno, k in index.get(tok, ()):
            if pno in allowed:
                votes[(pno, k - j)] += 1
    if not votes:
        return None
    scores = Counter()
    for (pno, s), v in votes.items():
        for d in range(-2, 3):
            scores[(pno, s + d)] += v
    need = 1 if len(target) == 1 else max(2, math.ceil(0.4 * len(target)))
    best = None
    for (pno, s), sc in scores.items():
        if sc < need:
            continue
        key = (-(sc - penalty * abs(pno - expect)), abs(pno - expect), -votes.get((pno, s), 0), s)
        if best is None or key < best[0]:
            best = (key, pno, s, sc)
    if best is None:
        return None
    _, pno, s, sc = best
    wanted = set(target)
    words = page_tokens(doc, pno, drop_header)
    rects = [r for tok, r in words[max(0, s):s + len(target)] if tok in wanted]
    if not rects:
        return None
    r = rects[0]
    for other in rects[1:]:
        r = r | other
    return pno, r, sc / len(target)


def crop_rect(page, r):
    """Crop around a matched Rect: the text width, 14 pt above and below, at most 120 pt tall."""
    left = 36.0
    right = max(left + 1.0, page.rect.width - 36.0)
    top = r.y0 - 14
    bottom = min(r.y1 + 14, top + 120)
    crop = fitz.Rect(left, top, right, bottom) & page.rect
    if crop.width <= 0 or crop.height <= 0:
        crop = fitz.Rect(left, page.rect.y0, right, page.rect.y0 + 1) & page.rect
    return crop


def draw_sheet(group, path, dpi):
    """Write one sheet: for each place a label line, then the source crop left, output right."""
    heights = []
    for it in group:
        hs = []
        for side in ("src", "out"):
            hit = it[side]
            if hit is None:
                hs.append(20.0)
            else:
                crop = hit[2]
                hs.append(535.0 * crop.height / crop.width if crop.width else 20.0)
        heights.append(max(hs))
    height = sum(12.0 + h + 8.0 for h in heights) + 4.0
    sheet = fitz.open()
    page = sheet.new_page(width=1100, height=height)
    y = 0.0
    for k, (it, row_h) in enumerate(zip(group, heights)):
        sp = it["src"][1] + 1 if it["src"] else "-"
        op = it["out"][1] + 1 if it["out"] else "-"
        page.insert_text((10, y + 9), f"{ascii_label(it['label'])}  src p{sp} | out p{op}",
                         fontsize=8, fontname="helv")
        top = y + 12
        for side, x in (("src", 10.0), ("out", 555.0)):
            hit = it[side]
            if hit is None:
                rect = fitz.Rect(x, top, x + 535, top + 20)
                page.draw_rect(rect, color=(1, 0, 0), fill=(1, 0.9, 0.9))
                page.insert_text((x + 4, top + 14), "not found", fontsize=8, fontname="helv")
                continue
            doc, pno, crop = hit
            h = 535.0 * crop.height / crop.width if crop.width else 20.0
            page.show_pdf_page(fitz.Rect(x, top, x + 535, top + h), doc, pno, clip=crop)
        y = top + row_h
        if k + 1 < len(group):
            page.draw_line(fitz.Point(10, y + 4), fitz.Point(1090, y + 4),
                           color=(0.7, 0.7, 0.7), width=0.5)
        y += 8
    page.get_pixmap(dpi=dpi).save(path)


def main():
    ap = argparse.ArgumentParser(description="Build review sheets: source crop beside output crop.")
    ap.add_argument("out", help="built PDF, relative to the work folder or absolute")
    ap.add_argument("items", nargs="?", default=None,
                    help="file of places (default qa/out/textdiff.txt, `-` for stdin)")
    ap.add_argument("--ids", default=None, help="keep only REVIEW items with these ids")
    ap.add_argument("--pages", default=None, help="keep only items whose source page is in A-B")
    ap.add_argument("--per", type=int, default=8, help="places per image (default 8)")
    ap.add_argument("--dpi", type=int, default=100, help="render resolution (default 100: about 1500 px wide)")
    ap.add_argument("--prefix", default="qa/rv", help="output path prefix (default qa/rv)")
    args = ap.parse_args()

    def resolve(path):
        return path if os.path.isabs(path) else os.path.join(S, path)

    if args.items is None:
        rel = f"qa/out/{out_name('textdiff')}.txt"   # QA_OUT_SUFFIX picks a parallel reviewer's file
        path = os.path.join(S, rel)
        if not os.path.exists(path):
            sys.exit(f"no {rel}: run qa/textdiff.py out_f.docx first, or pass a file of places")
        lines = open(path, encoding="utf-8").readlines()
    elif args.items == "-":
        lines = sys.stdin.readlines()
    else:
        lines = open(resolve(args.items), encoding="utf-8").readlines()

    items = parse_items(lines)
    if args.ids:
        ids = {x.strip() for x in args.ids.split(",") if x.strip()}
        items = [it for it in items if it["rid"] in ids]   # generic places carry no id
    if args.pages:
        m = PAGES.fullmatch(args.pages)
        if not m:
            sys.exit(f"--pages wants A-B, got {args.pages!r}")
        lo, hi = int(m.group(1)), int(m.group(2))
        items = [it for it in items if lo <= it["page"] <= hi]
    if not items:
        print("places: 0")
        return

    src = fitz.open(os.path.join(S, "src.pdf"))
    out = fitz.open(resolve(args.out))
    out_index = build_index(out, range(len(out)), False)
    src_pages, out_pages = len(src), len(out)
    lane = stdcfg.lane()   # in a lane, out.pdf holds only source pages A..B
    first = lane["pages"][0] if lane else 1
    span = ((lane["pages"][1] or src_pages) if lane else src_pages) - first + 1

    places, missing_src, missing_out = [], [], []
    offsets = []   # source page - output page of confident matches: where the next place should be
    for it in items:
        page = it["page"]
        cand = range(max(0, page - 2), min(src_pages, page + 1))   # 1-based page-1 .. page+1
        src_hit = locate(src, it["src"], cand, page - 1, drop_header=True)
        if offsets:
            expect = page - 1 - sorted(offsets[-15:])[len(offsets[-15:]) // 2]
        else:
            expect = round((page - first + 1) * out_pages / span) - 1 if span > 0 else 0
        expect = min(max(expect, 0), out_pages - 1)
        out_hit = locate(out, it["out"], range(out_pages), expect, index=out_index, penalty=0.5)
        if src_hit and out_hit and out_hit[2] >= 0.7:
            offsets.append(src_hit[0] - out_hit[0])
        place = {"label": it["label"], "src": None, "out": None}
        if src_hit:
            pno, r, _ = src_hit
            place["src"] = (src, pno, crop_rect(src[pno], r))
        else:
            missing_src.append(it["label"])
        if out_hit:
            pno, r, _ = out_hit
            place["out"] = (out, pno, crop_rect(out[pno], r))
        else:
            missing_out.append(it["label"])
        places.append(place)

    prefix = resolve(args.prefix)
    for old in glob.glob(prefix + "[0-9][0-9].png"):
        os.remove(old)

    per = max(1, args.per)
    images = 0
    for g in range(0, len(places), per):
        group = places[g:g + per]
        name = f"{args.prefix}{g // per:02d}.png"
        draw_sheet(group, resolve(name), args.dpi)
        print(f"{name}: " + ", ".join(p["label"] for p in group))
        images += 1
    if missing_src:
        print("not found in src.pdf: " + ", ".join(missing_src))
    if missing_out:
        print("not found in out.pdf: " + ", ".join(missing_out))
    print(f"places: {len(places)}, images: {images}")


if __name__ == "__main__":
    main()
