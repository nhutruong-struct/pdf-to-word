"""Paragraph breaks: where the source starts a paragraph against where the docx does.

usage: paras.py out_f.docx [--all]
Prints the PARA lines and a count; every line is in qa/out/paras.txt (--all prints them all).

textdiff.py compares the words and ignores paragraph breaks, so a source paragraph split in two in
the docx, or two paragraphs joined into one, passes it (TCVN 1651-2:2018 had two splits, TCVN
4453:1995 three joins, all found only in the phase 7 review).  This check reads the geometry of
the source lines, page by page (left and right text margin, line pitch: the values most lines
share):
- a line CONTINUES the paragraph above when the line above runs to the right margin (a full
  justified line), this one starts at the left margin at the normal line pitch, in the same font
  size, and opens with no list marker, clause number or note label;
- a line STARTS a paragraph when it starts in the text column (at the left margin or a first-line
  indent) under a line of the text column that ends more than 20 % of the text width short of the
  right margin, or that stops before the right margin with more than the normal pitch + 1.5 pt
  between their baselines (a paragraph space: 17.3 against 13.5 pt in TCVN 4453:1995), or that
  lies 1.6 pitches or more above it (a blank line).
Lines that are neither, and lines after a figure, table or equation, are not judged.  So a join is
missed where the source sets no space between paragraphs and the line before the break is nearly
full, and a split where the line above the docx break is not a full line.  The words are
then aligned with the docx paragraphs as in textdiff.py, and every disagreement is printed:

  PARA p<page> SPLIT ...<context> | <start of the line> [<key>]   the docx starts a paragraph inside a source paragraph
  PARA p<page> JOINED ...<context> | <start of the line> [<key>]  the docx goes on where the source starts a paragraph

<key> is the page and the first words of the source line ("p12 Mẫu thử được lấy"), as
gate_accept "paragraphs" takes it for a place checked on the page.  A page whose lines are not
justified has no right margin to read, so its splits are not found.

Source side as in textdiff.py: body pages from first_body_page, without the running header and page
number, tables, figures and equation rectangles that hold no prose, math-font spans; in a lane
(lane.json) only the lane's part.  Output side: the body paragraphs from the first Heading 1 (in a
later lane, after the front matter); a line break inside a paragraph counts as a break.
"""
import json
import os
import re
import sys
import unicodedata
import difflib
from collections import Counter

import fitz
import docx

for _s in (sys.stdout, sys.stderr):   # Vietnamese output on a Windows cp1252 console
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(S, "scripts"))
import stdcfg  # noqa: E402
import outfile  # noqa: E402

CFG = stdcfg.load()
outfile.capture("paras", lambda l: l.startswith("PARA"), lambda l: l.startswith("paragraph places"))
TOK = re.compile(r"\d+(?:,\d+)*|[A-Za-zÀ-ỹđĐ]+")   # as textdiff.py
PROSE_MIN = 3
TOL = 3.0            # pt: a line starts at the left margin / ends at the right margin within this
INDENT = 40.0        # pt: the widest first-line indent of a paragraph
SHORT = 0.2          # a line ending more than this share of the text width short of the right margin
WIDE_GAP = 1.6       # a pitch this many times the normal one leaves a blank line
PITCH_TOL = 1.5      # pt: a line this much lower than the normal pitch is under a paragraph's space
# a line that opens with one of these starts an item of its own, even under a full line
OPENER = re.compile(r"^(?:[a-zđ]\)|\d+\)|\[\d+\]|[–\-−•·*]\s|(?:\d+|[A-Z])(?:\.\d+)+\b|CHÚ THÍCH|CHÚ DẪN|GHI CHÚ|NOTE)")
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"


def prose(text):
    return len(re.findall(r"[A-Za-zÀ-ỹđĐ]{2,}", re.sub("[\u0370-\u03ff]", " ", text))) >= PROSE_MIN


def toks(t):
    t = unicodedata.normalize("NFC", t)
    return [w.lower() for w in TOK.findall(t) if not (len(w) == 1 and w.isalpha()) and not re.search("[\u0370-\u03ff]", w)]


def mode(values, least=3):
    """The value most items share, or None when fewer than `least` share it."""
    c = Counter(values).most_common(1)
    return c[0][0] if c and c[0][1] >= least else None


