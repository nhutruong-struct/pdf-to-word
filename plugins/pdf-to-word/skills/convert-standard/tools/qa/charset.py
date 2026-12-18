"""Character-set check: letters of other scripts inside words, and invisible or private-use characters.

usage: charset.py out.docx | ex/src.txt | ex/draft.md [--all]   (path relative to the work folder or absolute)
Prints the count and the first suspects; the full list is in qa/out/charset.txt (--all prints it).
A .docx is read paragraph by paragraph (body and tables, text of w:t and m:t); any other file
line by line, without `%%` comments, with `$...$` read as math.  Reports, grouped by token:
- [cyrillic] a Cyrillic letter in a token that also has a Latin letter or a digit ("В25"), that
  is a single letter ("В"), or whose Cyrillic letters all look like Latin ones ("СССР"); real
  Cyrillic words such as "СНиП" are not reported.  Checked in text and math;
- [greek] a Greek letter inside a token that also has a Latin letter, in text only ("ứng" typed
  with a Greek omicron).  Greek letters standing alone, with digits or in math are fine;
- [control] control or format characters (soft hyphen, zero-width space, BOM, bidi marks),
  surrogates, unassigned code points and U+FFFD;
- [private-use] private-use characters (Symbol-font code points such as U+F03D);
- [math-split] (.docx only) a word cut in two: the text before a "Math Text" run (simple $math$
  set as text by build.py) ends with a letter, or a letter and one space, and the run starts with
  an accented Latin letter, as when the build pulled the last letter of "thử" into the math of a
  superscript ("th ử¹⁾").  The token is the word without the space.  Keep the word whole in
  the text and the script alone in its math: `thử$^{1)}$`.
Each line starts with the token as a Python literal, then the kinds, the characters, the count,
the source pages where src.pdf has the same token, and the context of the first occurrence.
gate_accept "charset" takes the token, for an item checked by eye.  Last line: "suspects: n (m occurrences)".
Never changes a file: replacing a look-alike letter is a normalization (part (b) of the report).
"""
import os, re, sys, unicodedata, zipfile
from lxml import etree

S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import outfile  # full output to qa/out/charset.txt; --all prints it all
outfile.capture("charset", lambda l: l.startswith(("'", '"')), lambda l: l.startswith("suspects:"))
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
# Cyrillic letters that look like Latin ones (lowercase т looks like an italic m)
CYR_LOOKALIKE = set("АВЕКМНОРСТХУаеорсухтіјѕ")
INVISIBLE = ("Cc", "Cf", "Cs", "Cn")


def nfc(t):
    return unicodedata.normalize("NFC", t)


def odd(c):
    """A control, format, surrogate, unassigned or private-use character (not tab or newline)."""
    return c not in "\t\n\r" and (unicodedata.category(c) in INVISIBLE + ("Co",) or c == "�")


def tokens(text):
    out, cur = [], ""
    for c in text:
        if unicodedata.category(c)[0] in "LMN" or odd(c):
            cur += c
        elif cur:
            out.append(cur)
            cur = ""
    return out + ([cur] if cur else [])


def script(c):
    n = unicodedata.name(c, "")
    return next((s for s in ("CYRILLIC", "GREEK", "LATIN") if n.startswith(s)), "")


def kinds_of(tok, in_math):
    """(kinds, suspect characters) of one token."""
    kinds, chars = [], []
    cyr = [c for c in tok if script(c) == "CYRILLIC"]
    latin = any(script(c) == "LATIN" for c in tok)
    if cyr and (latin or any(unicodedata.category(c) == "Nd" for c in tok) or len(tok) == 1
                or all(c in CYR_LOOKALIKE for c in cyr)):
        kinds.append("cyrillic")
        chars += cyr
    greek = [c for c in tok if script(c) == "GREEK"]
    if greek and latin and not in_math:
        kinds.append("greek")
        chars += greek
    if any(odd(c) and unicodedata.category(c) != "Co" for c in tok):
        kinds.append("control")
    if any(unicodedata.category(c) == "Co" for c in tok):
        kinds.append("private-use")
    chars += [c for c in tok if odd(c)]
    return kinds, list(dict.fromkeys(chars))


SPLITS = []   # (word, paragraph text) of the [math-split] words found by read_docx


def accented(c):
    """A Latin letter outside ASCII (Vietnamese ă, ơ, ử, đ…)."""
    return ord(c) > 127 and script(c) == "LATIN" and c.isalpha()


