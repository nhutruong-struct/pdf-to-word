"""Greek letters: count per letter in the source text (outside figures) and in out.pdf.

usage: greek.py out.pdf
Prints `letter source output` per letter.  The counts are a pointer, not a proof: they cover the
whole document, and Word math subscripts and superscripts come out of out.pdf garbled, so a letter
inside an equation can be counted wrong on either side.  Greek letters inside equations are
confirmed on the qa/eqsheet.py images only; look at the text around a difference with
qa/greekctx.py out_f.docx.  φ (U+03C6) and ϕ (U+03D5) also get a combined row: Word's math font
draws them the other way round from many source fonts, so the code point the docx needs for the
shape the page shows may be the other one (reference/lessons.md, TCVN 10304:2025).
"""
import os
import fitz, json, re, sys, collections, unicodedata
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import stdcfg
CFG = stdcfg.load()
SYM = dict(zip("abgdezhqiklmnxprstufcywjJDFGLPQSWY", "αβγδεζηθικλμνξπρστυφχψωϕϑΔΦΓΛΠΘΣΩΨ"))
R = json.load(open(S + 'ex/rects.json', encoding='utf-8'))
excl = {}
for n, (pno, *r) in R.items():
    if n.startswith('p') and re.match(r'p\d+_\d+$', n):
        excl.setdefault(pno, []).append(fitz.Rect(r))
def greekify(sp):
    t = sp['text']
    if 'Symbol' in sp['font']:
        t = ''.join(SYM.get(ch, ch) if ch.isascii() else ch for ch in t)
    t = ''.join(SYM.get(chr(ord(c) - 0xF000), c) if 0xF020 <= ord(c) <= 0xF0FF else c for c in t)
    return t
src = fitz.open(S + 'src.pdf')
sc = collections.defaultdict(collections.Counter)
for i, p in enumerate(src):
    pno = i + 1
    if pno < CFG["first_body_page"] or not stdcfg.lane_has_page(pno): continue
    rects = excl.get(pno, [])
    for b in p.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            bb = fitz.Rect(l['bbox'])
            if any(r.intersects(bb) and (r & bb).get_area() > .5 * bb.get_area() for r in rects): continue
            if not stdcfg.in_lane(pno, bb.y0): continue   # a lane counts only its own part
            for sp in l['spans']:
                for ch in greekify(sp):
                    if 'Ͱ' <= ch <= 'Ͽ': sc[pno][ch] += 1
d = fitz.open(os.path.join(S, sys.argv[1]))
oc = collections.Counter(); scount = collections.Counter()
for p in sc.values(): scount.update(p)
for p in d:
    for ch in unicodedata.normalize('NFKC', p.get_text()):
        if 'Ͱ' <= ch <= 'Ͽ': oc[ch] += 1
for ch in sorted(set(scount) | set(oc)):
    print(ch, scount[ch], oc[ch])
if {'φ', 'ϕ'} & (set(scount) | set(oc)):
    print('φ+ϕ', scount['φ'] + scount['ϕ'], oc['φ'] + oc['ϕ'],
          '(check the shape of each on the eqsheet images, not the code point)')
print('note: whole-document counts; letters inside equations are confirmed on the eqsheet images')
json.dump({k: dict(v) for k, v in sc.items()}, open(S + 'qa/greek_src.json', 'w', encoding='utf-8'), ensure_ascii=False)
