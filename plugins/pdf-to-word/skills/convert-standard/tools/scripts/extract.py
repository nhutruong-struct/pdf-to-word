"""Extract a structured draft (markup + tables + crops) from the PDF, reusing conv.py's page analysis."""
import json, os, re, sys, statistics
import fitz
from subfix import fix_ten_power

S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = sys.argv[1]
OUT = sys.argv[2]
os.makedirs(OUT + "/img", exist_ok=True)
src_code = open(S + "/scripts/conv.py", encoding="utf-8").read().rsplit("\nmain()", 1)[0]
sys.argv = ["conv", SRC, "/dev/null"]
G = {"__name__": "convmod"}
exec(compile(src_code, "conv.py", "exec"), G)
analyse, group_paragraphs, build_lines = G["analyse"], G["group_paragraphs"], G["build_lines"]
cluster_vals, nearest, coverage, center_in = G["cluster_vals"], G["nearest"], G["coverage"], G["center_in"]
text_cols = G["text_cols"]   # text block of a page, from standard.json margin_left/right, mirror_margins
PAGE_OFFSET = G["PAGE_OFFSET"]
# page 1 is the cover when the body starts later (first_body_page > 1); a source whose body starts
# on page 1 (a web print, a standard with no cover) is read from page 1
FIRST_PAGE = 1 if int(G["_CFG"]["first_body_page"]) <= 1 else 2

VIET = re.compile(r"[a-zà-ỹđ]{2,}", re.I)


def span_kind(sp, ln):
    if sp.size < 0.85 * ln.size:
        return "sup" if sp.base < ln.base - 0.12 * ln.size else "sub"
    return "base"


def line_markup(ln):
    """Inline markup: $...$ math (with _{} ^{}), **bold**, *italic text*."""
    out = []  # list of (mode, text)  mode: t, m, b, i
    for sp in ln.spans:
        t = sp.text
        if not t:
            continue
        if sp.lead:   # the space the span began with (cut by conv.Span): "≤" + " 0,25" stays "≤ 0,25"
            t = " " + t
        k = span_kind(sp, ln)
        greek = any("Ͱ" <= c <= "Ͽ" or c in "∑√∞" for c in t)
        if k != "base":
            tt = t.strip()
            if not tt:
                continue
            frag = ("_{" if k == "sub" else "^{") + tt + "}"
            if out and out[-1][0] == "m":
                out[-1] = ("m", out[-1][1].rstrip() + frag)
            else:
                # attach to the previous word as math
                if out and out[-1][0] == "t":
                    prev = out[-1][1]
                    m = re.search(r"(\S+)$", prev)
                    if m:
                        out[-1] = ("t", prev[:m.start()])
                        out.append(("m", m.group(1) + frag))
                        continue
                out.append(("m", "{}" + frag))
            continue
        if sp.italic and not sp.bold and len(VIET.findall(t)) < 2:
            mode = "m"
        elif greek and "Symbol" in sp.font and len(VIET.findall(t)) < 1:
            mode = "m"
        elif sp.bold:
            mode = "b"
        elif sp.italic:
            mode = "i"
        else:
            mode = "t"
        if mode == "m":
            lead = t[: len(t) - len(t.lstrip())]
            trail = t[len(t.rstrip()):]
            core = t.strip()
            if lead:
                out.append(("t", lead))
            if out and out[-1][0] == "m":
                out[-1] = ("m", out[-1][1] + core)
            else:
                out.append(("m", core))
            if trail:
                out.append(("t", trail))
        elif out and out[-1][0] == mode:
            out[-1] = (mode, out[-1][1] + t)
        else:
            out.append((mode, t))
    s = ""
    for mode, t in out:
        if mode == "t":
            s += t
        elif mode == "m":
            s += "$" + t + "$" if t else ""
        elif mode == "b":
            core = t.strip()
            s += t[: len(t) - len(t.lstrip())] + ("**" + core + "**" if core else "") + t[len(t.rstrip()):]
        else:
            core = t.strip()
            s += t[: len(t) - len(t.lstrip())] + ("*" + core + "*" if core else "") + t[len(t.rstrip()):]
    return re.sub(r"\s+", " ", s).strip()


def para_markup(pl):
    txt = " ".join(line_markup(l) for l in pl)
    txt = re.sub(r"\$\s*\$", "", txt)
    return txt