def read_docx(path):
    """[(paragraph text, [(segment text, in_math)], line, page)]: a token never crosses a segment.
    Words cut by a "Math Text" run go to SPLITS."""
    x = etree.fromstring(zipfile.ZipFile(path).read("word/document.xml"))
    paras = []
    for par in x.iter(W + "p"):
        segs = []
        cuts = []

        def add(t, in_math, alone=False):
            t = nfc(t)
            if segs and not alone and segs[-1][1] == in_math and not segs[-1][2]:
                segs[-1][0] += t
            else:
                segs.append([t, in_math, alone])

        def walk(el, in_math):
            for ch in el:
                if ch.tag == M + "t":
                    add(ch.text or "", True)
                elif ch.tag in (W + "tab", W + "br", W + "cr"):
                    add(" ", in_math)
                elif ch.tag == W + "r":
                    st = ch.find(f"{W}rPr/{W}rStyle")
                    va = ch.find(f"{W}rPr/{W}vertAlign")
                    script_run = va is not None and va.get(W + "val", "baseline") != "baseline"
                    m = in_math or (st is not None and st.get(W + "val") == "MathText")
                    text = "".join(t.text or "" if t.tag == W + "t" else " "
                                   for t in ch.iter(W + "t", W + "tab", W + "br", W + "cr"))
                    tx = nfc(text)
                    if (m and not in_math and tx and accented(tx[0]) and segs and not segs[-1][1]
                            and re.search(r"\w ?$", segs[-1][0])):
                        head = re.search(r"\w*(?= ?$)", segs[-1][0]).group(0)
                        cuts.append(head + re.match(r"\w*", tx).group(0))
                    add(text, m, alone=script_run)   # a subscript or superscript is a token of its own
                elif ch.tag == M + "oMath":
                    walk(ch, True)
                elif ch.tag != W + "p":   # nested paragraphs are read on their own
                    walk(ch, in_math)

        walk(par, False)
        whole = "".join(s[0] for s in segs)
        SPLITS.extend((w, whole) for w in cuts)
        paras.append((whole, [(s[0], s[1]) for s in segs], None, None))
    return paras


def read_text(path):
    paras, page = [], None
    for n, line in enumerate(open(path, encoding="utf-8"), 1):
        m = re.match(r"%% ---- page (\d+)", line)
        if m:
            page = int(m.group(1))
        line = nfc(line.split("%%")[0].rstrip("\n"))
        parts = re.split(r"(?<!\\)\$", line)
        paras.append((line, [(p, k % 2 == 1) for k, p in enumerate(parts)], n, page))
    return paras


def source_pages():
    """token -> sorted pages of src.pdf where it occurs."""
    pdf = os.path.join(S, "src.pdf")
    found = {}
    if not os.path.exists(pdf):
        return found
    import fitz
    for i, p in enumerate(fitz.open(pdf)):
        for w in p.get_text("words"):
            for t in tokens(nfc(w[4])):
                found.setdefault(t, set()).add(i + 1)
    return {t: sorted(v) for t, v in found.items()}


def shown(t):
    return "".join(f"\\u{ord(c):04X}" if odd(c) else c for c in re.sub(r"\s+", " ", t))


def limited(items, k, fmt):
    s = ", ".join(fmt(i) for i in items[:k])
    return s + (f" +{len(items) - k} more" if len(items) > k else "")


path = sys.argv[1] if os.path.isabs(sys.argv[1]) else os.path.join(S, sys.argv[1])
if not os.path.exists(path):
    sys.exit(f"no such file: {path}")
paras = read_docx(path) if path.lower().endswith(".docx") else read_text(path)
groups = {}   # token -> {kinds, chars, count, lines, pages, ctx}
for text, segs, line, page in paras:
    pos = 0
    for seg, in_math in segs:
        for tok in tokens(seg):
            kinds, chars = kinds_of(tok, in_math)
            if not kinds:
                continue
            g = groups.get(tok)
            if g is None:
                i = text.find(tok, pos)
                i = i if i >= 0 else max(text.find(tok), 0)
                g = groups[tok] = {"kinds": [], "chars": [], "count": 0, "lines": [], "pages": [],
                                   "ctx": text[max(0, i - 40):i + len(tok) + 40]}
            g["kinds"] += [k for k in kinds if k not in g["kinds"]]
            g["chars"] += [c for c in chars if c not in g["chars"]]
            g["count"] += 1
            if line and line not in g["lines"]:
                g["lines"].append(line)
            if page and page not in g["pages"]:
                g["pages"].append(page)
        pos += len(seg)
for tok, text in SPLITS:
    g = groups.get(tok)
    if g is None:
        i = max(text.find(tok[:1]), 0)
        g = groups[tok] = {"kinds": [], "chars": [], "count": 0, "lines": [], "pages": [],
                           "ctx": text[max(0, i - 40):i + len(tok) + 40]}
    if "math-split" not in g["kinds"]:
        g["kinds"].append("math-split")
    g["count"] += 1
src = source_pages() if groups else {}
for tok, g in groups.items():
    chars = ", ".join(f"U+{ord(c):04X}" + ("" if odd(c) else f" {c}") for c in g["chars"])
    where = ("src " + limited(src[tok], 8, lambda p: f"p{p}")) if tok in src else "src: not found"
    if g["pages"]:
        where += "; draft page " + limited(g["pages"], 5, str)
    elif g["lines"]:
        where += "; line " + limited(g["lines"], 5, str)
    print(f"{tok!r:28} [{','.join(g['kinds'])}] {chars}  x{g['count']}  {where}  | {shown(g['ctx'])}")
print(f"suspects: {len(groups)} ({sum(g['count'] for g in groups.values())} occurrences)")
