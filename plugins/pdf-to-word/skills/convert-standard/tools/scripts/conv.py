"""Page-faithful PDF -> DOCX converter for a Word-generated A4 standard.

Text and tables stay editable; vector figures and display equations become
high-resolution images cropped from the original page.
"""
import io
import re
import sys
import statistics
from copy import deepcopy

import fitz
import docx
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

SRC, DST = sys.argv[1], sys.argv[2]
ONLY = None
if len(sys.argv) > 3:
    a, b = sys.argv[3].split("-")
    ONLY = range(int(a), int(b) + 1)

PAGE_W, PAGE_H = 595.3, 842.0
INSIDE, OUTSIDE = 56.7, 42.6
COL_LEFT, COL_RIGHT = 42.6, PAGE_W - 41.6
WPJ = False
import os
MARK = os.environ.get("MARK") == "1"
SLACK = 1.0  # source Word compressed justified spaces slightly; give lines room
TOP, BOTTOM = 50.0, 40.0
TEXT_W = PAGE_W - INSIDE - OUTSIDE
import stdcfg  # scripts/ is on sys.path whether conv.py runs alone or is exec'd by extract.py
_CFG = stdcfg.load()
HEADER_Y, FOOTER_Y = float(_CFG["header_y"]), float(_CFG["footer_y"])
PAGE_OFFSET = int(_CFG["page_offset"])  # printed page number = PDF page + PAGE_OFFSET
DPI_FIG = 250
DPI_EQ = 300
BOX_RATIO = 0.80  # baseline sits this far down an exact-height line box
DEBUG = []

# ---------------------------------------------------------------- symbols
_SYM_LOWER = "αβχδεφγηιϕκλμνοπθρστυϖωξψζ"
_SYM_UPPER = "ΑΒΧΔΕΦΓΗΙϑΚΛΜΝΟΠΘΡΣΤΥςΩΞΨΖ"
SYMBOL_MAP = {0x61 + i: c for i, c in enumerate(_SYM_LOWER)}
SYMBOL_MAP.update({0x41 + i: c for i, c in enumerate(_SYM_UPPER)})
SYMBOL_MAP.update({
    0xB3: "≥", 0xA3: "≤", 0xB4: "×", 0xD7: "⋅", 0xB1: "±", 0xA5: "∞", 0xB0: "°",
    0xB9: "≠", 0xBB: "≈", 0xAE: "→", 0xAC: "←", 0xE5: "∑", 0xD6: "√", 0x2D: "−",
    0xA2: "′", 0xB2: "″", 0xD0: "∠", 0xB6: "∂", 0xC6: "∅", 0xCE: "∈", 0xBC: "…",
    0xB7: "•", 0xBE: "⎯", 0x22: "∀", 0x24: "∃", 0xA4: "⁄", 0xC5: "⊕", 0xB8: "÷",
    0xBA: "≡", 0xF2: "∫", 0xDE: "⇒", 0xDB: "⇔", 0xA0: "€", 0x5E: "⊥", 0x40: "≅",
})
for ch in "0123456789+=()[]{}<>,.;:!|/%*#&'":
    SYMBOL_MAP.setdefault(ord(ch), ch)


def map_text(text, font):
    if "Symbol" not in font:
        return text, None
    out, keep = [], False
    for ch in text:
        o = ord(ch)
        if 0xF000 <= o <= 0xF0FF:
            o -= 0xF000
        if o in SYMBOL_MAP:
            out.append(SYMBOL_MAP[o])
        elif o < 0x80 and ch.isprintable():
            out.append(ch)
        else:
            out.append(ch)
            keep = True
    return "".join(out), ("Symbol" if keep else None)


def font_props(fontname):
    f = fontname.split("+")[-1]
    bold = "Bold" in f
    italic = "Italic" in f or "Oblique" in f
    if f.startswith("Arial") or f.startswith("Symbol"):
        fam = "Arial"
    elif f.startswith("TimesNewRoman"):
        fam = "Times New Roman"
    elif f.startswith("Calibri"):
        fam = "Calibri"
    elif f.startswith("Sylfaen"):
        fam = "Sylfaen"
    else:
        fam = "Arial"
    return fam, bold, italic


def half(size):
    return round(size * 2) / 2


# ---------------------------------------------------------------- geometry
def inside(r, box, tol=1.0):
    return r.x0 >= box.x0 - tol and r.y0 >= box.y0 - tol and r.x1 <= box.x1 + tol and r.y1 <= box.y1 + tol


def center_in(r, box):
    cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2
    return box.x0 <= cx <= box.x1 and box.y0 <= cy <= box.y1


def cluster_vals(vals, tol=1.5):
    vals = sorted(vals)
    out = []
    for v in vals:
        if out and v - out[-1][-1] <= tol:
            out[-1].append(v)
        else:
            out.append([v])
    return [sum(g) / len(g) for g in out]


def nearest(vals, v):
    return min(range(len(vals)), key=lambda i: abs(vals[i] - v))