def table_json(el, pno, k):
    cells = el.cells
    xs = cluster_vals([c.x0 for c in cells] + [c.x1 for c in cells])
    ys = cluster_vals([c.y0 for c in cells] + [c.y1 for c in cells])

    def drawn_y(y):
        return any(abs(p - y) <= 1.6 and s1 - s0 > 3 and s1 > xs[0] and s0 < xs[-1] for s0, s1, p in el.hs)
    keep = [ys[0]]
    for i in range(1, len(ys) - 1):
        y = ys[i]
        crossed = any(c.y0 < y - 2 and c.y1 > y + 2 for c in cells)
        if drawn_y(y) or (y - keep[-1] >= 8 and ys[i + 1] - y >= 8 and not crossed):
            keep.append(y)
    keep.append(ys[-1])
    ys = keep
    boxes = {}
    for c in cells:
        c0, c1 = nearest(xs, c.x0), nearest(xs, c.x1)
        r0, r1 = nearest(ys, c.y0), nearest(ys, c.y1)
        if c1 <= c0 or r1 <= r0:
            continue
        kk = (r0, c0)
        if kk in boxes:
            a, b = boxes[kk]
            boxes[kk] = (max(a, r1), max(b, c1))
        else:
            boxes[kk] = (r1, c1)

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
    used = set()
    out_cells = []
    for (r0, c0), (r1, c1) in sorted(boxes.items()):
        span = {(i, j) for i in range(r0, r1) for j in range(c0, c1)}
        if span & used:
            continue
        used |= span
        c = fitz.Rect(xs[c0], ys[r0], xs[c1], ys[r1])
        sp = [s for s in el.spans if center_in(s.bbox, c)]
        lines = build_lines(sp)
        paras = group_paragraphs(lines, c.x0 + 2, c.x1 - 2) if lines else []
        plist = []
        for pl in paras:
            mids = [abs((l.x0 + l.x1) / 2 - (c.x0 + c.x1) / 2) for l in pl]
            al = "c" if max(mids) < 4 and (c.x1 - c.x0) > 20 and len(pl) < 4 else "l"
            if al == "l" and all(l.x1 > c.x1 - 6 for l in pl) and all(l.x0 > c.x0 + 8 for l in pl):
                al = "r"
            plist.append({"t": fix_ten_power(para_markup(pl)), "y": round(min(l.bbox.y0 for l in pl), 1), "y1": round(max(l.bbox.y1 for l in pl), 1), "a": al,
                          "b": all(s.bold for l in pl for s in l.spans if s.text.strip())})
        out_cells.append({"r0": r0, "r1": r1, "c0": c0, "c1": c1, "paras": plist})
    tid = f"p{pno}t{k}"
    # ---- refine: split rows at paragraph tops that no other paragraph straddles (items that line up across columns)
    cuts = []
    for i in range(len(ys) - 1):
        a, b = ys[i], ys[i + 1]
        inrow = [c for c in out_cells if ys[c["r0"]] <= a + 0.5 and ys[c["r1"]] >= b - 0.5]
        if len(inrow) < 2:
            continue
        allp = [p for c in inrow for p in c["paras"] if a - 1 < p["y"] < b]
        cand = sorted(p["y"] for p in allp if a + 3 < p["y"] < b - 3)
        for y in cand:
            cut = y - 1.0
            if any(p["y"] < cut - 0.5 and p["y1"] > cut + 1.5 for p in allp):
                continue
            if cuts and abs(cuts[-1] - cut) < 3:
                continue
            if not any(p["y"] < cut - 0.5 for p in allp):
                continue
            cuts.append(cut)
    newys = sorted(set(ys) | set(cuts))
    rows = []
    for c in out_cells:
        y0, y1 = ys[c["r0"]], ys[c["r1"]]
        sub = [k for k in range(len(newys) - 1) if newys[k] >= y0 - 0.5 and newys[k + 1] <= y1 + 0.5]
        starts = {sub[0]: []}
        cur = sub[0]
        for p in c["paras"]:
            k = max(k for k in sub if newys[k] <= p["y"] + 1.2) if any(newys[k] <= p["y"] + 1.2 for k in sub) else sub[0]
            if k != cur and k > cur:
                cur = k
                starts[cur] = []
            starts[cur].append(p)
        ks = sorted(starts)
        for j, k in enumerate(ks):
            end = ks[j + 1] if j + 1 < len(ks) else sub[-1] + 1
            rows.append({"r0": k, "r1": end, "c0": c["c0"], "c1": c["c1"], "paras": starts[k],
                         "hide_top": k != sub[0], "hide_bottom": end <= sub[-1], "y0": newys[k], "y1": newys[end]})
    for c in list(rows):
        c["va"] = "t"
        if len(c["paras"]) == 1:
            p = c["paras"][0]
            mates = [q for o in rows if o is not c and o["r0"] == c["r0"] for q in o["paras"]]
            if mates and p["y"] - min(q["y"] for q in mates) > 2.5 and abs(p["y1"] - max(q["y1"] for q in mates)) < 2.5:
                c["va"] = "b"
                if c["r1"] - c["r0"] > 1:
                    rest = dict(c); rest["paras"] = []; rest["r0"] = c["r0"] + 1; rest["hide_top"] = True; rest["va"] = "t"
                    c["r1"] = c["r0"] + 1; c["hide_bottom"] = True
                    rows.append(rest)
    return {"id": tid, "widths": [round(xs[i + 1] - xs[i], 1) for i in range(len(xs) - 1)],
            "nrows": len(newys) - 1, "cells": rows}


