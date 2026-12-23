"""Token-level diff: source PDF prose (minus equations, figures, tables, headers) vs output docx prose.

usage: textdiff.py out_f.docx [--all]
Prints the counts and the first REVIEW lines; every REVIEW line is in qa/out/textdiff.txt
(--all prints them all).  qa/reviewsheet.py out.pdf turns that file into crop sheets.

A source line inside a rectangle of ex/rects.json is dropped when the rectangle is a figure
(`@FIG key` or `{img key …}` in src.txt: text in a figure is part of the image).  Inside any
other rectangle (equations, regions retyped as text) it is still compared when it reads as prose
(PROSE_MIN words of two letters or more, outside the math fonts): equation rectangles often take
in the "trong đó / where …" lines around them, which src.txt keeps as text.

In a lane (lane.json, scripts/lanes.py) only the lane's part of src.pdf is compared; in lanes
after the first the output side starts at the first paragraph after the front matter (the lane's
cut).  Source positions stay those of the whole document, so a REVIEW id is
the same in the lane and in the whole document unless the hunk touches the lane's edge.
"""
import os
import fitz, json, re, sys, difflib, unicodedata
import docx
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import stdcfg
CFG = stdcfg.load()
import outfile  # full output to qa/out/textdiff.txt; --all prints it all
outfile.capture("textdiff", lambda l: l.startswith("REVIEW"), lambda l: l.startswith("groups "))
OUT = sys.argv[1]
R = json.load(open(S + 'ex/rects.json', encoding='utf-8'))
src = fitz.open(S + 'src.pdf')
TOK = re.compile(r"\d+(?:,\d+)*|[A-Za-zÀ-ỹđĐ]+")

PROSE_MIN = 3


def prose(text):
    """Enough words of two letters or more for a line to be text, not a formula."""
    return len(re.findall(r"[A-Za-zÀ-ỹđĐ]{2,}", re.sub("[\u0370-\u03ff]", " ", text))) >= PROSE_MIN


def toks(t):
    t = unicodedata.normalize('NFC', t)
    return [w.lower() for w in TOK.findall(t) if not (len(w) == 1 and w.isalpha()) and not re.search("[\u0370-\u03ff]", w)]

# ---- source
SRC_TXT = open(S + 'ex/src.txt', encoding='utf-8').read()
FIG_KEYS = set(re.findall(r"^@FIG (\S+)", SRC_TXT, re.M)) | set(re.findall(r"\{img (\S+)", SRC_TXT))
excl, eq_rects = {}, {}
for name, (pno, x0, y0, x1, y1) in R.items():
    (excl if name in FIG_KEYS else eq_rects).setdefault(pno, []).append(fitz.Rect(x0, y0, x1, y1))
stoks, sloc, sin = [], [], []   # sin: the token is in this lane's part (always True outside a lane)
for i, p in enumerate(src):
    pno = i + 1
    if pno < CFG["first_body_page"]:
        continue
    rects = list(excl.get(pno, []))
    try:
        for tb in p.find_tables().tables:
            rects.append(fitz.Rect(tb.bbox))
    except Exception:
        pass
    for b in p.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            bb = fitz.Rect(l['bbox'])
            if stdcfg.in_header_footer(CFG, p, bb, ''.join(sp['text'] for sp in l['spans']), pno):   # header / footer
                continue
            inside = lambda rs: any(r.intersects(bb) and (r & bb).get_area() > 0.5 * bb.get_area() for r in rs)
            if inside(rects):
                continue
            # drop math-font spans (Symbol / MT Extra / Cambria Math)
            s = ''.join(sp['text'] for sp in l['spans'] if not re.search('Symbol|MT Extra|Math', sp['font']))
            if inside(eq_rects.get(pno, [])) and not prose(s):
                continue
            mine = stdcfg.in_lane(pno, bb.y0)
            for w in toks(s):
                stoks.append(w); sloc.append(pno); sin.append(mine)
# a lane compares the window of its own tokens; positions (and ids) stay whole-document ones
# lane 1 starts where the document does (first Heading 1); a later lane starts at its cut, right
# after the front matter
LANE = bool(stdcfg.lane()) and stdcfg.lane()["lane"] > 1
LO = sin.index(True) if True in sin else len(sin)
HI = len(sin) - sin[::-1].index(True) if True in sin else LO

