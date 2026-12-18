"""Missing-space check: words in the docx that are two adjacent source words glued together.

usage: spacing.py out.docx [--all]      (path relative to the work folder or absolute)
Prints the count and the first problem lines; the full list is in qa/out/spacing.txt (--all prints it).
Source = src.pdf words (pages after the cover, header/footer dropped); docx = every paragraph
(body and tables), text of w:t and m:t in document order.  A docx token that is not a source
token but equals source token i + token i+1 is reported with its source context.

Not reported, because no space is missing there:
- the join falls on an edge inside a Word equation: base | subscript or superscript,
  numerator | denominator, a script followed by more math; the outer edges of an equation
  still count, so "$S′$đến" is reported;
- both characters at the join are math (a Word equation or a "Math Text" run of simple $math$):
  "f_t h" set as text reads "fth", notation, not a lost space;
- in text runs, the join falls where a subscript or superscript starts (n_x written as "n" +
  subscript "x" reads "nx"), or where a script ends and an operator or digit follows ("h_0/2");
  a letter after a script is still reported (it may be a lost space: "σ_skhi");
- source token i ends with a hyphen at the end of its line and token i+1 starts the next line
  ("4301-" / "1:1986": a line break, not a space, separates them).

Second pass, spacing rules on the docx text outside math: Word equations and the runs build.py
sets from simple $math$ (character style "Math Text"), so "h−a" or "1−ω" written as math is
never reported.  They catch spaces lost where the source text layer itself is
split oddly around symbols, which the comparison above cannot see:
- [relation] `=`, `≠`, `≈`, `≤`, `≥`, `<`, `>` in text without a space on each side ("$μ$= 0,01",
  "0≤$ε_b$");
- [paren] a letter or digit right before "(" ("1,0(như"), or a letter right after ")" ("(1/r)được");
- [symbol] an equation or a prime "′" followed by a word, or a word followed by an equation
  ("$S′$đến", "a′thì"), not by a superscript or subscript alone ("thử¹⁾", a footnote mark);
- [dash] a "−" or "–" after a space and glued to a word ("−theo"; not "h−a", "1−ω").
A rule is not reported where the same token occurs in the source text, where the source has
the same characters without a space, at the edge of a subscript or superscript, or in a URL.
Rule lines print the token and `[rule]` in place of the two source words; "glued:" counts both
kinds, and gate_accept "spacing" takes either token.
"""
import os, re, sys, unicodedata, zipfile
import fitz
from lxml import etree

S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import stdcfg
CFG = stdcfg.load()
import outfile  # full output to qa/out/spacing.txt; --all prints it all
outfile.capture("spacing", lambda l: " = " in l, lambda l: l.startswith("glued:"))
FIRST_PAGE = int(os.environ.get("FIRST_PAGE", CFG["first_body_page"]))
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
# equation parts whose edges are notation, not missing spaces
MATH_PARTS = {M + t for t in ("e", "sub", "sup", "num", "den", "deg", "lim", "fName")}
HYPHENS = "-‐‑–"


def nfc(t):
    return unicodedata.normalize("NFC", t)


src = fitz.open(os.path.join(S, "src.pdf"))
words = []   # (text, (page, block, line))
for i, p in enumerate(src):
    if i + 1 < FIRST_PAGE:
        continue
    for w in p.get_text("words"):
        if stdcfg.in_header_footer(CFG, p, w[:4], w[4], i + 1):   # header / footer
            continue
        words.append((nfc(w[4]), (i, w[5], w[6])))
have = {t for t, _ in words}
glued = {}   # glued token -> {len(a): (a, b)}
for (a, la), (b, lb) in zip(words, words[1:]):
    if not (re.search(r"\w", a) and re.search(r"\w", b)):
        continue
    if a[-1] in HYPHENS and la != lb:   # hyphen at a line break
        continue
    glued.setdefault(a + b, {}).setdefault(len(a), (a, b))


def is_math_run(r):
    """A run build.py set from simple $math$ (character style "Math Text")."""
    st = r.find(f"{W}rPr/{W}rStyle")
    return st is not None and st.get(W + "val") == "MathText"


def run_align(r):
    v = r.find(f"{W}rPr/{W}vertAlign")
    return v.get(W + "val", "baseline") if v is not None else "baseline"


def para_text(par, math_mask=None):
    """Text of a paragraph (NFC) and the offsets that are notation edges, not missing spaces.
    math_mask, if a list, gets one bool per character: True inside an equation."""
    parts, edges = [], set()
    n = 0
    prev = "baseline"   # vertAlign of the last text run outside equations

    def add(t, in_math=False):
        nonlocal n
        t = nfc(t)
        parts.append(t)
        n += len(t)
        if math_mask is not None:
            math_mask.extend([in_math] * len(t))

    def walk(el, in_math):
        nonlocal prev
        for ch in el:
            if ch.tag in (W + "t", M + "t"):
                add(ch.text or "", in_math or ch.tag == M + "t")   # in_math: equation or "Math Text" run
            elif ch.tag in (W + "tab", W + "br", W + "cr"):
                add(" ")
            elif ch.tag == W + "r" and not in_math:
                text = "".join(t.text or "" for t in ch.iter(W + "t"))
                if text:
                    cur = run_align(ch)
                    if cur != prev and cur != "baseline":
                        edges.add(n)   # base | subscript or superscript: n_x, x_M, p_1
                    elif cur != prev and not text[0].isalpha():
                        edges.add(n)   # script | operator or digit: h_0/2 (a letter may be a lost space)
                    prev = cur
                walk(ch, in_math or (math_mask is not None and is_math_run(ch)))
            elif ch.tag == M + "oMath":
                start = n
                walk(ch, True)
                edges.discard(start)   # outer edges of an equation are real joins
                edges.discard(n)
                prev = "baseline"
            elif in_math and ch.tag in MATH_PARTS:
                edges.add(n)
                walk(ch, True)
                edges.add(n)
            elif ch.tag != W + "p":   # nested paragraphs are read on their own
                walk(ch, in_math)

    walk(par, False)
    return "".join(parts), edges


