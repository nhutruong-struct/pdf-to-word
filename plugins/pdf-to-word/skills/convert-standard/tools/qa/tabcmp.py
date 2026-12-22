"""Table numbers: the numbers in each source table (src.pdf) against the same table in the docx.

usage: tabcmp.py out_f.docx [--all] [key,key...]
Prints the DIFF lines and a count; every line (OK and DIFF, with source pages) is in
qa/out/tabcmp.txt (--all prints them all).  With table keys it also prints their source text.
It compares the numbers of each table only: values out of line with their rows, lost fraction
bars or bars over symbols, and merged notes still give OK, so every table is also checked by eye.
A table area that lies inside a figure rect of ex/rects.json (a continuation page cropped as a
figure) is not read; each one gets a WARN line naming the table, page and rect.
"""
import os
import fitz, re, sys, collections, unicodedata
import docx
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'
sys.path.insert(0, S + 'scripts')
import stdcfg  # first_body_page; in a lane (lane.json) only the lane's part of src.pdf is read
CFG = stdcfg.load()
FIRST = int(CFG['first_body_page'])
import outfile  # full output to qa/out/tabcmp.txt; --all (or table keys) prints it all
if len(sys.argv) > 2 and "--all" not in sys.argv:
    sys.argv.append("--all")
outfile.capture("tabcmp", lambda l: l.startswith("DIFF"), lambda l: l.startswith("tables:"))
NUM = re.compile(r"\d+(?:,\d+)?")
def nums(t):
    t = unicodedata.normalize('NFC', t)
    return NUM.findall(t)
CAP = re.compile(r"^\s*Bảng\s+([A-Z]?\.?\d+(?:\.\d+)*[ab]?)\b")   # Bảng 4, 12a, F.2, 3.1


def is_dash_caption(s):
    """A caption line has a dash after the number: "Bảng 3 – Title" or "Bảng 3.1 - Title"."""
    return '–' in s or ' - ' in s
# ---- source
src = fitz.open(S + 'src.pdf')
import json as _j
_R = _j.load(open(S + 'ex/rects.json', encoding='utf-8'))
FIGR = collections.defaultdict(list)
for _n, (_p, *_r) in _R.items():
    FIGR[_p].append((_n, fitz.Rect(_r)))
def fig_of(pno, bb):
    """Name of the figure rect that holds most of the area bb, or None."""
    bb = fitz.Rect(bb)
    return next((n for n, r in FIGR[pno] if r.intersects(bb) and (r & bb).get_area() > 0.5 * bb.get_area()), None)
def is_fig(pno, bb):
    return fig_of(pno, bb) is not None
warns = []
sc = collections.defaultdict(collections.Counter)
spages = collections.defaultdict(set)   # table -> source pages (gate.py --pages)
cur = None
for i, p in enumerate(src):
    if i + 1 < FIRST or not stdcfg.lane_has_page(i + 1): continue
    tabs = [t for t in p.find_tables().tables if stdcfg.in_lane(i + 1, t.bbox[1])]
    caps = []
    for b in p.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            s = ''.join(sp['text'] for sp in l['spans'])
            m = CAP.match(s)
            if m and (is_dash_caption(s) or 'tiếp' in s or 'kết thúc' in s) and len(s) < 200:
                caps.append((l['bbox'][1], m.group(1)))
    for tb in sorted(tabs, key=lambda t: t.bbox[1]):
        prev = [c for c in caps if c[0] < tb.bbox[1]]
        key = prev[-1][1] if prev else cur
        fig = fig_of(i + 1, tb.bbox)
        if fig:
            warns.append(f"WARN {key} p{i + 1}: table area inside figure rect {fig} is not read; "
                         "compare its numbers by eye or by script")
            continue
        cur = key
        txt = p.get_text(clip=fitz.Rect(tb.bbox))
        sc[key].update(nums(txt))
        spages[key].add(i + 1)
    if caps:
        cur = caps[-1][1]
# ---- output
d = docx.Document(os.path.join(S, sys.argv[1]))
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
M = '{http://schemas.openxmlformats.org/officeDocument/2006/math}'
oc = collections.defaultdict(collections.Counter)
cur = None
for el in d.element.body.iterchildren():
    if el.tag == W + 'p':
        s = ''.join(t.text or '' for t in el.iter(W + 't'))
        m = CAP.match(s)
        if m and is_dash_caption(s):
            cur = m.group(1)
    elif el.tag == W + 'tbl':
        txt = ' '.join(t.text or '' for t in el.iter(W + 't', M + 't'))
        oc[cur].update(nums(txt))
n_ok = n_grid = 0
for k in sorted(set(sc) | set(oc), key=str):
    a, b = sc[k], oc[k]
    miss, extra = a - b, b - a
    flag = 'OK ' if not miss and not extra else 'DIFF'
    pages = ','.join(map(str, sorted(spages[k]))) or '-'
    print(flag, k, 'src', sum(a.values()), 'out', sum(b.values()), '| missing', dict(miss), '| extra', dict(extra), '| pages', pages)
    n_ok += flag == 'OK '
    n_grid += sum(a.values()) == 0
for w in warns:
    print(w)
print(f'tables: {len(set(sc) | set(oc))}, OK {n_ok}, DIFF {len(set(sc) | set(oc)) - n_ok} (of them src 0, hand-typed @GRID: {n_grid})')

if len(sys.argv) > 2:
    # sequences for chosen keys
    seq_s = collections.defaultdict(list); cur = None
    for i, p in enumerate(src):
        if i + 1 < FIRST or not stdcfg.lane_has_page(i + 1): continue
        tabs = [t for t in p.find_tables().tables if stdcfg.in_lane(i + 1, t.bbox[1])]
        caps = []
        for b in p.get_text('dict')['blocks']:
            for l in b.get('lines', []):
                s = ''.join(sp['text'] for sp in l['spans'])
                m = CAP.match(s)
                if m and (is_dash_caption(s) or 'tiếp' in s or 'kết thúc' in s) and len(s) < 200:
                    caps.append((l['bbox'][1], m.group(1)))
        for tb in sorted([t for t in tabs if not is_fig(i + 1, t.bbox)], key=lambda t: t.bbox[1]):
            prev = [c for c in caps if c[0] < tb.bbox[1]]
            key = prev[-1][1] if prev else cur; cur = key
            seq_s[key].append((i + 1, [round(x) for x in tb.bbox], ' '.join(p.get_text(clip=fitz.Rect(tb.bbox)).split())))
        if caps: cur = caps[-1][1]
    for k in sys.argv[2].split(','):
        print('=====', k)
        for x in seq_s[k]: print('SRC', x[0], x[1], x[2][:1500])
