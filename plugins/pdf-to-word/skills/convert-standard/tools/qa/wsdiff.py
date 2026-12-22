"""Spacing diff: the visible spaces of the source PDF against those of the built PDF.

usage: wsdiff.py out.pdf [--all]
Prints the SPACE lines and a count; every line is in qa/out/wsdiff.txt (--all prints them all).

textdiff.py compares words and ignores spaces and punctuation, so a space the build adds or loses
passes it: "(1)P" set as "(1) P", "k=1" set as "k = 1", a tab inside a symbol of the symbol list.
This check reads both PDFs the same way, from the glyph positions, not from the text layer's
space characters (which a PDF often leaves out): two glyphs on one line belong to one token unless
the gap between them is at least GAP times the font size.  It then aligns the two token lists and
reports every place where the characters are the same on both sides and only the spaces differ:

  SPACE p<page> ...<context> | SRC: <tokens> | OUT: <tokens> [<key>]

<key> is the source text with "·" for each space, as gate_accept "spacing source" takes it.
Places that differ in their characters (a lost word, a retyped symbol) are textdiff.py's job.

Source side: the body pages from first_body_page, without the running header and page number,
without figures (`@FIG` rectangles), tables and equation rectangles that hold no prose (as in
textdiff.py), and, in a lane (lane.json), only the lane's part.  Symbol-font letters are read as
Greek (Symbol "a" is "α").  Output side: every page of out.pdf without its header and footer band;
the cover, foreword and table of contents find no partner and are not reported.
"""
import json
import os
import re
import sys
import unicodedata
import difflib

import fitz

S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(S, "scripts"))
import stdcfg  # noqa: E402
import outfile  # noqa: E402

CFG = stdcfg.load()
outfile.capture("wsdiff", lambda l: l.startswith("SPACE"), lambda l: l.startswith("spacing places"))
GAP = 0.18            # a gap of at least this many font sizes between two glyphs is a space
EDGE = 0.075          # output pages: header and footer bands, as a share of the page height
PROSE_MIN = 3
SYMBOL = dict(zip("abgdezhqiklmnxprstufcywjJDFGLPQSWY", "αβγδεζηθικλμνξπρστυφχψωϕϑΔΦΓΛΠΘΣΩΨ"))


def prose(text):
    return len(re.findall(r"[A-Za-zÀ-ỹđĐ]{2,}", re.sub("[Ͱ-Ͽ]", " ", text))) >= PROSE_MIN


def line_tokens(line):
    """Tokens of one PDF line from its glyph positions: [(text, x0)]."""
    chars, space = [], False
    for sp in line["spans"]:
        sym = "Symbol" in sp["font"]
        for ch in sp["chars"]:
            c = ch["c"]
            if not c.strip():
                space = True     # a space character the PDF does have is a space too
                continue
            if sym:
                c = SYMBOL.get(c, c)
            chars.append((c, ch["bbox"][0], ch["bbox"][2], sp["size"], space))
            space = False
    toks, cur, last = [], "", None
    for c, x0, x1, size, sp_before in chars:
        if cur and (sp_before or x0 - last > GAP * size):
            toks.append(cur)
            cur = ""
        cur += c
        last = x1 if last is None else max(last, x1)
    if cur:
        toks.append(cur)
    return [unicodedata.normalize("NFC", t) for t in toks]


def add_line(toks, line):
    """Append the tokens of one line; a token that ends the previous line with a hyphen ("1992-")
    and the first token of this line are one token: Word and the source break lines at hyphens
    in different places.  Returns the number of tokens added."""
    n = len(toks)
    if line and toks and toks[-1].endswith(("-", "‐")) and toks[-1] not in ("-", "‐"):
        toks[-1] += line[0]
        line = line[1:]
    toks.extend(line)
    return len(toks) - n


def source_tokens():
    rects = json.load(open(os.path.join(S, "ex/rects.json"), encoding="utf-8"))
    src_txt = open(os.path.join(S, "ex/src.txt"), encoding="utf-8").read()
    figs = set(re.findall(r"^@FIG (\S+)", src_txt, re.M)) | set(re.findall(r"\{img (\S+)", src_txt))
    excl, eqr = {}, {}
    for name, (pno, x0, y0, x1, y1) in rects.items():
        (excl if name in figs else eqr).setdefault(pno, []).append(fitz.Rect(x0, y0, x1, y1))
    toks, where = [], []
    for i, p in enumerate(fitz.open(os.path.join(S, "src.pdf"))):
        pno = i + 1
        if pno < int(CFG["first_body_page"]) or not stdcfg.lane_has_page(pno):
            continue
        skip = list(excl.get(pno, []))
        try:
            skip += [fitz.Rect(tb.bbox) for tb in p.find_tables().tables]
        except Exception:
            pass
        for b in p.get_text("rawdict")["blocks"]:
            for l in b.get("lines", []):
                bb = fitz.Rect(l["bbox"])
                text = "".join(c["c"] for sp in l["spans"] for c in sp["chars"])
                if stdcfg.in_header_footer(CFG, p, bb, text, pno) or not stdcfg.in_lane(pno, bb.y0):
                    continue
                inside = lambda rs: any(r.intersects(bb) and (r & bb).get_area() > 0.5 * bb.get_area() for r in rs)
                if inside(skip) or (inside(eqr.get(pno, [])) and not prose(text)):
                    continue
                where += [pno] * add_line(toks, line_tokens(l))
    return toks, where


def output_tokens(path):
    toks = []
    for p in fitz.open(path):
        h = p.rect.height
        for b in p.get_text("rawdict")["blocks"]:
            for l in b.get("lines", []):
                if l["bbox"][3] < EDGE * h or l["bbox"][1] > (1 - EDGE) * h:
                    continue
                add_line(toks, line_tokens(l))
    return toks


def main():
    out_pdf = os.path.join(S, sys.argv[1])
    a, where = source_tokens()
    b = output_tokens(out_pdf)
    accept = CFG.get("gate_accept", {}).get("spacing source", {})
    places = accepted = 0
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    for tag, a0, a1, b0, b1 in sm.get_opcodes():
        if tag == "equal" or a0 == a1 or b0 == b1:
            continue
        sa, sb = a[a0:a1], b[b0:b1]
        if "".join(sa) != "".join(sb) or len(sa) > 12:
            continue   # the characters differ, or a long stretch: textdiff.py's job
        key = "·".join(sa)
        if key in accept:
            accepted += 1
            continue
        places += 1
        ctx = " ".join(a[max(0, a0 - 4):a0])
        print(f"SPACE p{where[a0]} ...{ctx[-60:]} | SRC: {' '.join(sa)} | OUT: {' '.join(sb)} [{key}]")
    print(f"spacing places: {places} (accepted {accepted})")


main()