# letters of words in the text (Latin and Vietnamese; not Greek, which are symbols)
WORD = "A-Za-z\u00c0-\u00d6\u00d8-\u00f6\u00f8-\u024f\u1e00-\u1eff"
RELATIONS = "=≠≈≤≥<>"


def rule_hits(txt, mask, edges):
    """(offset, rule) of the spacing-rule breaches in one paragraph."""
    hits = []
    text = lambda i: 0 <= i < len(txt) and not mask[i]
    word_at = lambda i: re.match(f"[{WORD}]{{2}}", txt[i:i + 2]) is not None and text(i) and text(i + 1)
    for i, c in enumerate(txt):
        if not text(i):
            continue
        if c in RELATIONS:
            pair = (i > 0 and txt[i - 1] in RELATIONS) or (i + 1 < len(txt) and txt[i + 1] in RELATIONS)
            if not pair and ((i > 0 and not txt[i - 1].isspace()) or (i + 1 < len(txt) and not txt[i + 1].isspace())):
                hits.append((i, "relation"))
        elif c == "(" and i > 0 and txt[i - 1].isalnum() and i not in edges:
            hits.append((i, "paren"))
        elif c == ")" and word_at(i + 1) and i + 1 not in edges:
            hits.append((i + 1, "paren"))
        elif c in "−–" and (i == 0 or txt[i - 1].isspace()) and word_at(i + 1):
            hits.append((i + 1, "dash"))
        elif c == "′" and word_at(i + 1) and i + 1 not in edges:
            hits.append((i + 1, "symbol"))
        if i > 0 and mask[i - 1] and word_at(i):          # equation | word
            hits.append((i, "symbol"))
        if i + 1 < len(txt) and mask[i + 1] and re.match(f"[{WORD}]", c) and i > 0 and text(i - 1) \
                and re.match(f"[{WORD}]", txt[i - 1]) and i + 1 not in edges:   # word | equation, not a script
            hits.append((i + 1, "symbol"))
    return hits


def token_at(txt, i):
    a = i
    while a > 0 and not txt[a - 1].isspace():
        a -= 1
    b = i
    while b < len(txt) and not txt[b].isspace():
        b += 1
    return txt[a:b]


# the source as one string without spaces, and where it had a space before each character
SRC_C, SRC_SP = [], []
for t, _ in words:
    for k, c in enumerate(t):
        SRC_C.append(c)
        SRC_SP.append(k == 0)
SRC_C = "".join(SRC_C)


def source_glued(txt, i, left=3, right=3):
    """True if the source has the same characters around offset i of txt (spaces ignored)
    without a space at that point: the docx keeps the source's own spacing there."""
    lc = re.sub(r"\s", "", txt[:i])[-left:]
    rc = re.sub(r"\s", "", txt[i:])[:right]
    if not lc or not rc:
        return False
    hits = [m.start() + len(lc) for m in re.finditer(re.escape(lc + rc), SRC_C)]
    return bool(hits) and not any(SRC_SP[j] for j in hits)


x = etree.fromstring(zipfile.ZipFile(os.path.join(S, sys.argv[1])).read("word/document.xml"))
have_bare = {re.sub(r"^[\W_]+|[.,;:]+$", "", t) for t in have}
found = {}
rules = {}
for par in x.iter(W + "p"):
    mask = []
    txt, edges = para_text(par, mask)
    for i, rule in rule_hits(txt, mask, edges):
        tok = token_at(txt, i)
        if tok in have or re.search(r"://|www\.|@", tok):
            continue
        if rule == "relation":   # both sides of the sign
            if all(source_glued(txt, k) for k in (i, i + 1) if 0 < k < len(txt) and not txt[k - 1].isspace() and not txt[k].isspace()):
                continue
        elif source_glued(txt, i):
            continue
        rules.setdefault(tok, (rule, txt.strip()[:110]))
    for m in re.finditer(r"\S+", txt):
        tok = m.group()
        if tok in have or tok not in glued or re.fullmatch(r"[\d,.]+", tok):   # skip TOC page numbers
            continue
        real = [k for k in glued[tok] if m.start() + k not in edges
                and not (mask[m.start() + k - 1] and mask[m.start() + k])]   # math | math: notation
        if real:
            found.setdefault(tok, (glued[tok][real[0]], txt.strip()[:110]))
for tok, ((a, b), ctx) in sorted(found.items()):
    print(f"{tok!r:28} = {a!r} + {b!r}   | {ctx}")
for tok, (rule, ctx) in sorted(rules.items()):
    if tok not in found:
        print(f"{tok!r:28} = [{rule}]   | {ctx}")
print("glued:", len(found) + len([t for t in rules if t not in found]))