# ---- output (docx body, skip until first Heading 1)
d = docx.Document(os.path.join(S, OUT))
body = d.element.body
otoks, oloc = [], []
started = False
breaks = 0   # in a lane: page-break-only paragraphs passed (after the TOC, after the foreword)
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
for el in body.iterchildren():
    if el.tag == W + 'p':
        sty = el.find(f'{W}pPr/{W}pStyle')
        if sty is not None and sty.get(W + 'val') in ('Heading1', '1'):
            started = True
        if LANE and not started:
            if el.find(f'.//{W}br') is not None and not ''.join(el.itertext()).strip():
                breaks += 1
                # the body starts after the foreword's page break (build.py writes no foreword
                # page when standard.json has none: then right after the TOC's)
                started = breaks >= (2 if CFG["foreword"] else 1)
            continue
        if el.find('.//{http://schemas.openxmlformats.org/officeDocument/2006/math}oMathPara') is not None:
            continue
        # tabs and line breaks separate words ("SYM $M$<tab>Mô men" must not read "mmô")
        txt = ''.join(' ' if t.tag != W + 't' else (t.text or '') for t in el.iter(W + 't', W + 'tab', W + 'br', W + 'cr'))
        if started:
            for w in toks(txt):
                otoks.append(w); oloc.append(txt[:60])
json.dump({'s': stoks, 'sl': sloc, 'o': otoks, 'ol': oloc, 'lo': LO, 'hi': HI}, open(S + 'qa/toks.json', 'w', encoding='utf-8'), ensure_ascii=False)
print(HI - LO, len(otoks))
sm = difflib.SequenceMatcher(None, stoks[LO:HI], otoks, autojunk=False)
# Group hunks closer than GAP tokens; a group whose letters are the same multiset on both sides
# is reordering noise (subscripts read in another order, symbol glued to the next word): counted, not shown.
# EVERY group printed under REVIEW must be checked by hand against the PDF -- do not dismiss by pattern.
from collections import Counter
GAP = 3
ops = [(tag, a0 + LO, a1 + LO, b0, b1) for tag, a0, a1, b0, b1 in sm.get_opcodes()]
groups, cur = [], None
for k, (tag, a0, a1, b0, b1) in enumerate(ops):
    if tag == 'equal':
        if cur and a1 - a0 > GAP:
            groups.append(cur); cur = None
        continue
    cur = [a0, a1, b0, b1] if cur is None else [cur[0], a1, cur[2], b1]
if cur:
    groups.append(cur)
noise = symbols = 0
review = []
WORDS = {'cho', 'khi', 'xem', 'hai', 'ba', 'hay', 'sau', 'ra', 'min', 'max', 'tin', 'bao', 'nay', 'nhà', 'mái'}
for a0, a1, b0, b1 in groups:
    if Counter(''.join(stoks[a0:a1])) == Counter(''.join(otoks[b0:b1])):
        noise += 1
        continue
    # math symbols read as letters (c_x -> 'cx', z_e -> 'ze', Cyrillic т for m): short ASCII tokens only
    side = stoks[a0:a1] + otoks[b0:b1]
    if side and all(re.fullmatch(r"[a-zтε]{1,3}", w) and w not in WORDS for w in side):
        symbols += 1
        continue
    review.append((a0, a1, b0, b1))
# Each REVIEW line ends with an id [r1a2b3c] (source position + both sides): phase 6 writes it in
# front of its conclusion in qa/review_conclusions.tsv, and gate.py 6 checks that every id has one.
import hashlib
for a0, a1, b0, b1 in review:
    ctx = ' '.join(stoks[max(0, a0 - 4):a0])
    s_, o_ = ' '.join(stoks[a0:a1]), ' '.join(otoks[b0:b1])
    rid = 'r' + hashlib.sha1(f"{a0}|{s_}|{o_}".encode()).hexdigest()[:6]
    print(f"REVIEW p{sloc[min(a0, len(sloc)-1)]} ...{ctx} | SRC: {s_[:200]} | OUT: {o_[:200]} [{rid}]")
print(f'groups {len(groups)}: reorder-noise {noise}, symbol-only {symbols}, to review {len(review)}')
