import os
import fitz, re, sys, unicodedata
import docx
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'
exec(open(S + 'qa/greek.py', encoding='utf-8').read().split("src = fitz.open")[0].replace("sys.argv[1]", "''"))
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
M = '{http://schemas.openxmlformats.org/officeDocument/2006/math}'
d = docx.Document(os.path.join(S, sys.argv[1]))
parts = []
for el in d.element.body.iter(W + 'p'):
    parts.append(' '.join((t.text or '') for t in el.iter(W + 't', M + 't')))
out = unicodedata.normalize('NFC', ' '.join(parts)).lower()
out = out.replace('ϕ', 'φ')
outw = re.sub(r"[^a-zà-ỹđ0-9Ͱ-Ͽ]+", " ", out)
src = fitz.open(S + 'src.pdf')
miss = 0; tot = 0
for i, p in enumerate(src):
    if i + 1 < CFG["first_body_page"] or not stdcfg.lane_has_page(i + 1): continue   # the pages greek.py counts
    for b in p.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            if not stdcfg.in_lane(i + 1, l['bbox'][1]): continue
            t = unicodedata.normalize('NFC', ''.join(greekify(sp) for sp in l['spans'])).lower().replace('ϕ', 'φ')
            t = re.sub(r"[^a-zà-ỹđ0-9Ͱ-Ͽ]+", " ", t)
            ws = t.split()
            for k, w in enumerate(ws):
                g = re.findall(r"[Ͱ-Ͽ]", w)
                if not g: continue
                ctx = [x for x in ws[max(0, k - 3):k] if len(x) > 1 and not re.search(r"[Ͱ-Ͽ]", x)]
                if len(ctx) < 2: continue
                tot += 1
                key = ' '.join(ctx[-2:])
                ok = False
                for m in re.finditer(re.escape(key), outw):
                    if any(ch in outw[m.end():m.end() + 25] for ch in g):
                        ok = True; break
                if not ok:
                    miss += 1
                    print(i + 1, '|', ' '.join(ws[max(0, k - 4):k + 3]))
print('checked', tot, 'missing', miss)
