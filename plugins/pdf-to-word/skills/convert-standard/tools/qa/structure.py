"""Structure check: clause numbers and Bảng/Hình captions, in order, source PDF vs docx.

usage: structure.py out.docx
Clause numbers = bold '8.3.1' / 'F.12.2' at the start of a line (source) or of a paragraph (docx).
Captions = 'Bảng X' / 'Hình X' followed by '–' or '-', X like 4, 12a, G1, F.2, 3.1, 7.5.I
(continuations '(tiếp theo)/(kết thúc)' dropped). Lines inside tables are not read on either side
(numbers in table cells are not clause numbers).
In a lane (lane.json, scripts/lanes.py) only the lane's part of src.pdf is read.
Both lists must be identical; differences are printed with difflib.
"""
import difflib, os, re, sys, unicodedata, zipfile
import fitz
from lxml import etree

S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import stdcfg
CFG = stdcfg.load()
FIRST_PAGE = int(os.environ.get("FIRST_PAGE", CFG["first_body_page"]))
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
NUM = re.compile(r"^((?:\d+|[A-Z])(?:\.\d+)+)(?![\d,])")
CAP = re.compile(r"^(Bảng|Hình) ([A-Z]?\.?\d+(?:\.(?:\d+|[IVX]+))*[a-z]?)\s*[–-]")


def nfc(t):
    return unicodedata.normalize("NFC", t)


src_num, src_cap = [], []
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
            if not sp or l["bbox"][1] < 50 or l["bbox"][3] > p.rect.height - 50:
                continue
            if not stdcfg.in_lane(i + 1, l["bbox"][1]):   # a lane reads only its own part
                continue
            t = nfc("".join(s["text"] for s in sp)).strip()
            m = NUM.match(t)
            if m and sp[0]["flags"] & 16 and not in_table(l["bbox"]):
                src_num.append(m.group(1))
            m = CAP.match(t)
            if m and "tiếp theo" not in t and "kết thúc" not in t and not in_table(l["bbox"]):
                src_cap.append(m.group(1) + " " + m.group(2))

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
