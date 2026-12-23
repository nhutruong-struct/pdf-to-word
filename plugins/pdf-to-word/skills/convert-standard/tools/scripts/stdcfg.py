"""Per-standard settings, read from <work folder>/standard.json (see templates/standard.json)."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULTS = {
    "code": "TCVN xxxx:yyyy",               # header + cover, e.g. "TCVN 2737:2023"
    "file_stem": "",                       # file names in the library, e.g. "TCVN 2737-2023"
    "header_title": "",                     # right side of the header, e.g. "Tải trọng và tác động"
    "header_rule": True,                    # thin line under the running header; false leaves it out
    "cover_emblem": "T C V N",              # big letters at the top left of the cover; "" leaves them out
    "cover_kind": "TIÊU CHUẨN QUỐC GIA",    # kind of document next to them, e.g. "TIÊU CHUẨN VIỆT NAM"; "" leaves it out
    "cover_title": "",                      # big title on the cover (upper case)
    "cover_subtitle": "",                   # optional second line, e.g. "TIÊU CHUẨN THIẾT KẾ"
    "cover_subtitle_place": "title",        # "title": under the title (bold); "code": under the code, e.g. "Xuất bản lần 2"
    "cover_title_en": "",                   # English title, italic
    "cover_place_year": "",                 # e.g. "HÀ NỘI – 2023"
    "cover_national_standard_en": "",       # optional small line under the band, e.g. "NATIONAL STANDARD"
    "foreword": [],                         # "Lời nói đầu" paragraphs, copied verbatim; **bold**, *italic*, \* as in src.txt
    "foreword_in_toc": False,               # list "Lời nói đầu" in the TOC (when the source TOC lists it)
    "toc_levels": 2,                        # heading levels in the TOC: 2 = "#" and "##", 3 adds "###"
    "t_tab_stops": [2.0, 7.0],              # tab stops (cm) of "@T" lines; "@T[3,8] ..." sets them per line
    "doc_title": "",                        # Word document property; default "<code> – <header_title>"
    "doc_subject": "Tiêu chuẩn quốc gia",   # Word document property Subject, e.g. "Quy chuẩn kỹ thuật quốc gia"
    "doc_author": "",                       # Word document properties Author and Last modified by
    "skip_pages": [],                       # source pages left out of the draft (cover back, TOC, foreword...)
    "first_body_page": 1,                   # first source page the QA scripts compare
    "page_offset": 1,                       # printed page number = PDF page + page_offset (sets inner/outer margin)
    "margin_left": 56.7,                    # text block of the source: pt from the left page edge to the text on an odd printed page
    "margin_right": 42.6,                   # ... and from the text to the right page edge (gate.py 0 measures both)
    "mirror_margins": True,                 # even printed pages swap the two margins (inside/outside); false: every page as the odd ones
    "header_y": 50.0,                      # running header ends above this y (pt): text above it is dropped
    "footer_y": 788.0,                      # page number starts below this y (pt): text below it is dropped
    "glue_split": {},                       # extra glued words for this standard: {"giátrị": "giá trị"}
    "max_lanes": 3,                         # lanes (scripts/lanes.py) a coordinator runs at the same time
    "no_space": [],                         # regexes for text the build's spacing rules leave as written: ["\\(\\d+\\)P"]
    "table_fix": {},                        # whole-paragraph fixes for cells tables.json read wrongly
    "merge_figs": {},                       # figures to merge: {"<caption prefix>": null | "<start text>"}, see merge_figs.py
    "landscape_tables": [],                 # tables set on landscape pages: ["Table 6", ["Table 7", "Table 8"]] (a list = consecutive tables sharing one landscape section)
    "landscape_table_pt": None,             # font size of landscape tables, e.g. 9 for 20+ numeric columns; None keeps the normal table size
    "gate_accept": {},                      # checked-by-eye exceptions for qa/gate.py: {"table numbers": {"4": "reason"}, "spacing": {"Rbtb": "reason"}, "structure": {"1.1 -> 11.1": "reason"}}
}


def load():
    cfg = dict(DEFAULTS)
    path = os.path.join(ROOT, "standard.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            cfg.update(json.load(f))
    if not cfg["doc_title"]:
        cfg["doc_title"] = cfg["code"] + (" – " + cfg["header_title"] if cfg["header_title"] else "")
    return cfg



def in_header_footer(cfg, page, bbox, text="", pno=None):
    """True if a text box (a line or a word) of page `page` is the running header or footer.

    Portrait pages: the box ends above header_y or starts below footer_y.
    Landscape pages (a book page printed turned, as for a wide table): header_y and footer_y are
    portrait coordinates and do not apply.  Such pages carry the header and page number at
    varying places, often twice (along the long side and, as vertical text, along the short side).
    There a box is dropped when its text is the header (the document code or a word of it) or the
    printed page number (pno + page_offset, pno 1-based), and it lies near an edge of the page
    (within the larger header/footer band plus 30 pt)."""
    hy, fy = float(cfg["header_y"]), float(cfg["footer_y"])
    w, h = page.rect.width, page.rect.height
    x0, y0, x1, y1 = bbox[:4]
    if w <= h:
        return y1 < hy or y0 > fy
    t = " ".join(text.split())
    if not t:
        return False
    code = cfg["code"]
    marks = set(code.split()) | {code}
    if pno is not None:
        marks.add(str(pno + int(cfg["page_offset"])))
    if t not in marks and not t.startswith(code):
        return False
    edge = max(hy, w - fy) + 30   # w is the portrait page height here
    return min(x0, y0, w - x1, h - y1) < edge


# ---- lanes: a lane is a page-range part of a long standard worked on in its own folder,
# lanes/<k>/ in the work folder (scripts/lanes.py).  Its lane.json gives the part of the source
# it holds: from "start" [page, y] to just before "end" [page, y] (null: the end of the document).
# Every check reads only that part of src.pdf, so a lane's out.pdf is compared with its own pages.
_LANE = None


def lane():
    """The lane.json of this folder as a dict, or {} in a whole work folder."""
    global _LANE
    if _LANE is None:
        path = os.path.join(ROOT, "lane.json")
        _LANE = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    return _LANE


def in_lane(pno, y):
    """True when the point (page pno, 1-based; y in pt) of src.pdf lies in this folder's part."""
    ln = lane()
    if not ln:
        return True
    start, end = ln["start"], ln.get("end")
    if (pno, y) < (start[0], start[1]):
        return False
    return end is None or (pno, y) < (end[0], end[1])


def lane_has_page(pno):
    """True when some of page pno lies in this folder's part (a quick filter before in_lane)."""
    ln = lane()
    if not ln:
        return True
    end = ln.get("end")
    return ln["start"][0] <= pno and (end is None or pno <= end[0])