RECTS = {}
# glyph codes of a math font subset with no text mapping: Word's Cambria Math stack "+100 over 0"
# reaches the text layer as '#$""' over '"' (TCVN 1651-2:2018) and the draft as $là^{#$""}_{"}$
GARBLED = re.compile(r"[!\"#$%&']+")


def garbled_math(page, pno):
    """[(pno, x, y, text)] of math-font spans whose text is only such codes."""
    out = []
    for b in page.get_text("rawdict")["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                t = "".join(c["c"] for c in s["chars"]).strip()
                if t and "Cambria" in s["font"] and "Math" in s["font"] and GARBLED.fullmatch(t):
                    out.append((pno, round(s["bbox"][0]), round(s["bbox"][1]), t))
    return out


def main():
    doc = fitz.open(SRC)
    md = []
    tables = {}
    if FIRST_PAGE == 1:
        print("page 1 read: first_body_page is 1 (no cover page)", file=sys.stderr)
    garbled = []
    for idx in range(FIRST_PAGE - 1, doc.page_count):
        page = doc[idx]
        pno = idx + 1
        garbled += garbled_math(page, pno)
        printed = pno + PAGE_OFFSET
        left, right = text_cols(page.rect.width, printed)
        right += 1
        elems = analyse(page, pno)
        md.append(f"\n%% ---- page {pno} (printed {printed})")
        pend = []
        tk = ik = 0

        def flush():
            nonlocal pend
            if pend:
                for pl in group_paragraphs(pend, left, right):
                    sz = statistics.median([l.size for l in pl])
                    x0 = pl[0].x0 - left
                    md.append(f"@P[{sz:.1f},{x0:.0f}] " + para_markup(pl))
            pend = []
        for el in elems:
            if el.kind == "line":
                pend.append(el.line)
                continue
            if el.kind == "cover":
                continue
            flush()
            if el.kind == "image":
                ik += 1
                name = f"p{pno}_{ik}"
                pix = page.get_pixmap(dpi=300, clip=el.rect)
                pix.save(f"{OUT}/img/{name}.png")
                kind = "FIG" if el.dpi == G["DPI_FIG"] else "EQ"
                if el.rect.height < 4:
                    kind = "RULE"
                # text inside the band, as a hint
                inner = [s["text"] for b in page.get_text("dict", clip=el.rect)["blocks"] if b["type"] == 0
                         for l in b["lines"] for s in l["spans"]]
                hint = " ".join(t.strip() for t in inner if t.strip())[:300]
                RECTS[name] = [pno, el.rect.x0, el.rect.y0, el.rect.x1, el.rect.y1]
                md.append(f"@{kind} {name} [{el.rect.width:.0f}x{el.rect.height:.0f}] %% {hint}")
            elif el.kind == "table":
                tk += 1
                tj = table_json(el, pno, tk)
                tables[tj["id"]] = tj
                md.append(f"@TABLE {tj['id']}")
        flush()
        print(pno, file=sys.stderr, end=" ")
    open(OUT + "/draft.md", "w", encoding="utf-8").write("\n".join(md) + "\n")
    json.dump(RECTS, open(OUT + "/rects.json", "w", encoding="utf-8"))
    json.dump(tables, open(OUT + "/tables.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if G["DEBUG"]:   # text conv.py's page analysis left out (hidden text, chart labels, rejected tables)
        print("\n" + "\n".join(G["DEBUG"]), file=sys.stderr)
    if garbled:   # the draft has these as garbage: type each one from the page image
        print(f"\nunreadable math glyphs ({len(garbled)}; a stacked sub/superscript such as a tolerance "
              "+100 over 0?): type them from the page image", file=sys.stderr)
        for pno, x, y, t in garbled:
            print(f"p{pno} at x {x}, y {y}: {t!r}", file=sys.stderr)


main()
