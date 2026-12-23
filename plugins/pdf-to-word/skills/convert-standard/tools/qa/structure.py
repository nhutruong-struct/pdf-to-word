"""Structure check: clause numbers and Bảng/Hình captions, in order, source PDF vs docx.

usage: structure.py out.docx
Clause numbers = bold '8.3.1' / 'F.12.2' at the start of a line (source) or of a paragraph (docx).
A source that prints no clause number in bold (a plain Word export, an old retyped standard) is
read in any weight instead, from the lines that start where most numbered lines start (per page
parity); a line "note: ..." before the counts says so.
Captions = 'Bảng X' / 'Hình X' followed by '–', '-' or '−' (U+2212, the Symbol-font dash Word's
autoformat leaves), X like 4, 12a, G1, F.2, 3.1, 7.5.I (continuations '(tiếp theo)/(kết thúc)'
dropped). Lines inside tables are not read on either side (numbers in table cells are not clause
numbers), nor the running header and page number (header_y, footer_y in standard.json).
In a lane (lane.json, scripts/lanes.py) only the lane's part of src.pdf is read.
Both lists must be identical; differences are printed with difflib.
"""
import difflib, os, re, sys, unicodedata, zipfile
from collections import Counter
import fitz
from lxml import etree

for _s in (sys.stdout, sys.stderr):   # Vietnamese output on a Windows cp1252 console
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import stdcfg
CFG = stdcfg.load()
FIRST_PAGE = int(os.environ.get("FIRST_PAGE", CFG["first_body_page"]))
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
NUM = re.compile(r"^((?:\d+|[A-Z])(?:\.\d+)+)(?![\d,])")
CAP = re.compile(r"^(Bảng|Hình) ([A-Z]?\.?\d+(?:\.(?:\d+|[IVX]+))*[a-z]?)\s*[–\-−]")
MARGIN_TOL = 3.0   # pt: a clause number in regular weight starts this close to the clause numbers' margin


def nfc(t):
    return unicodedata.normalize("NFC", t)


src_num, src_cap = [], []
plain_num = []   # clause numbers in regular weight, used when none is bold
for i, p in enumerate(fitz.open(os.path.join(S, "src.pdf"))):
    if i + 1 < FIRST_PAGE or not stdcfg.lane_has_page(i + 1):
        continue
    tabs = None  # table areas, found only on pages with a candidate line

    def in_table(bbox):
        global tabs
        if tabs is None:
            tabs = [fitz.Rect(tb.bbox) for tb in p.find_tables().tables]
        return any(r.contains(fitz.Rect(bbox)) for r in tabs)

    for b in p.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            sp = [s for s in l["spans"] if s["text"].strip()]
            if not sp:
                continue
            t = nfc("".join(s["text"] for s in sp)).strip()
            if stdcfg.in_header_footer(CFG, p, l["bbox"], t, i + 1):   # running header, page number
                continue
            if not stdcfg.in_lane(i + 1, l["bbox"][1]):   # a lane reads only its own part
                continue
            m = NUM.match(t)
            if m and not in_table(l["bbox"]):
                if sp[0]["flags"] & 16:
                    src_num.append(m.group(1))
                else:   # (number, x0, printed page parity: mirrored pages have two left margins)
                    plain_num.append((m.group(1), l["bbox"][0], (i + 1 + int(CFG["page_offset"])) % 2))
            m = CAP.match(t)
            if m and "tiếp theo" not in t and "kết thúc" not in t and not in_table(l["bbox"]):
                src_cap.append(m.group(1) + " " + m.group(2))

if not src_num and plain_num:
    # the clause numbers' own margin, per page parity: where most numbered lines start (the text
    # margin, or a number column left of the text, as in TCVN 4453:1995); a number at the start of
    # a wrapped line elsewhere ("5.2 m" in running text) is not a clause number
    margin = {par: Counter(round(x) for _, x, q in plain_num if q == par).most_common(1)[0][0]
              for par in {q for _, _, q in plain_num}}
    src_num = [n for n, x, q in plain_num if abs(x - margin[q]) <= MARGIN_TOL]
    print("note: no clause number is bold in the source: read in any weight at the left margin")

out_num, out_cap = [], []
x = etree.fromstring(zipfile.ZipFile(os.path.join(S, sys.argv[1])).read("word/document.xml"))
body = x.find(W + "body")
for par in body.iter(W + "p"):
    if par.find(f".//{W}instrText") is not None or par.xpath("ancestor::w:sdt | ancestor::w:tbl",
                                                                namespaces={"w": W[1:-1]}):
        continue
    sty = par.find(f"{W}pPr/{W}pStyle")
    if sty is not None and sty.get(W + "val", "").upper().startswith("TOC"):
        continue
    t = nfc("".join((e.text or "") if e.tag.endswith("}t") else " " for e in par.iter(W + "t", M + "t", W + "tab"))).strip()
    m = NUM.match(t)
    if m:
        out_num.append(m.group(1))
    m = CAP.match(t)
    if m and "tiếp theo" not in t and "kết thúc" not in t:
        out_cap.append(m.group(1) + " " + m.group(2))


def report(name, a, b):
    bad = [op for op in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if op[0] != "equal"]
    print(f"{name}: source {len(a)}, docx {len(b)}, differences {len(bad)}")
    for tag, a0, a1, b0, b1 in bad:
        print(f"  {tag}: source {a[a0:a1]} | docx {b[b0:b1]}   (after {a[a0 - 1] if a0 else '-'})")


report("Clause numbers", src_num, out_num)
report("Captions", src_cap, out_cap)