# ---------------------------------------------------------------- spans/lines
class Span:
    __slots__ = ("text", "font", "size", "bbox", "base", "color", "fam", "bold", "italic", "symfont", "cs", "nat", "nch", "sdef", "raw", "x1t")

    def __init__(self, s):
        self.raw = s
        self.font = s["font"]
        raw = s["text"] if "text" in s else "".join(c["c"] for c in s["chars"])
        self.text, self.symfont = map_text(raw, s["font"])
        self.cs = 0.0
        ch = s.get("chars") or []
        self.nat = sum((c["bbox"][2] - c["bbox"][0]) if c["c"] != " " else 0.2778 * s["size"] for c in ch)
        self.nch = len(ch)
        self.sdef = sum(max(0.0, 0.2778 * s["size"] - (ch[i + 1]["origin"][0] - ch[i]["origin"][0]))
                        for i in range(len(ch) - 1) if ch[i]["c"] == " " and ch[i + 1]["c"] != " ")
        diffs = [ch[i + 1]["origin"][0] - ch[i]["origin"][0] - (ch[i]["bbox"][2] - ch[i]["bbox"][0])
                 for i in range(len(ch) - 1) if ch[i]["c"] != " " and ch[i + 1]["c"] != " "]
        if len(diffs) >= 4:
            m = sorted(diffs)[len(diffs) // 2]
            if 0.04 <= abs(m) <= 1.5:
                self.cs = round(m * 20) / 20
        self.size = s["size"]
        self.bbox = fitz.Rect(s["bbox"])
        lead = 0
        while lead < len(ch) and ch[lead]["c"] == " ":
            lead += 1
        if 0 < lead < len(ch) and len(self.text) == len(ch):
            self.bbox.x0 = ch[lead]["bbox"][0]
            self.text = self.text[lead:]
        self.base = s["origin"][1]
        _nz = [c for c in ch if c["c"] != " "]
        self.x1t = _nz[-1]["bbox"][2] if _nz else self.bbox.x1
        # some spans carry a lowered origin with an inflated box: put them back on their line
        _r = (self.base - self.bbox.y0) / s["size"] if s["size"] else 0
        if 1.25 < _r < 1.7 and self.bbox.height > 1.6 * s["size"] and "Symbol" not in s["font"]:
            self.base = self.bbox.y0 + 1.073 * s["size"]
            self.bbox.y1 = self.bbox.y0 + 1.38 * s["size"]
        self.color = s["color"]
        self.fam, self.bold, self.italic = font_props(s["font"])


class Line:
    def __init__(self, sp):
        self.spans = [sp]
        self.size = sp.size
        self.base = sp.base

    @property
    def bbox(self):
        r = fitz.Rect(self.spans[0].bbox)
        for s in self.spans[1:]:
            r |= s.bbox
        return r

    @property
    def x0(self):
        return min(s.bbox.x0 for s in self.spans if s.text.strip()) if self.text.strip() else self.bbox.x0

    @property
    def x1(self):
        vis = [s for s in self.spans if s.text.strip()]
        return max(s.bbox.x1 - (len(s.text) - len(s.text.rstrip())) * s.size * 0.278 for s in vis) if vis else self.bbox.x1

    @property
    def text(self):
        return "".join(s.text for s in sorted(self.spans, key=lambda s: s.bbox.x0))


def build_lines(spans):
    """Group spans into visual lines; smaller spans attach as sub/superscripts."""
    spans = [s for s in spans if s.text != ""]
    order = sorted(spans, key=lambda s: -s.size)
    lines = []
    for sp in order:
        best, bd = None, 1e9
        for ln in lines:
            if sp.size >= 0.85 * ln.size:
                d = abs(sp.base - ln.base)
                if d <= 0.3 * ln.size and d < bd:
                    best, bd = ln, d
            else:
                cy = (sp.bbox.y0 + sp.bbox.y1) / 2
                top = ln.base - 0.95 * ln.size
                bot = ln.base + 0.45 * ln.size
                d = abs(sp.base - ln.base)
                if top <= cy <= bot and d <= 0.6 * ln.size and d < bd:
                    # must be horizontally near something already on the line
                    best, bd = ln, d
        if best is None:
            lines.append(Line(sp))
        else:
            best.spans.append(sp)
    for ln in lines:
        # a sub/superscript sitting inside a bigger span's range: split the host so the order is kept
        for small in [s for s in ln.spans if s.size < 0.85 * ln.size]:
            for k, host in enumerate(ln.spans):
                ch = host.raw.get("chars") or []
                if host is small or host.size < 0.85 * ln.size or len(ch) != len(host.raw.get("chars") or []):
                    continue
                if not (host.bbox.x0 + 0.5 < small.bbox.x0 < host.bbox.x1 - 1):
                    continue
                cut = next((i for i, c in enumerate(ch) if (c["bbox"][0] + c["bbox"][2]) / 2 > small.bbox.x0), None)
                if cut is None or cut == 0 or cut >= len(ch):
                    continue
                parts = []
                for g_ in (ch[:cut], ch[cut:]):
                    d2 = dict(host.raw); d2["chars"] = g_; d2.pop("text", None)
                    d2["bbox"] = (g_[0]["bbox"][0], host.bbox.y0, g_[-1]["bbox"][2], host.bbox.y1)
                    d2["origin"] = (g_[0]["origin"][0], host.raw["origin"][1])
                    np_ = Span(d2)
                    np_.base = host.base
                    parts.append(np_)
                ln.spans[k:k + 1] = parts
                break
        ln.spans.sort(key=lambda s: s.bbox.x0)
    lines = [ln for ln in lines if ln.text.strip()]
    lines.sort(key=lambda l: (round(l.base, 0), l.x0))
    return lines


# ---------------------------------------------------------------- page model
class Elem:
    def __init__(self, kind, top, bottom, **kw):
        self.kind, self.top, self.bottom = kind, top, bottom
        self.__dict__.update(kw)


def drawing_segments(drawings):
    """Horizontal and vertical segments (for table borders)."""
    hs, vs = [], []
    for d in drawings:
        for it in d["items"]:
            if it[0] == "l":
                p, q = it[1], it[2]
                if abs(p.y - q.y) < 0.8:
                    hs.append((min(p.x, q.x), max(p.x, q.x), (p.y + q.y) / 2))
                elif abs(p.x - q.x) < 0.8:
                    vs.append((min(p.y, q.y), max(p.y, q.y), (p.x + q.x) / 2))
            elif it[0] == "re":
                r = it[1]
                if r.height <= 2.5 and r.width > 2:
                    hs.append((r.x0, r.x1, (r.y0 + r.y1) / 2))
                elif r.width <= 2.5 and r.height > 2:
                    vs.append((r.y0, r.y1, (r.x0 + r.x1) / 2))
                elif d.get("type") in ("s", "fs") and d.get("color") is not None:
                    hs += [(r.x0, r.x1, r.y0), (r.x0, r.x1, r.y1)]
                    vs += [(r.y0, r.y1, r.x0), (r.y0, r.y1, r.x1)]
    return hs, vs


def coverage(segs, a, b, pos, tol=1.6):
    if b - a < 0.5:
        return 0
    iv = sorted((max(s0, a), min(s1, b)) for s0, s1, p in segs if abs(p - pos) <= tol and s1 > a and s0 < b)
    tot, cur = 0, a
    for s0, s1 in iv:
        if s1 <= cur:
            continue
        tot += s1 - max(s0, cur)
        cur = s1
    return tot / (b - a)


def table_has_art(r, drawings, page):
    """True if a detected 'table' contains curves, diagonals or images, i.e. is really a figure."""
    inner = fitz.Rect(r.x0 + 1, r.y0 + 1, r.x1 - 1, r.y1 - 1)
    for i in page.get_image_info():
        if fitz.Rect(i["bbox"]).intersects(inner):
            return True
    for d in drawings:
        if not fitz.Rect(d["rect"]).intersects(inner):
            continue
        for it in d["items"]:
            if it[0] == "c":
                return True
            if it[0] == "l":
                p, q = it[1], it[2]
                if abs(p.x - q.x) > 0.8 and abs(p.y - q.y) > 0.8 and inner.contains(p) and inner.contains(q):
                    return True
    return False


def is_textlike(ln):
    words = re.findall(r"[a-zà-ỹđ]{2,}", ln.text.lower())
    viet = [w for w in words if len(w) >= 2]
    return len(viet) >= 4


GLYPH_FIX = {148: "≤", 149: "≥", 194: "·"}  # Arial glyphs whose ToUnicode maps to space
EQNUM = re.compile(r"\(\s*(?:[A-Z]\.)?\d+[a-z]?\s*\)\s*$")
MATH_CH = set("∑∫√") | {chr(c) for c in range(0xF0E6, 0xF0FF)} | set("")


def analyse(page, pno):
    elems = []
    pd = page.get_text("rawdict")
    fixes = {}
    for tr in page.get_texttrace():
        if not tr["font"].startswith("Arial"):
            continue
        for c in tr["chars"]:
            if c[0] == 32 and c[1] in GLYPH_FIX:
                fixes[(round(c[2][0]), round(c[2][1]))] = (c[2][0], c[2][1], GLYPH_FIX[c[1]])
    ink = page.get_pixmap(dpi=100, colorspace=fitz.csGRAY, alpha=False)
    sc = 100 / 72

    def visible(bbox):
        x0, y0 = max(0, int(bbox[0] * sc)), max(0, int(bbox[1] * sc))
        x1, y1 = min(ink.width, int(bbox[2] * sc) + 1), min(ink.height, int(bbox[3] * sc) + 1)
        if x1 <= x0 or y1 <= y0:
            return True
        sam = ink.samples
        for yy in range(y0, y1):
            row = sam[yy * ink.width + x0: yy * ink.width + x1]
            if min(row) < 200:
                return True
        return False
    spans = []
    for b in pd["blocks"]:
        if b["type"] != 0:
            continue
        for l in b["lines"]:
            if abs(l["dir"][0] - 1) > 0.01:
                continue  # rotated labels belong to figures
            for s in l["spans"]:
                for c in s.get("chars", []):
                    if c["c"] == " " and fixes:
                        ox, oy = c["origin"]
                        for kx in (round(ox) - 1, round(ox), round(ox) + 1):
                            for ky in (round(oy) - 1, round(oy), round(oy) + 1):
                                f = fixes.get((kx, ky))
                                if f and abs(f[0] - ox) < 0.6 and abs(f[1] - oy) < 0.6:
                                    c["c"] = f[2]
                raw_t = "".join(c["c"] for c in s.get("chars", []))
                if re.fullmatch(r"\s*\d,E[+-]\d+\s*", raw_t):
                    DEBUG.append(f"p{pno}: hidden chart label dropped: {raw_t!r}")
                    continue
                if raw_t.strip() and not visible(s["bbox"]):
                    DEBUG.append(f"p{pno}: hidden text dropped: {''.join(c['c'] for c in s['chars'])!r}")
                    continue
                sp = Span(s)
                if sp.bbox.y1 < HEADER_Y or sp.bbox.y0 > FOOTER_Y:
                    continue
                if sp.font == "VnTime" and not sp.text.strip():
                    continue
                spans.append(sp)
    drawings = page.get_drawings()
    # vector slashes drawn inside text lines ("1/500", "f/h"): turn them back into "/" characters
    def vov(r, sp):
        return (min(r.y1, sp.bbox.y1) - max(r.y0, sp.bbox.y0)) > 0.6 * r.height
    slash_used = []
    for dr in drawings:
        its = dr["items"]
        if len(its) != 1 or its[0][0] != "l" or (dr.get("width") or 1) > 0.8:
            continue
        a_, b_ = its[0][1], its[0][2]
        dx, dy = abs(a_.x - b_.x), abs(a_.y - b_.y)
        if not (0.8 < dx < 6 and 5 < dy < 14):
            continue
        r = fitz.Rect(dr["rect"])
        cx = (r.x0 + r.x1) / 2
        done = False
        for k, sp in enumerate(spans):
            ch = sp.raw.get("chars") or []
            if not ch or not vov(r, sp) or not (sp.bbox.x0 + 1 < cx < sp.bbox.x1 - 1):
                continue
            for i in range(len(ch)):
                if ch[i]["c"] == " " and ch[i]["bbox"][0] - 0.6 <= cx <= ch[i]["bbox"][2] + 0.6 and 0 < i < len(ch) - 1:
                    nch = [dict(c_) for c_ in ch]; nch[i]["c"] = "/"
                    d2 = dict(sp.raw); d2["chars"] = nch; d2.pop("text", None)
                    spans[k] = Span(d2)
                    done = True
                    break
            if done:
                break
            for i in range(len(ch) - 1):
                if ch[i]["c"] != " " and ch[i + 1]["c"] != " " and ch[i]["bbox"][2] <= cx + 0.6 and ch[i + 1]["bbox"][0] >= cx - 0.6:
                    nc = dict(ch[i]); nc["c"] = "/"
                    nc["bbox"] = (r.x0, ch[i]["bbox"][1], r.x1, ch[i]["bbox"][3]); nc["origin"] = (r.x0, ch[i]["origin"][1])
                    d2 = dict(sp.raw); d2["chars"] = ch[:i + 1] + [nc] + ch[i + 1:]; d2.pop("text", None)
                    spans[k] = Span(d2)
                    done = True
                    break
            if done:
                break
        if not done:
            left = [sp for sp in spans if vov(r, sp) and sp.text.strip() and -1.0 <= r.x0 - sp.x1t <= 5]
            right = [sp for sp in spans if vov(r, sp) and sp.text.strip() and -1.0 <= sp.bbox.x0 - r.x1 <= 5]
            if left and right:
                L = left[0]
                ch0 = (L.raw.get("chars") or [None])[-1]
                if ch0 is not None:
                    nc = dict(ch0); nc["c"] = "/"
                    nc["bbox"] = (r.x0, ch0["bbox"][1], r.x1, ch0["bbox"][3]); nc["origin"] = (r.x0, ch0["origin"][1])
                    d2 = dict(L.raw); d2["chars"] = [nc]; d2.pop("text", None)
                    d2["bbox"] = nc["bbox"]; d2["origin"] = nc["origin"]
                    spans.append(Span(d2))
                    done = True
        if done:
            slash_used.append(dr)
    if slash_used:
        drawings = [d_ for d_ in drawings if not any(d_ is u for u in slash_used)]
    hs, vs = drawing_segments(drawings)

    # ---- tables
    tables = []
    try:
        tf = page.find_tables()
        for t in tf.tables:
            r = fitz.Rect(t.bbox)
            cells = [fitz.Rect(c) for c in t.cells if c]
            inner = [s for s in spans if center_in(s.bbox, r)]
            filled = sum(1 for c in cells if any(center_in(s.bbox, c) and s.text.strip() for s in inner))
            if t.row_count >= 2 and t.col_count >= 2 and filled >= 0.45 * len(cells) and len(cells) >= 3:
                if table_has_art(r, drawings, page):
                    continue
                edges = 0
                for c in cells:
                    edges += coverage(hs, c.x0, c.x1, c.y0) > 0.6
                    edges += coverage(hs, c.x0, c.x1, c.y1) > 0.6
                    edges += coverage(vs, c.y0, c.y1, c.x0) > 0.6
                    edges += coverage(vs, c.y0, c.y1, c.x1) > 0.6
                if edges < 0.5 * 4 * len(cells):
                    continue
                capt = any(sp.text.strip().startswith("Bảng") and r.y0 - 45 < sp.bbox.y1 <= r.y0 + 2
                           for sp in spans)
                top_cont = r.y0 < 100
                after_table = any(0 <= r.y0 - tb.y1 < 30 for tb, _ in tables)
                if not (capt or top_cont or after_table):
                    DEBUG.append(f"p{pno}: rejected uncaptioned table at {tuple(round(v) for v in r)}")
                    continue
                tables.append((r, cells))
                xb = sorted({round(c.x0, 1) for c in cells} | {round(c.x1, 1) for c in cells})
                for sp in list(spans):
                    if not center_in(sp.bbox, r):
                        continue
                    cuts = [x for x in xb if sp.bbox.x0 + 1 < x < sp.bbox.x1 - 1]
                    ch = sp.raw.get("chars") or []
                    if not cuts or not ch:
                        continue
                    groups, cur, ci = [], [], 0
                    for c in ch:
                        while ci < len(cuts) and (c["bbox"][0] + c["bbox"][2]) / 2 > cuts[ci]:
                            ci += 1
                            if cur:
                                groups.append(cur); cur = []
                        cur.append(c)
                    if cur:
                        groups.append(cur)
                    if len(groups) < 2:
                        continue
                    k = spans.index(sp)
                    new = []
                    for g in groups:
                        if not "".join(c["c"] for c in g).strip():
                            continue
                        d = dict(sp.raw); d["chars"] = g; d.pop("text", None)
                        d["bbox"] = (g[0]["bbox"][0], sp.bbox.y0, g[-1]["bbox"][2], sp.bbox.y1)
                        d["origin"] = g[0]["origin"]
                        new.append(Span(d))
                    spans[k:k + 1] = new
    except Exception as e:  # noqa
        DEBUG.append(f"p{pno} table error {e}")
    tboxes = [t[0] for t in tables]

    # ---- figures (vector clusters + images)
    _ii = page.get_image_info(xrefs=True)
    _cnt = {}
    for i in _ii:
        _cnt[i["xref"]] = _cnt.get(i["xref"], 0) + 1
    # small repeated images are hatch/pattern tiles: their bbox ignores the clip path
    imgs = [fitz.Rect(i["bbox"]) for i in _ii
            if not (i["xref"] and _cnt[i["xref"]] >= 2 and fitz.Rect(i["bbox"]).width < 40 and fitz.Rect(i["bbox"]).height < 40)]
    fig_draw = []
    for d in drawings:
        r = fitz.Rect(d["rect"])
        if any(inside(r, tb, 2) for tb in tboxes):
            continue
        if r.width < 0.5 and r.height < 0.5:
            continue
        if d.get("type") == "f" and d.get("fill") == (1.0, 1.0, 1.0):
            continue
        if r.y1 < HEADER_Y or r.y0 > FOOTER_Y:
            continue
        fig_draw.append((r, d))
    cand = []
    if fig_draw:
        try:
            cand = [fitz.Rect(r) for r in page.cluster_drawings(drawings=[d for r, d in fig_draw],
                                                                 x_tolerance=8, y_tolerance=8)]
        except Exception:
            cand = [r for r, d in fig_draw]
        # cluster_drawings drops degenerate (zero-height) lines: keep those separately
        cand += [r for r, d in fig_draw if (r.height < 0.5 or r.width < 0.5)]
    # merge nearby rectangles
    regions = []
    for r in sorted(cand + imgs, key=lambda r: (r.y0, r.x0)):
        regions.append(fitz.Rect(r))
    changed = True
    while changed:
        changed = False
        out = []
        for r in regions:
            for o in out:
                if (fitz.Rect(o.x0 - 8, o.y0 - 8, o.x1 + 8, o.y1 + 8)).intersects(r):
                    o |= r
                    changed = True
                    break
            else:
                out.append(fitz.Rect(r))
        regions = out
    figs, smalls, rules = [], [], []
    for r in regions:
        if r.height < 3.0 and r.width > 200 and not any(min(r.y1, ln.y1) > max(r.y0, ln.y0) for ln in []):
            rules.append(r)
        elif r.height < 3.0 or (r.width < 30 and r.height < 30 and not any(r.intersects(i) for i in imgs)):
            smalls.append(r)  # rules, fraction bars, underlines, tiny marks
        else:
            figs.append(r)
    # merge figures that share a horizontal band
    changed = True
    while changed:
        changed = False
        for i in range(len(figs)):
            for j in range(i + 1, len(figs)):
                a, b = figs[i], figs[j]
                if min(a.y1, b.y1) - max(a.y0, b.y0) > 5:
                    figs[i] = a | b
                    del figs[j]
                    changed = True
                    break
            if changed:
                break
    figs = [f for f in figs if not any(inside(f, tb, 3) for tb in tboxes)]
    covers = [fitz.Rect(d["rect"]) for d in drawings if d.get("type") == "f" and d.get("fill") == (1.0, 1.0, 1.0)
              and fitz.Rect(d["rect"]).y0 < HEADER_Y and fitz.Rect(d["rect"]).width > 50]
    printed = pno + PAGE_OFFSET
    col_l = INSIDE if printed % 2 == 1 else OUTSIDE
    col_r = PAGE_W - (OUTSIDE if printed % 2 == 1 else INSIDE) + SLACK

    free = [s for s in spans if not any(center_in(s.bbox, tb) for tb in tboxes)]
    lines = build_lines(free)
    lmid = lambda ln: (ln.bbox.y0 + ln.bbox.y1) / 2

    def mathy(ln):
        t = ln.text
        big = any(s.size > ln.size * 1.15 and "Symbol" in s.font for s in ln.spans)
        return big or any(c in MATH_CH for c in t) or any(0xF0E6 <= ord(c) <= 0xF0FF for c in t)

    def grow(band, allow_text_overlap, near_gap=3.5):
        """Extend a horizontal band over overlapping lines and adjacent non-prose lines."""
        changed = True
        while changed:
            changed = False
            for o in lines:
                ob = o.bbox
                if band.y0 - 0.3 <= ob.y0 and ob.y1 <= band.y1 + 0.3:
                    continue
                overlap = min(ob.y1, band.y1) - max(ob.y0, band.y0)
                near = ob.y1 > band.y0 - near_gap and ob.y0 < band.y1 + near_gap
                prose = is_textlike(o)
                if overlap > 0.35 * ob.height and (allow_text_overlap or not prose or lmid(o) < band.y1 and lmid(o) > band.y0):
                    band.y0 = min(band.y0, ob.y0); band.y1 = max(band.y1, ob.y1); changed = True
                elif near and not prose and (len(o.text.strip()) < 30 or mathy(o) or sum(ch_.isalpha() for ch_ in o.text) <= 4) \
                        and not o.text.strip().startswith(("Hình", "Bảng")):
                    band.y0 = min(band.y0, ob.y0); band.y1 = max(band.y1, ob.y1); changed = True
            for r in smalls:
                if (min(r.y1, band.y1) - max(r.y0, band.y0) > -2.5) and not (band.y0 <= r.y0 and r.y1 <= band.y1):
                    band.y0 = min(band.y0, r.y0); band.y1 = max(band.y1, r.y1); changed = True
        return band

    bands = []  # (rect, dpi)
    for f in figs:
        b = fitz.Rect(min(col_l, f.x0), f.y0, max(col_r, f.x1), f.y1)
        bands.append([grow(b, False, 8.0), DPI_FIG])

    # ---- display equations
    for ln in lines:
        if any(b.y0 - 0.5 <= lmid(ln) <= b.y1 + 0.5 for b, _ in bands):
            continue
        txt = ln.text.rstrip()
        seed = False
        if EQNUM.search(txt) and ln.x1 > PAGE_W - 140:
            num_x = None
            for sp in reversed(ln.spans):
                if "(" in sp.text:
                    num_x = sp.bbox.x0
                    break
            prev = [sp for sp in ln.spans if num_x is not None and sp.bbox.x1 <= num_x + 0.5 and sp.text.strip()]
            if num_x is not None and (not prev or num_x - max(sp.bbox.x1 for sp in prev) > 25):
                seed = True
        elif mathy(ln) and not is_textlike(ln):
            seed = True
        if seed:
            b = fitz.Rect(min(col_l, ln.bbox.x0), ln.bbox.y0, max(col_r, ln.bbox.x1), ln.bbox.y1)
            bands.append([grow(b, False), DPI_EQ])
    for r in smalls:
        if r.height < 1.6 and 3 < r.width < 140 and not any(b.y0 - 1 <= r.y0 and r.y1 <= b.y1 + 1 for b, _ in bands):
            above = any(0 <= r.y0 - ln.bbox.y1 < 4 or (ln.bbox.y0 < r.y0 < ln.bbox.y1) for ln in lines
                        if ln.bbox.x1 > r.x0 - 2 and ln.bbox.x0 < r.x1 + 2)
            if above:
                b = fitz.Rect(min(col_l, r.x0), r.y0 - 6, max(col_r, r.x1), r.y1 + 6)
                bands.append([grow(b, True), DPI_EQ])
    for r in rules:
        if any(b.y0 - 2 <= r.y0 and r.y1 <= b.y1 + 2 for b, _ in bands):
            continue
        bands.append([fitz.Rect(min(col_l, r.x0), r.y0 - 0.5, max(col_r, r.x1), r.y1 + 0.5), DPI_EQ])
    # merge vertically overlapping bands
    bands.sort(key=lambda t: t[0].y0)
    merged = []
    for b, dpi in bands:
        if merged and b.y0 <= merged[-1][0].y1 + 0.5:
            merged[-1][0] |= b
            merged[-1][1] = max(merged[-1][1], dpi)
        else:
            merged.append([fitz.Rect(b), dpi])
    # a band must not cut through a table
    merged = [[b, d] for b, d in merged if not any(b.intersects(tb) and min(b.y1, tb.y1) - max(b.y0, tb.y0) > 2 for tb in tboxes)]
    in_band = lambda ln: any(b.y0 - 0.5 <= lmid(ln) <= b.y1 + 0.5 for b, _ in merged)
    text_lines = [ln for ln in lines if not in_band(ln)]

    for r, cells in tables:
        elems.append(Elem("table", r.y0, r.y1, rect=r, cells=cells,
                          spans=[s for s in spans if center_in(s.bbox, r)], hs=hs, vs=vs))
    for cv in covers:
        elems.append(Elem("cover", -1, -1, rect=cv))
    for b, dpi in merged:
        crop = fitz.Rect(b.x0 - 1, max(HEADER_Y - 4, b.y0 - 1.2), b.x1 + 1, min(FOOTER_Y + 2, b.y1 + 1.2))
        elems.append(Elem("image", crop.y0, crop.y1, rect=crop, dpi=dpi))
    for ln in text_lines:
        elems.append(Elem("line", ln.base - BOX_RATIO * 1.489 * ln.size, ln.base, line=ln))
    elems.sort(key=lambda e: (e.top if e.kind != "line" else e.line.bbox.y0, e.kind != "line"))
    return elems


# ---------------------------------------------------------------- paragraphs
def group_paragraphs(lines, left, right):
    paras = []
    for ln in lines:
        if not paras:
            paras.append([ln])
            continue
        prev = paras[-1][-1]
        pitch = ln.base - prev.base
        first = next((sp for sp in ln.spans if sp.text.strip()), None)
        fits = False
        if first is not None and first.nch:
            w0 = first.text.strip().split(" ")[0]
            fw = first.nat * len(w0) / max(1, len(first.text))
            fits = prev.x1 + 0.2778 * prev.size + fw < right - 1
        short = prev.x1 < right - 25 or fits
        gap_big = pitch > 1.62 * max(prev.size, ln.size)
        size_change = abs(prev.size - ln.size) > 0.6
        bold_change = all(s.bold for s in prev.spans if s.text.strip()) != all(s.bold for s in ln.spans if s.text.strip())
        if short or gap_big or size_change or bold_change or pitch <= 0:
            paras.append([ln])
        else:
            paras[-1].append(ln)
    return paras


NUMBERING = re.compile(r"^(\d+(\.\d+)*\.?|[A-Z](\.\d+)+|[a-zđ]\)|\d+\)|\[\d+\]|[–\-•]|CHÚ THÍCH( \d+)?:|CHÚ DẪN:)$")


def make_runs(ln, tabs_out, left_ref, right_lim=COL_RIGHT):
    """Return list of (text, span, vert) and register tab stops."""
    runs = []
    prev = None
    for s in ln.spans:
        if not s.text:
            continue
        vert = None
        off = s.base - ln.base
        if abs(off) > 0.1 * ln.size:
            vert = round(-off * 2)  # w:position in half-points (positive raises)
        text = s.text
        if not text.strip() and prev is not None:
            continue  # whitespace-only span: the gap logic below re-creates the space or tab
        md = re.match(r"^(.*?)\s*\.{5,}\s*(\S+)\s*$", text)
        if md:
            pre = md.group(1)
            if prev is not None and pre and prev.bbox.x0 - ln.x0 < 1 and NUMBERING.match(prev.text.strip() or "") and s.bbox.x0 - prev.bbox.x1 > 4.5:
                if runs:
                    t0, s0, v0 = runs[-1]
                    runs[-1] = (t0.rstrip(), s0, v0)
                runs.append(("\t", prev, None))
                tabs_out.append(s.bbox.x0 - left_ref)
                runs.append((pre.lstrip(), s, vert))
            elif pre:
                if prev is not None and s.bbox.x0 - prev.bbox.x1 > 0.22 * ln.size and not prev.text.endswith(" "):
                    pre = " " + pre
                runs.append((pre, s, vert))
            runs.append(("\t", s, None))
            tabs_out.append(("RD", s.bbox.x1 - (len(text) - len(text.rstrip())) * s.size * 0.278 - left_ref))
            runs.append((md.group(2), s, vert))
            prev = s
            continue
        mn = re.match(r"^(\d+(?:\.\d+)+|[A-Z](?:\.\d+)+)(\s{2,})(\S.*)$", text)
        ch = s.raw.get("chars") or []
        if prev is None and mn and len(ch) == len(s.raw.get("chars") or []) and s.bbox.x0 - ln.x0 < 1:
            lead = len(ch) - len(text)
            k = lead + mn.start(3)
            if 0 <= k < len(ch):
                runs.append((mn.group(1), s, vert))
                runs.append(("\t", s, None))
                tabs_out.append(ch[k]["bbox"][0] - left_ref)
                runs.append((mn.group(3), s, vert))
                prev = s
                continue
        m = re.search(r"\S(\s{3,})(\S.*)$", text)
        if m and prev is not None or (m and s.text.strip()):
            rest = m.group(2)
            w_rest = fitz.get_text_length(rest, fontname="helv" if not s.bold else "hebo", fontsize=s.size)
            pos = s.bbox.x1 - w_rest
            pre = text[:m.start(1)]
            if prev is not None:
                gap = s.bbox.x0 - prev.bbox.x1
                if gap > 0.22 * ln.size and not prev.text.endswith(" ") and not pre.startswith(" "):
                    pre = " " + pre
            runs.append((pre.rstrip(), s, vert))
            runs.append(("\t", s, None))
            if pos + w_rest > right_lim - 2:
                tabs_out.append(("R", right_lim - left_ref))
            else:
                tabs_out.append(pos - left_ref)
            runs.append((rest, s, vert))
            prev = s
            continue
        if prev is not None:
            gap = s.bbox.x0 - prev.bbox.x1
            numbering = prev.bbox.x0 - ln.x0 < 1 and NUMBERING.match(prev.text.strip() or "")
            if (gap > max(12, 1.7 * ln.size) or (numbering and s.bbox.x0 - prev.x1t > 6.0)) and not text.startswith("\t"):
                if runs:
                    t0, s0, v0 = runs[-1]
                    runs[-1] = (t0.rstrip(), s0, v0)
                runs.append(("\t", prev, None))
                tabs_out.append(s.bbox.x0 - left_ref)
                text = text.lstrip()
            elif gap > 0.22 * ln.size and not prev.text.endswith(" ") and not text.startswith(" "):
                text = " " + text
        elif text.strip() == "":
            continue
        runs.append((text, s, vert))
        prev = s
    if runs:
        t, s, v = runs[-1]
        runs[-1] = (t.rstrip(), s, v)
        t, s, v = runs[0]
        runs[0] = (t.lstrip(), s, v)
    return [r for r in runs if r[0]]


def add_runs(p, runs, base_size, para_cs=0.0):
    merged = []
    for text, s, vert in runs:
        key = (s.fam, s.bold, s.italic, vert, s.symfont, s.color, half(s.size),
               round(s.cs + para_cs, 2))
        if merged and merged[-1][1] == key and text != "\t" and merged[-1][0] != "\t":
            merged[-1][0] += text
        else:
            merged.append([text, key])
    for text, (fam, bold, italic, vert, symfont, color, size, cs) in merged:
        r = p.add_run()
        if text == "\t":
            r.add_tab()
        else:
            r.text = text
        r.font.name = symfont or fam
        rpr = r._r.get_or_add_rPr()
        rf = rpr.find(qn("w:rFonts"))
        for att in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rf.set(qn(att), symfont or fam)
        if bold:
            r.font.bold = True
        if italic:
            r.font.italic = True
        r.font.size = Pt(size)
        if vert:
            pos = OxmlElement("w:position"); pos.set(qn("w:val"), str(vert))
            nxt = next((c for c in rpr if c.tag in (qn("w:sz"), qn("w:szCs"))), None)
            if nxt is not None:
                nxt.addprevious(pos)
            else:
                rpr.append(pos)
        if cs:
            sp = OxmlElement("w:spacing"); sp.set(qn("w:val"), str(int(round(cs * 20))))
            succ = [qn(f"w:{t}") for t in ("w", "kern", "position", "sz", "szCs", "highlight", "u", "effect",
                                           "bdr", "shd", "fitText", "vertAlign", "rtl", "cs", "em", "lang")]
            nxt = next((c for c in rpr if c.tag in succ), None)
            if nxt is not None:
                nxt.addprevious(sp)
            else:
                rpr.append(sp)
        if color:
            r.font.color.rgb = RGBColor((color >> 16) & 255, (color >> 8) & 255, color & 255)


def para_format(p, lines, left, right, pitch, space_before, cell=False):
    pf = p.paragraph_format
    pf.space_before = Pt(max(0, round(space_before, 1)))
    pf.space_after = Pt(0)
    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    pf.line_spacing = Pt(round(pitch, 2))
    pf.widow_control = False
    x0s = [l.x0 for l in lines]
    x1s = [l.x1 for l in lines]
    width = right - left
    cx = [(a + b) / 2 for a, b in zip(x0s, x1s)]
    mid = (left + right) / 2
    has_gap = any(bb.bbox.x0 - aa.bbox.x1 > max(12, 1.7 * ln.size)
                  for ln in lines for aa, bb in zip(ln.spans, ln.spans[1:]))
    centered = (not has_gap) and all(abs(c - mid) < (3 if cell else 6) for c in cx) and min(x0s) > left + (2 if cell else 25)
    righted = (not centered) and (not has_gap) and all(abs(b - right) < 4 for b in x1s) and min(x0s) > left + width * 0.35
    if not cell:
        if left - COL_LEFT > 0.5:
            pf.left_indent = Pt(round(left - COL_LEFT, 1))
        r_edge = max(right, max(x1s) + 1.5)
        if abs(COL_RIGHT - r_edge) > 0.3:
            pf.right_indent = Pt(round(COL_RIGHT - r_edge, 1))
    if centered:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        return 0
    if righted:
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        return 0
    ind_first = x0s[0] - left
    ind_left = (min(x0s[1:]) - left) if len(lines) > 1 else ind_first
    ind_left = max(0, ind_left)
    base = 0 if cell else left - COL_LEFT
    if ind_left + base > 0.5:
        pf.left_indent = Pt(round(ind_left + base, 1))
    if abs(ind_first - ind_left) > 0.5:
        pf.first_line_indent = Pt(round(ind_first - ind_left, 1))
    if len(lines) > 1 or (WPJ and not cell and x1s[0] > right - 60):
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        # justified paragraphs whose last line is full stay justified; fine
    else:
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    return ind_left


def para_pitch(lines):
    pitches = [b.base - a.base for a, b in zip(lines, lines[1:])]
    size = statistics.median([l.size for l in lines])
    return statistics.median(pitches) if pitches else 1.489 * size


def emit_paragraph(container, lines, left, right, space_before, cell=False, first_para=None):
    p = first_para if first_para is not None else container.add_paragraph()
    pitch = para_pitch(lines)
    para_format(p, lines, left, right, pitch, space_before, cell)
    # condense characters where the source fitted a line only by squeezing its spaces
    r_edge = right if cell else max(right, max(l.x1 for l in lines) + 1.5)
    need_cs = 0.0
    for k, ln in enumerate(lines):
        vis = [s for s in ln.spans if s.text.strip()]
        if not vis or any(s.nch == 0 for s in vis):
            continue
        n = len("".join(s.text for s in ln.spans).strip())
        natural = (ln.x1 - ln.x0) + sum(s.sdef for s in ln.spans)
        avail = r_edge - ln.x0 - 3.5
        over = natural - avail
        if over > 0 and n > 10:
            need_cs = min(need_cs, -over / n)
    para_cs = 0.0
    if need_cs < 0:
        import math
        para_cs = -math.ceil(-need_cs / 0.05 - 1e-9) * 0.05
        para_cs = max(para_cs, -0.5)
    tabs = []
    for k, ln in enumerate(lines):
        runs = make_runs(ln, tabs, left)
        if k > 0 and runs:
            runs[0] = (" " + runs[0][0], runs[0][1], runs[0][2]) if not runs[0][0].startswith(" ") else runs[0]
        add_runs(p, runs, ln.size, para_cs)
    off = 0 if cell else left - COL_LEFT
    lim = (right - left) if cell else (COL_RIGHT - COL_LEFT)
    seen = set()
    for t in tabs:
        al, lead = WD_TAB_ALIGNMENT.LEFT, WD_TAB_LEADER.SPACES
        if isinstance(t, tuple):
            al = WD_TAB_ALIGNMENT.RIGHT
            if t[0] == "RD":
                lead = WD_TAB_LEADER.DOTS
            t = t[1]
        t = round(t + off, 1)
        if 0 < t <= lim + 3 and t not in seen:
            seen.add(t)
            p.paragraph_format.tab_stops.add_tab_stop(Pt(t), al, lead)
    return p, pitch


# ---------------------------------------------------------------- tables
def set_cell_borders(cell, edges):
    tcPr = cell._tc.get_or_add_tcPr()
    b = OxmlElement("w:tcBorders")
    for name in ("top", "left", "bottom", "right"):
        e = OxmlElement(f"w:{name}")
        if edges.get(name):
            e.set(qn("w:val"), "single")
            e.set(qn("w:sz"), "4")
            e.set(qn("w:space"), "0")
            e.set(qn("w:color"), "000000")
        else:
            e.set(qn("w:val"), "nil")
        b.append(e)
    tcPr.append(b)


def set_cell_valign(cell, val):
    tcPr = cell._tc.get_or_add_tcPr()
    v = OxmlElement("w:vAlign")
    v.set(qn("w:val"), val)
    tcPr.append(v)


def emit_table(doc, el, margin_left):
    r, cells = el.rect, el.cells
    xs = cluster_vals([c.x0 for c in cells] + [c.x1 for c in cells])
    ys = cluster_vals([c.y0 for c in cells] + [c.y1 for c in cells])
    # drop undrawn row boundaries that only create sliver rows (table finder artefacts)
    def drawn_y(y):
        return any(abs(p - y) <= 1.6 and s1 - s0 > 3 and s1 > xs[0] and s0 < xs[-1] for s0, s1, p in el.hs)
    keep = [ys[0]]
    for k in range(1, len(ys) - 1):
        y = ys[k]
        crossed = any(c.y0 < y - 2 and c.y1 > y + 2 for c in cells)
        if drawn_y(y) or (y - keep[-1] >= 8 and ys[k + 1] - y >= 8 and not crossed):
            keep.append(y)
    keep.append(ys[-1])
    ys = keep
    nr, nc = len(ys) - 1, len(xs) - 1
    t = doc.add_table(rows=nr, cols=nc)
    tbl = t._tbl
    tblPr = tbl.tblPr
    lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tblPr.append(lay)
    ind = OxmlElement("w:tblInd"); ind.set(qn("w:w"), str(int(round((xs[0] - COL_LEFT + 2) * 20)))); ind.set(qn("w:type"), "dxa"); tblPr.append(ind)
    cm = OxmlElement("w:tblCellMar")
    for side, w in (("top", 0), ("left", 40), ("bottom", 0), ("right", 40)):
        e = OxmlElement(f"w:{side}"); e.set(qn("w:w"), str(w)); e.set(qn("w:type"), "dxa"); cm.append(e)
    tblPr.append(cm)
    grid = tbl.tblGrid
    for k, gc in enumerate(grid.findall(qn("w:gridCol"))):
        gc.set(qn("w:w"), str(int(round((xs[k + 1] - xs[k]) * 20))))
    for i, row in enumerate(t.rows):
        trPr = row._tr.get_or_add_trPr()
        h = OxmlElement("w:trHeight")
        h.set(qn("w:val"), str(int(round((ys[i + 1] - ys[i]) * 20))))
        h.set(qn("w:hRule"), "atLeast")
        trPr.append(h)
        for k in range(nc):
            row.cells[k].width = Pt(xs[k + 1] - xs[k])
    boxes = {}
    for c in cells:
        c0, c1 = nearest(xs, c.x0), nearest(xs, c.x1)
        r0, r1 = nearest(ys, c.y0), nearest(ys, c.y1)
        if c1 <= c0 or r1 <= r0:
            continue
        k = (r0, c0)
        if k in boxes:
            pr1, pc1 = boxes[k]
            boxes[k] = (max(pr1, r1), max(pc1, c1))
        else:
            boxes[k] = (r1, c1)
    # merge a cell with the empty cell below when no rule separates them (finder split one tall cell)
    def has_text(r0, r1, c0, c1):
        rr = fitz.Rect(xs[c0], ys[r0], xs[c1], ys[r1])
        return any(center_in(sp.bbox, rr) and sp.text.strip() for sp in el.spans)
    changed = True
    while changed:
        changed = False
        for (r0, c0), (r1, c1) in sorted(boxes.items()):
            nb = boxes.get((r1, c0))
            if nb and nb[1] == c1 and coverage(el.hs, xs[c0], xs[c1], ys[r1]) < 0.3 \
                    and (not has_text(r1, nb[0], c0, c1) or not has_text(r0, r1, c0, c1)):
                boxes[(r0, c0)] = (nb[0], c1)
                del boxes[(r1, c0)]
                changed = True
                break
    owner = {}
    used = set()
    for (r0, c0), (r1, c1) in sorted(boxes.items()):
        span = {(i, j) for i in range(r0, r1) for j in range(c0, c1)}
        if span & used:
            continue
        used |= span
        a = t.cell(r0, c0)
        if r1 - r0 > 1 or c1 - c0 > 1:
            a = a.merge(t.cell(r1 - 1, c1 - 1))
        c = fitz.Rect(xs[c0], ys[r0], xs[c1], ys[r1])
        owner[(r0, c0)] = (a, c, r0, r1, c0, c1)
    for (r0, c0), (cell, c, r0, r1, c0, c1) in owner.items():
        edges = {
            "top": coverage(el.hs, c.x0, c.x1, c.y0) > 0.6,
            "bottom": coverage(el.hs, c.x0, c.x1, c.y1) > 0.6,
            "left": coverage(el.vs, c.y0, c.y1, c.x0) > 0.6,
            "right": coverage(el.vs, c.y0, c.y1, c.x1) > 0.6,
        }
        set_cell_borders(cell, edges)
        sp = [s for s in el.spans if center_in(s.bbox, c)]
        lines = build_lines(sp)
        p0 = cell.paragraphs[0]
        if not lines:
            p0.paragraph_format.space_before = Pt(0)
            p0.paragraph_format.line_spacing = Pt(1)
            p0.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            continue
        lft, rgt = c.x0 + 2, c.x1 - 2
        paras = group_paragraphs(lines, lft, rgt)
        cur = c.y0 + 0.3
        for k, pl in enumerate(paras):
            pit = para_pitch(pl)
            top = pl[0].base - BOX_RATIO * pit
            sb = max(0, top - cur)
            p, pitch = emit_paragraph(cell, pl, lft, rgt, sb, cell=True, first_para=p0 if k == 0 else None)
            cur = max(cur, top) + pitch * len(pl)
        # tighten pitch for cell paragraphs to avoid row growth
    # continuation cells of vertical merges keep an empty paragraph: make it 1 pt so thin rows stay thin
    for tc in t._tbl.iter(qn("w:tc")):
        tcPr = tc.find(qn("w:tcPr"))
        vm = tcPr.find(qn("w:vMerge")) if tcPr is not None else None
        empty = not any(r.text for r in tc.iter(qn("w:t"))) and tc.find(".//" + qn("w:drawing")) is None
        if empty or (vm is not None and vm.get(qn("w:val")) in (None, "continue")):
            for pe in tc.findall(qn("w:p")):
                from docx.text.paragraph import Paragraph
                pp = Paragraph(pe, None)
                pp.paragraph_format.space_before = Pt(0)
                pp.paragraph_format.space_after = Pt(0)
                pp.paragraph_format.line_spacing = Pt(1)
                pp.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
                mark_size(pp)
    return t


# ---------------------------------------------------------------- document
def float_full_page(run):
    """Turn the run's inline picture into an anchored picture at the page origin, behind text."""
    from lxml import etree
    inline = run._r.find(".//" + qn("wp:inline"))
    WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
    anchor = etree.SubElement(inline.getparent(), f"{{{WP}}}anchor")
    for k, v in dict(distT="0", distB="0", distL="0", distR="0", simplePos="0", relativeHeight="0",
                     behindDoc="1", locked="1", layoutInCell="1", allowOverlap="1").items():
        anchor.set(k, v)
    sp = etree.SubElement(anchor, f"{{{WP}}}simplePos"); sp.set("x", "0"); sp.set("y", "0")
    for tag, rel in (("positionH", "page"), ("positionV", "page")):
        e = etree.SubElement(anchor, f"{{{WP}}}{tag}"); e.set("relativeFrom", rel)
        o = etree.SubElement(e, f"{{{WP}}}posOffset"); o.text = "0"
    for child in list(inline):
        if child.tag.endswith("extent"):
            anchor.append(child)
            break
    ee = etree.SubElement(anchor, f"{{{WP}}}effectExtent")
    for k in ("l", "t", "r", "b"):
        ee.set(k, "0")
    etree.SubElement(anchor, f"{{{WP}}}wrapNone")
    for child in list(inline):
        if child.tag.split("}")[1] in ("docPr", "cNvGraphicFramePr", "graphic"):
            anchor.append(child)
    inline.getparent().remove(inline)


def mark_size(p, half_points=2):
    pPr = p._p.get_or_add_pPr()
    rpr = pPr.find(qn("w:rPr"))
    if rpr is None:
        rpr = OxmlElement("w:rPr"); pPr.append(rpr)
    sz = OxmlElement("w:sz"); sz.set(qn("w:val"), str(half_points)); rpr.append(sz)
    szcs = OxmlElement("w:szCs"); szcs.set(qn("w:val"), str(half_points)); rpr.append(szcs)


def float_at(run, x, y, w, h, behind):
    """Anchor the run's inline picture at page coordinates (pt)."""
    from lxml import etree
    inline = run._r.find(".//" + qn("wp:inline"))
    WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
    anchor = etree.SubElement(inline.getparent(), f"{{{WP}}}anchor")
    for k, v in dict(distT="0", distB="0", distL="0", distR="0", simplePos="0", relativeHeight="251659264",
                     behindDoc="1" if behind else "0", locked="1", layoutInCell="1", allowOverlap="1").items():
        anchor.set(k, v)
    sp = etree.SubElement(anchor, f"{{{WP}}}simplePos"); sp.set("x", "0"); sp.set("y", "0")
    for tag, val in (("positionH", x), ("positionV", y)):
        e = etree.SubElement(anchor, f"{{{WP}}}{tag}"); e.set("relativeFrom", "page")
        o = etree.SubElement(e, f"{{{WP}}}posOffset"); o.text = str(int(round(val * 12700)))
    for child in list(inline):
        if child.tag.endswith("extent"):
            anchor.append(child)
            break
    ee = etree.SubElement(anchor, f"{{{WP}}}effectExtent")
    for k in ("l", "t", "r", "b"):
        ee.set(k, "0")
    etree.SubElement(anchor, f"{{{WP}}}wrapNone")
    for child in list(inline):
        if child.tag.split("}")[1] in ("docPr", "cNvGraphicFramePr", "graphic"):
            anchor.append(child)
    inline.getparent().remove(inline)


def page_break_anchor(doc):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.page_break_before = True
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    pf.line_spacing = Pt(1)
    r = p.add_run("")
    r.font.size = Pt(1)
    mark_size(p)
    return p


def add_field(par, instr):
    r = par.add_run()
    f1 = OxmlElement("w:fldChar"); f1.set(qn("w:fldCharType"), "begin"); r._r.append(f1)
    r2 = par.add_run()
    it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = f" {instr} "; r2._r.append(it)
    r3 = par.add_run()
    f2 = OxmlElement("w:fldChar"); f2.set(qn("w:fldCharType"), "separate"); r3._r.append(f2)
    r4 = par.add_run("1")
    r5 = par.add_run()
    f3 = OxmlElement("w:fldChar"); f3.set(qn("w:fldCharType"), "end"); r5._r.append(f3)
    for r in (r, r2, r3, r4, r5):
        r.font.name = "Arial"; r.font.size = Pt(11)


def setup_hf(section):
    for hdr, align in ((section.header, WD_ALIGN_PARAGRAPH.RIGHT), (section.even_page_header, WD_ALIGN_PARAGRAPH.LEFT)):
        hdr.is_linked_to_previous = False
        p = hdr.paragraphs[0]
        p.alignment = align
        r = p.add_run("TCVN 2737:2023")
        r.bold = True; r.font.name = "Arial"; r.font.size = Pt(11)
    for ftr, align in ((section.footer, WD_ALIGN_PARAGRAPH.RIGHT), (section.even_page_footer, WD_ALIGN_PARAGRAPH.LEFT)):
        ftr.is_linked_to_previous = False
        p = ftr.paragraphs[0]
        p.alignment = align
        add_field(p, "PAGE")


def main():
    src = fitz.open(SRC)
    doc = docx.Document()
    st = doc.styles["Normal"]
    st.font.name = "Arial"; st.font.size = Pt(11)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
    st.paragraph_format.space_after = Pt(0)
    st.paragraph_format.space_before = Pt(0)
    st.paragraph_format.widow_control = False
    st.paragraph_format.line_spacing = 1.0
    # settings: odd/even headers, mirror margins
    settings = doc.settings.element
    for tag in ("w:evenAndOddHeaders",):
        e = OxmlElement(tag); settings.insert(0, e)
    if WPJ:
        compat = settings.find(qn("w:compat"))
        if compat is None:
            compat = OxmlElement("w:compat"); settings.append(compat)
        wpj = OxmlElement("w:wpJustification")
        compat.insert(0, wpj)

    # body element order: first section = cover
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Pt(PAGE_W), Pt(PAGE_H)
    for a in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, a, Pt(0))
    sec.header_distance = Pt(0); sec.footer_distance = Pt(0)
    pg0 = OxmlElement("w:pgNumType"); pg0.set(qn("w:start"), "2"); sec._sectPr.append(pg0)
    pages = list(range(src.page_count)) if ONLY is None else [i - 1 for i in ONLY]

    first_content = True
    for idx in pages:
        page = src[idx]
        if idx == 0:
            pix = page.get_pixmap(dpi=220)
            p = doc.paragraphs[0] if doc.paragraphs else doc.add_paragraph()
            p.paragraph_format.space_before = Pt(0)
            run = p.add_run()
            run.add_picture(io.BytesIO(pix.tobytes("png")), width=Pt(PAGE_W), height=Pt(PAGE_H))
            float_full_page(run)
            p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            p.paragraph_format.line_spacing = Pt(1)
            continue
        if first_content:
            if idx != pages[0] or (ONLY is None):
                new = doc.add_section(WD_SECTION.NEW_PAGE)
            else:
                new = doc.sections[0]
            new.page_width, new.page_height = Pt(PAGE_W), Pt(PAGE_H)
            new.left_margin, new.right_margin = Pt(COL_LEFT), Pt(PAGE_W - COL_RIGHT)
            new.top_margin, new.bottom_margin = Pt(TOP), Pt(BOTTOM)
            new.header_distance, new.footer_distance = Pt(22), Pt(30)
            for old in new._sectPr.findall(qn("w:pgNumType")):
                new._sectPr.remove(old)
            pg = OxmlElement("w:pgNumType"); pg.set(qn("w:start"), str(idx + 1 + PAGE_OFFSET)); new._sectPr.append(pg)
            setup_hf(new)
            first_content = False
            anchor = None
        else:
            anchor = page_break_anchor(doc)
            if MARK:
                mr = anchor.add_run(f"QQP{idx + 1}QQ"); mr.font.size = Pt(1)
        printed = idx + 1 + PAGE_OFFSET  # printed number of this page
        odd = printed % 2 == 1
        left = INSIDE if odd else OUTSIDE
        right = PAGE_W - (OUTSIDE if odd else INSIDE) + SLACK
        elems = analyse(page, idx + 1)
        cursor = TOP + (1 if anchor is not None else 0)
        last_par = None
        pending_lines = []
        prev_kind = None

        def flush():
            nonlocal cursor, last_par, pending_lines, prev_kind
            if not pending_lines:
                return
            prev_kind = "para"
            for pl in group_paragraphs(pending_lines, left, right):
                size = statistics.median([l.size for l in pl])
                pitches = [b.base - a.base for a, b in zip(pl, pl[1:])]
                pitch = statistics.median(pitches) if pitches else 1.489 * size
                top = pl[0].base - BOX_RATIO * pitch
                sb = top - cursor
                p, pitch = emit_paragraph(doc, pl, left, right, sb)
                last_par = p
                cursor = max(cursor, top) + pitch * len(pl) if sb >= 0 else cursor + pitch * len(pl)
                cursor = pl[-1].base - BOX_RATIO * pitch + pitch
            pending_lines = []

        for el in elems:
            if el.kind == "line":
                pending_lines.append(el.line)
                continue
            if el.kind == "cover":
                hold = anchor if anchor is not None else doc.add_paragraph()
                wp = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 8, 8), False); wp.clear_with(255)
                cr = hold.add_run()
                cr.add_picture(io.BytesIO(wp.tobytes("png")), width=Pt(el.rect.width), height=Pt(el.rect.height))
                float_at(cr, el.rect.x0, el.rect.y0, el.rect.width, el.rect.height, behind=False)
                continue
            flush()
            if el.kind == "image":
                r = el.rect
                pix = page.get_pixmap(dpi=el.dpi, clip=r)
                p = doc.add_paragraph()
                pf = p.paragraph_format
                pf.space_before = Pt(max(0, round(r.y0 - cursor, 1)))
                pf.space_after = Pt(0)
                pf.line_spacing = 1.0
                ind = r.x0 - COL_LEFT
                pf.left_indent = Pt(round(ind, 1))
                run = p.add_run()
                run.add_picture(io.BytesIO(pix.tobytes("png")), width=Pt(r.width))
                run.font.size = Pt(1)
                mark_size(p)
                pr = p.add_run(); pr.font.size = Pt(1)
                p.paragraph_format.right_indent = Pt(min(0, COL_RIGHT - r.x1))
                cursor = r.y1 + 0.5
                last_par = p
            elif el.kind == "table":
                gap = el.rect.y0 - cursor
                if last_par is not None:
                    if gap > 0:
                        last_par.paragraph_format.space_after = Pt(round(gap, 1))
                elif prev_kind == "table" or gap > 0:
                    sp = doc.add_paragraph(); sp.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
                    sp.paragraph_format.line_spacing = Pt(max(1, round(gap, 1)))
                    sp.add_run("").font.size = Pt(1)
                emit_table(doc, el, left)
                # paragraph required between tables / after table
                last_par = None
                cursor = el.rect.y1
            prev_kind = el.kind
        flush()
        print(f"page {idx + 1}: {sum(e.kind=='table' for e in elems)} tables, "
              f"{sum(e.kind=='image' for e in elems)} images, {sum(e.kind=='line' for e in elems)} lines", file=sys.stderr)
    doc.core_properties.title = "TCVN 2737:2023 - Tải trọng và tác động"
    doc.save(DST)
    for d in DEBUG:
        print(d, file=sys.stderr)


main()