def source_lines():
    """[line dict | None]: the body lines in reading order; None marks something left out between
    two lines (a figure, table, equation), after which the next line is not judged."""
    rects = json.load(open(os.path.join(S, "ex/rects.json"), encoding="utf-8"))
    src_txt = open(os.path.join(S, "ex/src.txt"), encoding="utf-8").read()
    figs = set(re.findall(r"^@FIG (\S+)", src_txt, re.M)) | set(re.findall(r"\{img (\S+)", src_txt))
    excl, eqr = {}, {}
    for name, (pno, x0, y0, x1, y1) in rects.items():
        (excl if name in figs else eqr).setdefault(pno, []).append(fitz.Rect(x0, y0, x1, y1))
    out = []
    for i, p in enumerate(fitz.open(os.path.join(S, "src.pdf"))):
        pno = i + 1
        if pno < int(CFG["first_body_page"]) or not stdcfg.lane_has_page(pno):
            continue
        skip = list(excl.get(pno, []))
        try:
            skip += [fitz.Rect(tb.bbox) for tb in p.find_tables().tables]
        except Exception:
            pass
        # pieces of one printed line (spans of another font can land in other blocks) are joined
        pieces = []
        for b in p.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                sp = [s for s in l["spans"] if s["text"].strip()]
                if not sp or abs(l["dir"][0] - 1) > 1e-3:   # horizontal lines only
                    continue
                pieces.append((fitz.Rect(l["bbox"]), sp))
        rows = []
        for bb, sp in sorted(pieces, key=lambda x: (x[0].y1, x[0].x0)):
            row = rows[-1] if rows else None
            if row and min(bb.y1, row["bb"].y1) - max(bb.y0, row["bb"].y0) > 0.6 * min(bb.height, row["bb"].height):
                row["bb"] |= bb
                row["parts"].append((bb.x0, sp))
            else:
                rows.append({"bb": fitz.Rect(bb), "parts": [(bb.x0, sp)]})
        page_lines = []
        for row in rows:
            bb = row["bb"]
            spans = [s for _, sp in sorted(row["parts"], key=lambda x: x[0]) for s in sp]
            text = unicodedata.normalize("NFC", "".join(s["text"] for s in spans)).strip()
            if stdcfg.in_header_footer(CFG, p, bb, text, pno) or not stdcfg.in_lane(pno, bb.y0):
                continue
            inside = lambda rs: any(r.intersects(bb) and (r & bb).get_area() > 0.5 * bb.get_area() for r in rs)
            plain = "".join(s["text"] for s in spans if not re.search("Symbol|MT Extra|Math", s["font"]))
            if inside(skip) or (inside(eqr.get(pno, [])) and not prose(plain)):
                if page_lines and page_lines[-1] is not None:
                    page_lines.append(None)
                continue
            size = Counter(round(s["size"], 1) for s in spans).most_common(1)[0][0]
            # baseline of the body text of the line (a subscript or superscript lies lower or higher)
            base = next(s["origin"][1] for s in spans if round(s["size"], 1) == size)
            page_lines.append({"page": pno, "x0": bb.x0, "x1": bb.x1, "y": base, "size": size,
                               "bold": bool(spans[0]["flags"] & 16), "text": text, "toks": toks(plain)})
        real = [l for l in page_lines if l]
        left = mode([round(l["x0"]) for l in real])
        right = None
        if left is not None and real:
            far = max(l["x1"] for l in real)
            right = mode([round(l["x1"]) for l in real if l["x1"] > left + 0.6 * (far - left)])
        # line pitch inside a paragraph: under the full lines (paragraphs may add space between them)
        pairs = [(a, b["y"] - a["y"]) for a, b in zip(page_lines, page_lines[1:]) if a and b and 4 < b["y"] - a["y"] < 40]
        full = sorted(d for a, d in pairs if right is not None and a["x1"] >= right - TOL)
        every = sorted(d for _, d in pairs)
        pitch = full[len(full) // 2] if len(full) >= 2 else (every[len(every) // 4] if len(every) >= 3 else None)
        for l in real:
            l.update(left=left, right=right, pitch=pitch)
        out.extend(page_lines)
        out.append(None if not real or page_lines[-1] is None else "page")
    return out


def judge(prev, cur):
    """'cont', 'start' or None for line cur under line prev (None: not judged)."""
    if prev is None or cur is None or cur["left"] is None or prev["left"] is None:
        return None
    L, R, pitch = cur["left"], cur["right"], cur["pitch"]
    same_page = prev["page"] == cur["page"]
    dy = cur["y"] - prev["y"] if same_page else None
    at_left = abs(cur["x0"] - L) <= TOL
    prev_full = prev["right"] is not None and prev["x1"] >= prev["right"] - TOL
    if (prev_full and at_left and abs(prev["size"] - cur["size"]) < 0.6 and not OPENER.match(cur["text"])
            and not (cur["bold"] and not prev["bold"])
            and (not same_page or (pitch is not None and dy <= pitch + PITCH_TOL))):
        return "cont"
    if not same_page or R is None:
        return None
    in_column = lambda l: L - TOL <= l["x0"] <= L + INDENT
    prev_short = prev["x1"] < R - SHORT * (R - L)
    # a paragraph space smaller than a blank line (TCVN 4453:1995: 17.3 pt against a 13.5 pt pitch)
    # under a line that stops before the right margin
    spaced = pitch is not None and dy > pitch + PITCH_TOL and prev["x1"] < R - TOL
    if in_column(cur) and in_column(prev) and (prev_short or spaced or (pitch is not None and dy > pitch * WIDE_GAP)):
        return "start"
    return None


def output_tokens(path):
    """(tokens, starts): the docx body words and, per word, whether it opens a paragraph."""
    lane = stdcfg.lane()
    later_lane = bool(lane) and lane["lane"] > 1
    body = docx.Document(path).element.body
    words, starts = [], []
    started, breaks = False, 0
    for el in body.iterchildren():
        if el.tag != W + "p":
            continue
        sty = el.find(f"{W}pPr/{W}pStyle")
        if sty is not None and sty.get(W + "val") in ("Heading1", "1"):
            started = True
        if later_lane and not started:   # as textdiff.py: the body starts after the front matter
            if el.find(f".//{W}br") is not None and not "".join(el.itertext()).strip():
                breaks += 1
                started = breaks >= (2 if CFG["foreword"] else 1)
            continue
        if not started or el.find(f".//{M}oMathPara") is not None:
            continue
        text = "".join("\n" if t.tag in (W + "br", W + "cr") else (" " if t.tag == W + "tab" else (t.text or ""))
                       for t in el.iter(W + "t", W + "tab", W + "br", W + "cr"))
        for chunk in text.split("\n"):   # a line break inside a paragraph opens a line of its own
            first = True
            for w in toks(chunk):
                words.append(w)
                starts.append(first)
                first = False
    return words, starts


def main():
    lines = source_lines()
    stoks, owner = [], []          # source words and the index of their line
    for k, l in enumerate(lines):
        if isinstance(l, dict):
            for w in l["toks"]:
                stoks.append(w)
                owner.append(k)
    otoks, ostart = output_tokens(os.path.join(S, sys.argv[1]))
    a2b = {}
    for a, b, n in difflib.SequenceMatcher(None, stoks, otoks, autojunk=False).get_matching_blocks():
        for j in range(n):
            a2b[a + j] = b + j
    first_tok = {}
    for a, k in enumerate(owner):
        first_tok.setdefault(k, a)
    accept = CFG.get("gate_accept", {}).get("paragraphs", {})
    places = accepted = 0
    judged = Counter()
    prev = None
    for k, cur in enumerate(lines):
        if not isinstance(cur, dict):
            if cur is None:
                prev = None
            continue
        kind = judge(prev, cur)
        prev = cur
        a = first_tok.get(k)
        if kind is None or a is None or a == 0 or a not in a2b or a - 1 not in a2b:
            continue
        b = a2b[a]
        if a2b[a - 1] != b - 1:
            continue   # the words around the break are not aligned: textdiff.py's job
        judged[kind] += 1
        if kind == "cont" and ostart[b]:
            what = "SPLIT"
        elif kind == "start" and not ostart[b]:
            what = "JOINED"
        else:
            continue
        key = f"p{cur['page']} " + " ".join(cur["text"].split()[:4])
        if key in accept:
            accepted += 1
            continue
        places += 1
        ctx = " ".join(stoks[max(0, a - 4):a])
        print(f"PARA p{cur['page']} {what} ...{ctx[-60:]} | {cur['text'][:60]} [{key}]")
    print(f"paragraph places: {places} (accepted {accepted}); lines judged: {judged['cont']} continuing, "
          f"{judged['start']} starting")


main()
