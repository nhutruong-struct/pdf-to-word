"""Table words: the words in each source table (src.pdf) against the same table in the docx.

usage: tabwords.py out_f.docx [key,key...]
Prints one OK or DIFF line per table key with the word counts and the words missing from or
extra in the docx.  With table keys it also prints their source text.  Words with Greek letters
are left out, and a table area that lies mostly inside a figure rect of ex/rects.json is not read.
"""
import os
import fitz, re, sys, collections, unicodedata
import docx
S =os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'
sys.path.insert(0, S + 'scripts')
import stdcfg  # first_body_page; in a lane (lane.json) only the lane's part of src.pdf is read
CFG = stdcfg.load()
FIRST = int(CFG['first_body_page'])
NUM = re.compile(r"[a-zà-ỹđ]{2,}")
def nums(t):
    t = unicodedata.normalize('NFC', t)
    return [w for w in NUM.findall(t.lower()) if not re.search("[\u0370-\u03ff]", w)]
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
    FIGR[_p].append(fitz.Rect(_r))
def is_fig(pno, bb):
    bb = fitz.Rect(bb)
    return any((r & bb).get_area() > 0.5 * bb.get_area() for r in FIGR[pno] if r.intersects(bb))
sc = collections.defaultdict(collections.Counter)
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
    for tb in sorted([t for t in tabs if not is_fig(i + 1, t.bbox)], key=lambda t: t.bbox[1]):
        prev = [c for c in caps if c[0] < tb.bbox[1]]
        key = prev[-1][1] if prev else cur
        cur = key
        txt = p.get_text(clip=fitz.Rect(tb.bbox))
        sc[key].update(nums(txt))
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
for k in sorted(set(sc) | set(oc), key=str):
    a, b = sc[k], oc[k]
    miss, extra = a - b, b - a
    flag = 'OK ' if not miss and not extra else 'DIFF'
    print(flag, k, 'src', sum(a.values()), 'out', sum(b.values()), '| missing', dict(miss), '| extra', dict(extra))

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
