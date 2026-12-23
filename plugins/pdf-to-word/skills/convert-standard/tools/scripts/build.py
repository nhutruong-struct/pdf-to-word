"""Build a clean, standard Word document from src.txt + eqs.txt + tables.json + crops."""
import os
import io, json, re, sys
from copy import deepcopy

import fitz
import docx
import latex2mathml.converter as l2m
from lxml import etree
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, Cm, RGBColor, Emu
from docx.text.paragraph import Paragraph

EX = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/ex"
SRCPDF = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/src.pdf"
# a relative output name is in the work folder, whatever the current folder is
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), sys.argv[1])
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import stdcfg
from subfix import OLD_10N
CFG = stdcfg.load()

FONT = "Times New Roman"
BODY = 12
TABLE_PT = 11
NOTE_PT = 10.5
PAGE_W, PAGE_H = Cm(21.0), Cm(29.7)
M_L, M_R, M_T, M_B = Cm(2.5), Cm(2.0), Cm(2.0), Cm(2.0)
TEXT_W = PAGE_W - M_L - M_R
TEXT_W_PT = TEXT_W / 12700
# landscape sections for wide tables (standard.json "landscape_tables")
LM_L, LM_R, LM_T, LM_B = Cm(1.5), Cm(1.5), Cm(2.0), Cm(1.8)
LAND_TEXT_W = PAGE_H - LM_L - LM_R

import wordpath
if wordpath.mml2omml_xsl() is None:
    sys.exit(f"build.py: {wordpath.missing()}")
XSL = etree.XSLT(etree.parse(wordpath.mml2omml_xsl()))
MNS = "http://www.w3.org/1998/Math/MathML"

GREEK = {"alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "varepsilon": "ε", "zeta": "ζ",
         "eta": "η", "theta": "θ", "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π", "rho": "ρ",
         "sigma": "σ", "tau": "τ", "phi": "ϕ", "varphi": "φ", "chi": "χ", "psi": "ψ", "omega": "ω",
         "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Sigma": "Σ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω",
         "le": "≤", "ge": "≥", "leq": "≤", "geq": "≥", "times": "×", "cdot": "⋅", "infty": "∞", "pm": "±", "approx": "≈",
         "ell": "ℓ", "neq": "≠", "degree": "°", "to": "→"}
UPRIGHT_WORDS = {"sin", "cos", "tg", "tan", "ln", "lg", "log", "max", "min", "Re", "exp", "khi", "lim", "const",
                 "arcsin", "arccos", "arctan", "arctg", "arccot", "arccotg", "cot", "cotg", "ctg", "sinh", "cosh", "tanh"}

# ------------------------------------------------------------------ equations


def fix_mathml(xml):
    root = etree.fromstring(xml)
    # a dot between a symbol and a number is a product dot, not a decimal point (decimals use a
    # comma): latex2mathml reads "\eta.2,5" as <mi>η</mi><mi>.2</mi>, which Word sets "η. 2,5"
    for el in list(root.iter("{%s}mi" % MNS, "{%s}mn" % MNS)):
        m = re.fullmatch(r"\.(\d+)", el.text or "")
        if m and el.getprevious() is not None:
            dot = etree.Element("{%s}mtext" % MNS)
            dot.text = "."
            el.addprevious(dot)
            num = etree.Element("{%s}mn" % MNS)
            num.text = m.group(1)
            num.tail = el.tail
            el.getparent().replace(el, num)
    # \min, \max, \lim come as <mo>min</mo>, which Word sets italic: make them upright names
    for mo in list(root.iter("{%s}mo" % MNS)):
        if mo.text and len(mo.text) > 1 and mo.text.isalpha():
            mi = etree.Element("{%s}mi" % MNS)
            mi.text, mi.tail = mo.text, mo.tail
            mo.getparent().replace(mo, mi)
    # decimal comma: <mn>0</mn><mo>,</mo><mn>4</mn> -> <mn>0,4</mn>
    changed = True
    while changed:
        changed = False
        for mo in root.iter("{%s}mo" % MNS):
            if mo.text == ",":
                a, b = mo.getprevious(), mo.getnext()
                if a is not None and b is not None and a.tag == b.tag == "{%s}mn" % MNS:
                    a.text = a.text + "," + b.text
                    p = mo.getparent()
                    p.remove(mo); p.remove(b)
                    changed = True
                    break
    # thin spaces inside numbers: <mn>3</mn><mspace/><mn>600</mn> -> <mn>3 600</mn>
    for ms in list(root.iter("{%s}mspace" % MNS)):
        a, b = ms.getprevious(), ms.getnext()
        if a is not None and b is not None and a.tag == "{%s}mn" % MNS and b.tag == "{%s}mn" % MNS:
            a.text = a.text + " " + b.text
            p = ms.getparent(); p.remove(ms); p.remove(b)
    # remaining spaces (\; \quad): Word's XSL drops <mspace>, so use real space characters
    for ms in list(root.iter("{%s}mspace" % MNS)):
        w = ms.get("width", "0.278em")
        em = float(re.sub(r"[^\d.]", "", w) or 0.278)
        mt = etree.Element("{%s}mtext" % MNS)
        mt.text = "  " if em >= 1.5 else (" " if em >= 0.9 else " ")
        ms.getparent().replace(ms, mt)
    # \left( a-b \right): the XSL reads every <mo> between the fences as a separator (m:sepChr), so
    # the "−" would be lost from the equation's text; keep the inside as one argument
    for row in list(root.iter("{%s}mrow" % MNS)):
        kids = list(row)
        if (len(kids) > 3 and all(k.tag == "{%s}mo" % MNS and k.get("fence") == "true" for k in (kids[0], kids[-1]))
                and kids[0].get("form") == "prefix" and kids[-1].get("form") == "postfix"):
            inner = etree.Element("{%s}mrow" % MNS)
            kids[0].addnext(inner)
            for k in kids[1:-1]:
                inner.append(k)
    # function names upright
    for mi in root.iter("{%s}mi" % MNS):
        if mi.text and len(mi.text) > 1:
            mi.set("mathvariant", "normal")
    return root


TEXT_CMD = re.compile(r"\\text\{([^{}]*)\}")


def latex_to_omml(tex):
    # \text{..} is set as \mathrm{..}; latex2mathml drops the spaces inside \mathrm, so a space
    # of \text (a real space in LaTeX) becomes "\ " ("\text{trong đó}" kept "trongđó" before)
    tex = TEXT_CMD.sub(lambda m: "\\mathrm{" + re.sub(r" +", r"\\ ", m.group(1)) + "}", tex)
    tex = tex.replace("\\text{", "\\mathrm{")
    # latex2mathml drops the upright variant of one letter (\mathrm{x} came out italic): \mathrm{{x}}
    tex = re.sub(r"\\mathrm\s*\{\s*([A-Za-zα-ωΑ-Ω])\s*\}", r"\\mathrm{{\1}}", tex)
    mml = l2m.convert(tex)
    root = fix_mathml(mml)
    om = XSL(root).getroot()
    return om


def omml_elem(tex):
    om = latex_to_omml(tex)
    s = etree.tostring(om).decode()
    el = etree.fromstring(s)
    return el


def set_math_font(om, size_pt):
    """Give math runs an explicit size (w:rPr inside m:r)."""
    M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
    W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    for r in om.iter("{%s}r" % M):
        rpr = r.find("{%s}rPr" % W)
        if rpr is None:
            rpr = etree.SubElement(r, "{%s}rPr" % W)
            r.remove(rpr)
            t = r.find("{%s}t" % M)
            idx = list(r).index(t) if t is not None else len(r)
            r.insert(idx, rpr)
        f = etree.SubElement(rpr, "{%s}rFonts" % W)
        f.set("{%s}ascii" % W, "Cambria Math"); f.set("{%s}hAnsi" % W, "Cambria Math")
        sz = etree.SubElement(rpr, "{%s}sz" % W); sz.set("{%s}val" % W, str(int(size_pt * 2)))


def add_omath(par, tex, size_pt):
    om = omml_elem(tex)
    set_math_font(om, size_pt)
    par._p.append(om)


# ------------------------------------------------------------------ inline markup

def fix_subs(t):
    """X_{k t}_{,} -> X_{k,t};  X_{a}_{b} -> X_{ab}.  Adds no character: "_{k t}" stays as typed."""
    def merge(m):
        a, b = m.group(1), m.group(2)
        bb = b.replace(" ", "")
        if bb and set(bb) <= {","}:
            parts = a.split()
            return "_{" + (",".join(parts) if len(parts) >= 2 else a + bb) + "}"
        return "_{" + a + b + "}"
    prev = None
    while prev != t:
        prev = t
        t = re.sub(r"_\{([^{}]*)\}_\{([^{}]*)\}", merge, t)
    prev = None
    while prev != t:
        prev = t
        t = re.sub(r"\^\{([^{}]*)\}\^\{([^{}]*)\}", r"^{\1\2}", t)
    return t


# "2 $10⋅^{−6}$" is the text layer's order for "2⋅10^{−6}". extract.py and clean.py repair it in
# tables.json and src.txt, where it can be checked (subfix.py); the build no longer moves the sign
# and drops the space itself. Gate 5 fails on the old form; this warns while building.
_warned = set()


def warn_10n(t):
    for m in OLD_10N.finditer(t):
        if m.group(0) not in _warned:
            _warned.add(m.group(0))
            print(f"WARN not repaired: {m.group(0)!r} (src.txt or tables.json); sweep.py "
                  r"'(\d+(?:,\d+)?) \$10⋅\^\{([^{}]*)\}\$' '$\1⋅10^{\2}$' lists it, checked against the page",
                  file=sys.stderr)


GLUE_SPLIT = {"Khôngđược": "Không được", "Loạimái": "Loại mái", "Sửdụng": "Sử dụng", "bằngnội": "bằng nội",
              "cáccột": "các cột", "cácgiá": "các giá", "cảcác": "cả các", "dùngđể": "dùng để", "dạngđịa": "dạng địa",
              "dốccủa": "dốc của", "dụngnội": "dụng nội", "gócdốc": "góc dốc", "hưởngtới": "hưởng tới",
              "khíđộng": "khí động", "giátrị": "giá trị", "thaythế": "thay thế", "lựcgió": "lực gió", "ngangnhỏ": "ngang nhỏ",
              "ngănnội": "ngăn nội", "nhautheo": "nhau theo", "nhịplớn": "nhịp lớn", "nhỏhơn": "nhỏ hơn",
              "nộisuy": "nội suy", "theomục": "theo mục", "thiếtkế": "thiết kế", "trườnghợp": "trường hợp",
              "trịbằng": "trị bằng", "tuyếntính": "tuyến tính", "tươngđương": "tương đương", "tườngngăn": "tường ngăn",
              "tấtcả": "tất cả", "vàbản": "và bản", "vìkèo": "vì kèo", "vùngkhi": "vùng khi", "vớicác": "với các",
              "xéthai": "xét hai", "xétđồng": "xét đồng", "áplực": "áp lực", "Đốivới": "Đối với", "đườngđi": "đường đi",
              "đượcnêu": "được nêu", "địnhbằng": "định bằng", "địnhnhư": "định như", "độngáp": "động áp"}
GLUE_SPLIT.update(CFG["glue_split"])
GLUE_RE = re.compile(r"(?<![\wÀ-ỹđ])(" + "|".join(map(re.escape, GLUE_SPLIT)) + r")(?![\wÀ-ỹđ])")


def space_math(t):
    """A space between a math segment and an adjacent word (not after a digit: "0,1$g$" stays
    glued, as src.txt has it)."""
    parts = t.split("$")
    if len(parts) % 2 == 0:
        return t
    s = parts[0]
    for i in range(1, len(parts), 2):
        m, after = parts[i], parts[i + 1]
        attach = re.match(r"\s*(\{\}|[_^'])", m) is not None
        # a digit stays glued: "0,1$g$", "25$d$" are products as the page prints them
        if not attach and s and (re.search(r"[A-Za-zÀ-ỹđĐ,;:]$", s) or re.search(r"[A-Za-zÀ-ỹđĐ.,;:]\*{1,2}$", s)):
            s += " "
        s += "$" + m + "$"
        if after and re.match(r"\*{0,2}[A-Za-zÀ-ỹđĐ]", after):
            after = " " + after
        s += after
    return s


LETTER = "A-Za-zÀ-ỹđĐ"


def fix_text_spacing(t):
    """Spaces lost in PDF extraction (glyphs positioned without a space char), outside $math$ only:
    'A1:**Căn' -> 'A1:** Căn', '0°,áp' -> '0°, áp', 'dấu.Các' -> 'dấu. Các', ')đối' -> ') đối',
    ')(xem' -> ') (xem', '2010(ISO' -> '2010 (ISO'."""
    parts = t.split("$")
    if len(parts) % 2 == 0:
        return t
    for i in range(0, len(parts), 2):
        x = parts[i]
        x = re.sub(r"(?<=[\w°)])([,;:])(\*{1,2})?(?=[%s])" % LETTER, lambda m: m.group(1) + (m.group(2) or "") + " ", x)
        x = re.sub(r"(?<=[%s]{2})\.(\*{1,2})?(?=[%s])" % (LETTER, LETTER), lambda m: "." + (m.group(1) or "") + " ", x)
        x = re.sub(r"\)(\*{1,2})?(?=[%s(])" % LETTER, lambda m: ")" + (m.group(1) or "") + " ", x)
        x = re.sub(r"(?<=\d)\((?=[A-Z]{2})", " (", x)
        parts[i] = x
    return "$".join(parts)


# standard.json "no_space": regular expressions for text the spacing rules below must set exactly as
# written, e.g. "\\(\\d+\\)P" keeps "(1)P" glued where the source prints it so (TCVN 9386:2012)
NO_SPACE = [re.compile(x) for x in CFG["no_space"]]
HOLD = 0x100000      # private-use code points stand in for the held text while the rules run


def normalize(t):
    held = []

    def hold(m):
        held.append(m.group(0))
        return chr(HOLD + len(held) - 1)

    if NO_SPACE:   # text outside $math$ only: the rules around math still apply
        parts = t.split("$")
        for i in range(0, len(parts), 2):
            for rx in NO_SPACE:
                parts[i] = rx.sub(hold, parts[i])
        t = "$".join(parts)
    t = spacing_rules(t)
    for k, x in enumerate(held):
        t = t.replace(chr(HOLD + k), x)
    return t


PULL = r"[^\sÀ-ÖØ-öø-ɏḀ-ỿ]"   # a character a script may pull into math: no space, no accented Latin letter


def spacing_rules(t):
    warn_10n(t)
    t = fix_subs(t)
    t = GLUE_RE.sub(lambda m: GLUE_SPLIT[m.group(1)], t)
    t = re.sub(r"(?<=[A-Za-zÀ-ỹđ])\*\*\(", "** (", t)
    # a script the extraction wrote after a letter ("x${}_{y}$") takes the letter into the math;
    # not an accented Latin letter, which ends a word ("thử${}^{1)}$" stays "thử" + superscript:
    # pulling the "ử" into the math printed "th ử")
    # Only a lone character: the last letter of a word stays ("mm${}^{2}$" printed "m m²")
    t = re.sub(r"\*\*([^*$]*?)(?<![%s])(%s)\*\*\s*\$\{\}([_^]\{[^}]*\})\$" % (LETTER, PULL), r"**\1**$\2\3$", t)
    t = re.sub(r"(?<![%s])(%s)\$\{\}([_^]\{[^}]*\})\$" % (LETTER, PULL), r"$\1\2$", t)
    t = t.replace("**  **", " ").replace("****", "")
    # punctuation / relational operators stuck at the end of a math segment
    t = re.sub(r"\$([^$]+?)\s*([.,;:])\$", r"$\1$\2", t)
    t = re.sub(r"\$([^$]+?)\s*([=<>≤≥])\$\s*", r"$\1$ \2 ", t)
    # spacing around relational operators between math and text
    t = re.sub(r"\$\s*([=<>≤≥])\s*(?=[^\s])", r"$ \1 ", t)
    t = re.sub(r"(?<=[\w)])\s*([=≤≥])\s*\$", r" \1 $", t)
    t = re.sub(r"([\d])(cho|khi|và|với|là|thì|đối)\b", r"\1 \2", t)
    t = re.sub(r"\$([^$]*?)/\$\s*(\d+)", r"$\1/\2$", t)
    t = space_math(t)
    t = re.sub(r"\$\*\*([=<>≤≥])", r"$ **\1", t)
    t = fix_text_spacing(t)
    t = re.sub(r"(?<=[^\s$=<>≤≥(*])([=≤≥])(?=\s)", r" \1", t)
    t = re.sub(r"[ \t]{2,}", " ", t)
    return t


# one level of braces inside: "\mathrm{m^{2}}" (it printed "mathrmm" before)
UPRIGHT_CMD = re.compile(r"\\(?:mathrm|text|textrm|operatorname|mathup)\s*\{((?:[^{}]|\{[^{}]*\})*)\}")
RELATION = re.compile(r"(?<=\S)[ ]*([=<>≤≥≈≠])[ ]*(?=\S)")
# a binary + − ± ∓ between two operands ("1,2−0,5β" -> "1,2 − 0,5β"); a sign at the start, after
# "(", a relation, a comma or another operator is unary and stays glued ("= −1", "(−2")
BINARY = re.compile(r"(?<=[\w)\]′″°%.\x03])[ ]*([+−±∓])[ ]*(?=[\w(\[√∑\x03])")
UP0, UP1 = "\x01", "\x02"      # marks text that \mathrm{...} or \text{...} sets upright
EDGE = "\x03"                  # stands for a sub/superscript next to a baseline segment
SPACE_CMD = {"\\ ": " ", "\\,": "\u2009", "\\;": " ", "\\:": " ", "\\!": ""}


def space_baseline(text, before, after, upright=False):
    """Spaces of a baseline segment of simple math, as Word's equation editor sets them: one
    space on each side of a relation sign and of a binary + − ± ∓, and "-" set as a minus sign
    "−" (as in display equations).  Upright text (\\mathrm, \\text) is left as written.
    before/after: a sub- or superscript touches the segment on that side ("m_{ef}≤20": the
    "≤" has an operand before it).  upright: the segment starts inside upright text."""
    t = (EDGE if before else "") + (UP0 if upright else "") + text + (EDGE if after else "")
    parts = re.split("(" + UP0 + "[^" + UP1 + "]*(?:" + UP1 + "|$))", t)
    for k in range(0, len(parts), 2):     # outside upright text
        x = parts[k].replace("-", "−")
        lead = EDGE if k > 0 and not x.startswith(EDGE) else ""
        tail = EDGE if k + 1 < len(parts) and not x.endswith(EDGE) else ""
        x = lead + x + tail
        x = RELATION.sub(r" \1 ", x)
        x = BINARY.sub(r" \1 ", x)
        parts[k] = x[len(lead):len(x) - len(tail)]
    out = "".join(parts).replace(EDGE, "")
    return out[1:] if upright else out


def tokenize_math(s):
    """Simple math -> list of (text, italic, vert). vert in {None,'sub','sup'}.
    \\mathrm{..} and \\text{..} are upright; on the baseline a relation sign and a binary + − ± ∓
    get one space on each side, as Word's equation editor sets them ("$a=b$" -> "a = b",
    "$m_{ef}≤20$" -> "mef ≤ 20"), and "-" is a minus sign (space_baseline)."""
    out = []
    s = UPRIGHT_CMD.sub(lambda m: UP0 + m.group(1) + UP1, s)
    for cmd, sp in SPACE_CMD.items():
        s = s.replace(cmd, sp)
    upright = False

    def emit(text, vert, after=False):
        nonlocal upright
        if vert is None:
            text = space_baseline(text, bool(out), after, upright)
        elif not upright and UP0 not in text:
            text = text.replace("-", "−")   # 10^{-6}: a minus sign, as in display equations
        # split into words / chars; latin+greek letters italic, digits & punctuation upright
        for m in re.finditer(r"[A-Za-z]+|[α-ωΑ-Ωϕϑℓ]|.", text):
            w = m.group(0)
            if w in (UP0, UP1):
                upright = w == UP0
                continue
            if upright:
                ital = False
            elif re.fullmatch(r"[A-Za-z]+", w):
                ital = w not in UPRIGHT_WORDS
            else:
                ital = bool(re.fullmatch(r"[α-ωϕϑℓ]", w))
            if out and out[-1][1] == ital and out[-1][2] == vert:
                out[-1] = (out[-1][0] + w, ital, vert)
            else:
                out.append((w, ital, vert))

    def expand(x):
        x = re.sub(r"\\([A-Za-z]+)", lambda m: GREEK.get(m.group(1), m.group(1)), x)
        return x.replace("{", "").replace("}", "")

    i = 0
    buf = ""
    while i < len(s):
        c = s[i]
        if c in "_^":
            if buf:
                emit(expand(buf), None, after=True); buf = ""
            vert = "sub" if c == "_" else "sup"
            if i + 1 < len(s) and s[i + 1] == "{":
                depth, j = 0, i + 1
                while j < len(s):
                    if s[j] == "{":
                        depth += 1
                    elif s[j] == "}":
                        depth -= 1
                        if depth == 0:
                            break
                    j += 1
                emit(expand(s[i + 2:j]), vert)
                i = j + 1
            else:
                emit(expand(s[i + 1:i + 2]), vert)
                i += 2
            continue
        buf += c
        i += 1
    if buf:
        emit(expand(buf), None)
    return out


# set as OMML, not as runs: also a stacked script with an empty base ("40${}^{+100}_{0}$", a
# tolerance), which runs printed "+1000"
COMPLEX = re.compile(r"\\(frac|sqrt|sum|left|bar|overline|int|dfrac|tfrac|underset|overset|stackrel)"
                     r"|\{\}\s*(?:\^\{[^{}]*\}\s*_|_\{[^{}]*\}\s*\^)")
CELL_MATH = re.compile(r"\$([^$]+)\$\s*([.,;:]?)")
CELL_DISPLAY = re.compile(r"\\(frac|dfrac|tfrac|sqrt|sum|int)")   # what a display equation sets larger


def add_cell_math(par, text, size):
    """A table cell paragraph that holds only one complex $math$ (a fraction, a root, a sum…),
    with at most a closing ".,;:", is set as a display equation (m:oMathPara) with the
    paragraph's alignment: Word sets a fraction full size only in a display equation, so inline
    math in a cell stayed script size, even as \\dfrac.  The closing mark goes into the equation
    as upright text.  Returns False (nothing written) for any other text."""
    m = CELL_MATH.fullmatch(normalize(text).strip())
    if not m or not CELL_DISPLAY.search(m.group(1)):
        return False
    tex = m.group(1) + ("\\mathrm{%s}" % m.group(2) if m.group(2) else "")
    Mn = "http://schemas.openxmlformats.org/officeDocument/2006/math"
    om = omml_elem(tex)
    set_math_font(om, size)
    para = etree.Element("{%s}oMathPara" % Mn)
    ppr = etree.SubElement(para, "{%s}oMathParaPr" % Mn)
    jc = etree.SubElement(ppr, "{%s}jc" % Mn)
    jc.set("{%s}val" % Mn, {WD_ALIGN_PARAGRAPH.LEFT: "left", WD_ALIGN_PARAGRAPH.RIGHT: "right"}.get(
        par.alignment, "center"))
    o = etree.SubElement(para, "{%s}oMath" % Mn)
    for ch in list(om):
        o.append(ch)
    par._p.append(etree.fromstring(etree.tostring(para)))
    return True


def add_runs(par, text, size=None, bold=False, italic=False):
    text = normalize(text)
    i, b, it = 0, bold, italic
    buf = ""

    def flush():
        nonlocal buf
        if buf:
            r = par.add_run(buf)
            r.bold = b or None
            r.italic = it or None
            if size:
                r.font.size = Pt(size)
            buf = ""
    while i < len(text):
        if text.startswith("$", i):
            j = text.find("$", i + 1)
            if j < 0:
                buf += text[i:]; break
            flush()
            m = text[i + 1:j]
            if COMPLEX.search(m):
                add_omath(par, m, size or BODY)
            else:
                for t, ital, vert in tokenize_math(m):
                    r = par.add_run(t, style="Math Text")
                    r.italic = ital or None
                    r.bold = b or None
                    if size:
                        r.font.size = Pt(size)
                    if vert == "sub":
                        r.font.subscript = True
                    elif vert == "sup":
                        r.font.superscript = True
            i = j + 1
            continue
        if text.startswith("\\*", i):          # \* = a literal asterisk (e.g. "СНиП 2.01.07-85*")
            buf += "*"; i += 2; continue
        if text.startswith("**", i):
            flush(); b = not b; i += 2; continue
        if text[i] == "*":
            flush(); it = not it; i += 1; continue
        buf += text[i]
        i += 1
    flush()


# ------------------------------------------------------------------ helpers

def set_cell_border(cell, **edges):
    tcPr = cell._tc.get_or_add_tcPr()
    b = tcPr.find(qn("w:tcBorders"))
    if b is None:
        b = OxmlElement("w:tcBorders"); tcPr.append(b)
    for side in ("top", "left", "bottom", "right"):
        if side in edges:
            e = b.find(qn(f"w:{side}"))
            if e is None:
                e = OxmlElement(f"w:{side}"); b.append(e)
            if edges[side]:
                e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "4"); e.set(qn("w:color"), "000000")
            else:
                e.set(qn("w:val"), "nil")


def shade(cell, color):
    tcPr = cell._tc.get_or_add_tcPr()
    s = OxmlElement("w:shd"); s.set(qn("w:val"), "clear"); s.set(qn("w:color"), "auto"); s.set(qn("w:fill"), color)
    tcPr.append(s)


def keep_next(p):
    p.paragraph_format.keep_with_next = True


def add_field(par, instr, placeholder=""):
    r = par.add_run()
    f1 = OxmlElement("w:fldChar"); f1.set(qn("w:fldCharType"), "begin"); r._r.append(f1)
    r2 = par.add_run()
    it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = f" {instr} "; r2._r.append(it)
    r3 = par.add_run()
    f2 = OxmlElement("w:fldChar"); f2.set(qn("w:fldCharType"), "separate"); r3._r.append(f2)
    r4 = par.add_run(placeholder)
    r5 = par.add_run()
    f3 = OxmlElement("w:fldChar"); f3.set(qn("w:fldCharType"), "end"); r5._r.append(f3)
    return r4


def para_border(p, side, sz=8, color="000000", space=1):
    pPr = p._p.get_or_add_pPr()
    bdr = pPr.find(qn("w:pBdr"))
    if bdr is None:
        bdr = OxmlElement("w:pBdr"); pPr.append(bdr)
    e = OxmlElement(f"w:{side}")
    e.set(qn("w:val"), "single"); e.set(qn("w:sz"), str(sz)); e.set(qn("w:space"), str(space)); e.set(qn("w:color"), color)
    bdr.append(e)


# ------------------------------------------------------------------ document setup

def setup_styles(doc):
    st = doc.styles
    n = st["Normal"]
    n.font.name = FONT; n.font.size = Pt(BODY)
    rpr = n.element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(a), FONT)
    pf = n.paragraph_format
    pf.space_before = Pt(0); pf.space_after = Pt(6)
    pf.line_spacing = 1.15
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.widow_control = True
    specs = {"Heading 1": (14, 18, 8), "Heading 2": (13, 12, 6), "Heading 3": (12, 10, 4)}
    for name, (sz, before, after) in specs.items():
        h = st[name]
        h.font.name = FONT; h.font.size = Pt(sz); h.font.bold = True; h.font.italic = False
        h.font.color.rgb = RGBColor(0, 0, 0)
        hr = h.element.get_or_add_rPr()
        f = hr.find(qn("w:rFonts"))
        if f is None:
            f = OxmlElement("w:rFonts"); hr.insert(0, f)
        for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            f.set(qn(a), FONT)
        for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
            if f.get(qn(a)) is not None:
                del f.attrib[qn(a)]
        h.paragraph_format.space_before = Pt(before); h.paragraph_format.space_after = Pt(after)
        h.paragraph_format.keep_with_next = True
        h.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        h.paragraph_format.line_spacing = 1.15
    # appendix heading style
    from docx.enum.style import WD_STYLE_TYPE
    ap = st.add_style("Appendix", WD_STYLE_TYPE.PARAGRAPH)
    ap.base_style = st["Heading 1"]
    ap.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ap.paragraph_format.page_break_before = True
    ap.paragraph_format.space_before = Pt(0); ap.paragraph_format.space_after = Pt(12)
    cap = st.add_style("Caption TCVN", WD_STYLE_TYPE.PARAGRAPH)
    cap.base_style = n
    cap.font.bold = True; cap.font.size = Pt(BODY)
    cap.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(6); cap.paragraph_format.space_after = Pt(6)
    note = st.add_style("Note", WD_STYLE_TYPE.PARAGRAPH)
    note.base_style = n
    note.font.size = Pt(NOTE_PT)
    note.paragraph_format.space_after = Pt(4)
    tb = st.add_style("Table Text", WD_STYLE_TYPE.PARAGRAPH)
    tb.base_style = n
    tb.font.size = Pt(TABLE_PT)
    tb.paragraph_format.space_before = Pt(1); tb.paragraph_format.space_after = Pt(1)
    tb.paragraph_format.line_spacing = 1.0
    tb.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    eq = st.add_style("Equation", WD_STYLE_TYPE.PARAGRAPH)
    eq.base_style = n
    eq.paragraph_format.space_before = Pt(6); eq.paragraph_format.space_after = Pt(6)
    eq.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    eq.paragraph_format.tab_stops.add_tab_stop(Emu(int(TEXT_W / 2)), WD_TAB_ALIGNMENT.CENTER)
    eq.paragraph_format.tab_stops.add_tab_stop(TEXT_W, WD_TAB_ALIGNMENT.RIGHT)
    # character style without formatting on the runs of simple $math$ (italic letters, scripts):
    # it lets qa/spacing.py tell a symbol from a word; the page looks the same
    mt = st.add_style("Math Text", WD_STYLE_TYPE.CHARACTER)
    mt.hidden = False
    fig = st.add_style("Figure", WD_STYLE_TYPE.PARAGRAPH)
    fig.base_style = n
    fig.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fig.paragraph_format.space_before = Pt(6); fig.paragraph_format.space_after = Pt(2)
    fig.paragraph_format.keep_with_next = True
    fig.paragraph_format.line_spacing = 1.0
    for lvl, ind in ((1, 0), (2, 0.5)):
        t = st[f"TOC {lvl}"] if f"TOC {lvl}" in [s.name for s in st] else st.add_style(f"TOC {lvl}", WD_STYLE_TYPE.PARAGRAPH)
        t.base_style = n
        t.paragraph_format.left_indent = Cm(ind)
        t.paragraph_format.space_after = Pt(3)
        t.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        t.paragraph_format.tab_stops.add_tab_stop(TEXT_W, WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        if lvl == 1:
            t.font.bold = True


def setup_section(sec):
    sec.page_width, sec.page_height = PAGE_W, PAGE_H
    sec.left_margin, sec.right_margin, sec.top_margin, sec.bottom_margin = M_L, M_R, M_T, M_B
    sec.header_distance = Cm(1.0); sec.footer_distance = Cm(1.0)


def build_header_footer(sec, text_w=TEXT_W):
    sec.different_first_page_header_footer = False
    h = sec.header
    h.is_linked_to_previous = False
    p = h.paragraphs[0]
    p.text = ""
    r = p.add_run(CFG["code"]); r.bold = True; r.font.size = Pt(10)
    p.add_run("\t")
    r2 = p.add_run(CFG["header_title"]); r2.italic = True; r2.font.size = Pt(10)
    for pos in (Emu(int(Cm(8.255))), Emu(int(Cm(16.51)))):
        p.paragraph_format.tab_stops.add_tab_stop(pos, WD_TAB_ALIGNMENT.CLEAR)
    p.paragraph_format.tab_stops.add_tab_stop(text_w, WD_TAB_ALIGNMENT.RIGHT)
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_after = Pt(0)
    if CFG["header_rule"]:   # thin grey line under the running header
        para_border(p, "bottom", sz=6, color="808080", space=4)
    f = sec.footer
    f.is_linked_to_previous = False
    fp = f.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fp.paragraph_format.space_after = Pt(0)
    add_field(fp, "PAGE", "1")
    for r in fp.runs:
        r.font.size = Pt(10)


# ------------------------------------------------------------------ cover

def build_cover(doc):
    sec = doc.sections[0]
    setup_section(sec)
    sec.left_margin = sec.right_margin = Cm(2.0)
    sec.top_margin = Cm(1.5); sec.bottom_margin = Cm(1.5)

    def para(text="", size=12, bold=False, italic=False, align=WD_ALIGN_PARAGRAPH.CENTER, before=0, after=0, color=None):
        p = doc.add_paragraph()
        p.paragraph_format.alignment = align
        p.paragraph_format.space_before = Pt(before); p.paragraph_format.space_after = Pt(after)
        p.paragraph_format.line_spacing = 1.0
        if text:
            r = p.add_run(text); r.font.size = Pt(size); r.bold = bold or None; r.italic = italic or None
            r.font.name = "Arial"
            r._r.get_or_add_rPr().find(qn("w:rFonts")).set(qn("w:hAnsi"), "Arial")
            if color:
                r.font.color.rgb = RGBColor.from_string(color)
        return p

    # top line: the emblem letters and the kind of document (standard.json "cover_emblem",
    # "cover_kind"); with no emblem the kind is centred alone (a QCVN, an older "TIÊU CHUẨN VIỆT NAM")
    emblem, kind = CFG["cover_emblem"], CFG["cover_kind"]
    p = doc.paragraphs[0] if doc.paragraphs else doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT if emblem else WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0)
    if emblem:
        p.paragraph_format.tab_stops.add_tab_stop(Cm(4.2), WD_TAB_ALIGNMENT.LEFT)
        r = p.add_run(emblem); r.bold = True; r.font.size = Pt(30); r.font.name = "Arial"
        r.font.color.rgb = RGBColor(0x1F, 0x3A, 0x68)
    if kind:
        r = p.add_run(("\t" if emblem else "") + kind); r.bold = True; r.font.size = Pt(13); r.font.name = "Arial"
        r.font.color.rgb = RGBColor(0x1F, 0x3A, 0x68)
    band = para(after=0)
    para_border(band, "bottom", sz=96, color="F5C400", space=0)
    band.paragraph_format.line_spacing = Pt(4)
    if CFG["cover_national_standard_en"]:
        para(CFG["cover_national_standard_en"], size=9, italic=True, align=WD_ALIGN_PARAGRAPH.RIGHT, before=4, color="595959")
    para(before=150)
    para(CFG["code"], size=26, bold=True, after=8, color="1F3A68")
    under_code = CFG["cover_subtitle_place"] == "code"
    if CFG["cover_subtitle"] and under_code:   # e.g. "Xuất bản lần 2" printed under the code
        para(CFG["cover_subtitle"], size=13, after=8, color="1F3A68")
    para(after=40)
    para(CFG["cover_title"], size=24, bold=True, after=6)
    if CFG["cover_subtitle"] and not under_code:
        para(CFG["cover_subtitle"], size=16, bold=True, after=14)
    if CFG["cover_title_en"]:
        para(CFG["cover_title_en"], size=13, italic=True, after=0, color="404040")
    para(before=250)
    para(CFG["cover_place_year"], size=13, bold=True, after=6)
    band2 = para()
    para_border(band2, "bottom", sz=96, color="F8C9A0", space=0)
    band2.paragraph_format.line_spacing = Pt(4)


# ------------------------------------------------------------------ tables

def merge_continuations(items, tables):
    """Glue 'Bảng X (tiếp theo / kết thúc)' tables onto the table they continue."""
    out = []
    for it in items:
        if it[0] == "TABLE" and len(out) >= 2 and out[-1][0] == "CAPCONT" and out[-2][0] == "TABLE":
            a = tables[out[-2][1]] if isinstance(out[-2][1], str) else out[-2][1]
            b = tables[it[1]]
            if len(a["widths"]) == len(b["widths"]):
                sig = lambda t, r: tuple(re.sub(r"\W", "", "".join(p["t"] for p in c["paras"])) for c in t["cells"] if c["r0"] == r)
                drop = 0
                while drop < b["nrows"] and drop < a["nrows"] and sig(a, drop) == sig(b, drop) and sig(b, drop):
                    drop += 1
                # also drop rows that are only column numbers repeated (1 2 3 ...)
                merged = {"id": a["id"], "widths": a["widths"], "nrows": a["nrows"] + b["nrows"] - drop,
                          "cells": list(a["cells"]), "header": drop or a.get("header", 0)}
                for c in b["cells"]:
                    if c["r0"] < drop:
                        continue
                    c2 = dict(c); c2["r0"] += a["nrows"] - drop; c2["r1"] += a["nrows"] - drop
                    merged["cells"].append(c2)
                out.pop()  # caption
                out[-1] = ("TABLE", merged)
                continue
            out[-1] = ("CAP", out[-1][1])
        out.append(it)
    return [("CAP", x[1]) if x[0] == "CAPCONT" else x for x in out]


TABLE_FIX = CFG["table_fix"]


# a unit line under a bold column heading ("MPa", "kN/m", "N/mm²") does not make the row a body row
UNIT_1 = r"(?:k|M|G)?(?:N|Pa|J|W)|kg|m|cm|mm|km|°C|rad|Hz|dB"
UNIT = r"(?:(?:" + UNIT_1 + r")[²³]?(?:\s*[/·.]\s*(?:" + UNIT_1 + r")[²³]?)*)"


def para_is_bold(p):
    if p["b"]:
        return True
    rest = re.sub(r"\$[^$]*\$", "", p["t"])
    rest = re.sub(r"\*\*[^*]*\*\*", "", rest)
    return re.fullmatch(r"[\s,.;:()×x/°%²³]*" + UNIT + r"?[\s,.;:()×x/°%²³m]*", rest) is not None


def detect_header(t):
    nrows, ncols = t["nrows"], len(t["widths"])
    hdr = t.get("header", 0)
    if not hdr:
        r = 0
        while r < min(nrows, 5):
            cs = [c for c in t["cells"] if c["r0"] <= r < c["r1"]]
            full_row = len(cs) == 1 and cs[0]["c1"] - cs[0]["c0"] == ncols
            if r > 0 and full_row:
                break
            if cs and all(all(para_is_bold(p) for p in c["paras"]) for c in cs if c["paras"]) and any(c["paras"] for c in cs):
                r = max(c["r1"] for c in cs if c["r0"] <= r)
                hdr = r
            else:
                break
    # a cell that starts in the header and spans further pulls the header down
    changed = True
    while changed and hdr:
        changed = False
        for c in t["cells"]:
            if c["r0"] < hdr < c["r1"]:
                hdr = c["r1"]; changed = True
    return hdr


NUMROW = re.compile(r"\(?\d+\)?")


def collapse_header(t, hdr):
    """Rows of a header that were only split by PDF line positions become one row,
    each column's lines joined into one centred paragraph.  A last header row of column numbers
    ("1 | 2 | … | 7", bold like the header) stays a row of its own under the joined rows."""
    if hdr <= 1:
        return t, hdr
    last = [c for c in t["cells"] if c["r0"] == hdr - 1]
    texts = lambda c: [p["t"].strip() for p in c["paras"] if p["t"].strip()]
    if len(last) >= 2 and all(c["r1"] == hdr and texts(c) and all(NUMROW.fullmatch(x) for x in texts(c))
                              for c in last):
        if hdr == 2:
            return t, hdr
        t2, _ = collapse_header(t, hdr - 1)
        return dict(t2, header=2), 2
    hcells = [c for c in t["cells"] if c["r0"] < hdr]
    if any(c["c1"] - c["c0"] > 1 and not (c["r0"] == 0 and c["r1"] == hdr) for c in hcells):
        return t, hdr
    cols = {}
    for c in sorted(hcells, key=lambda c: (c["c0"], c["r0"])):
        key = (c["c0"], c["c1"])
        cols.setdefault(key, []).extend(p["t"].strip() for p in c["paras"] if p["t"].strip())
    cells = []
    for (c0, c1), texts in cols.items():
        txt = " ".join(texts)
        cells.append({"r0": 0, "r1": 1, "c0": c0, "c1": c1,
                      "paras": [{"t": txt, "b": True, "a": "c", "y": 0, "y1": 0}] if txt else []})
    for c in t["cells"]:
        if c["r0"] >= hdr:
            c2 = dict(c); c2["r0"] -= hdr - 1; c2["r1"] -= hdr - 1
            cells.append(c2)
    return dict(t, cells=cells, nrows=t["nrows"] - hdr + 1, header=1), 1


def apply_borders(tbl, hidden=frozenset()):
    """Uniform 0.5 pt grid on every w:tc (vMerge continuations included).
    hidden: {(row, col)} = the horizontal edge above `row` in grid column `col` is suppressed
    (lines of one logical row that the PDF split into sub-rows)."""
    trs = tbl._tbl.findall(qn("w:tr"))
    grid = []          # per row: list of (tc, c0, c1, vmerge)  vmerge in {None,'restart','continue'}
    for tr in trs:
        row, col = [], 0
        for tc in tr.findall(qn("w:tc")):
            tcPr = tc.find(qn("w:tcPr"))
            span, vm = 1, None
            if tcPr is not None:
                gs = tcPr.find(qn("w:gridSpan"))
                if gs is not None:
                    span = int(gs.get(qn("w:val")))
                v = tcPr.find(qn("w:vMerge"))
                if v is not None:
                    vm = "restart" if v.get(qn("w:val")) == "restart" else "continue"
            row.append((tc, col, col + span, vm))
            col += span
        grid.append(row)

    def at(ri, c):
        if 0 <= ri < len(grid):
            for e in grid[ri]:
                if e[1] <= c < e[2]:
                    return e
        return None
    order = ("shd", "noWrap", "tcMar", "textDirection", "tcFitText", "vAlign", "hideMark")
    for ri, row in enumerate(grid):
        for tc, c0, c1, vm in row:
            top = not (vm == "continue" or all((ri, c) in hidden for c in range(c0, c1)))
            nxt = at(ri + 1, c0)
            bottom = not ((nxt is not None and nxt[3] == "continue")
                          or (ri + 1 < len(grid) and all((ri + 1, c) in hidden for c in range(c0, c1))))
            tcPr = tc.find(qn("w:tcPr"))
            if tcPr is None:
                tcPr = OxmlElement("w:tcPr"); tc.insert(0, tcPr)
            old = tcPr.find(qn("w:tcBorders"))
            if old is not None:
                tcPr.remove(old)
            b = OxmlElement("w:tcBorders")
            for side, on in (("top", top), ("left", True), ("bottom", bottom), ("right", True)):
                e = OxmlElement(f"w:{side}")
                if on:
                    e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "4"); e.set(qn("w:space"), "0"); e.set(qn("w:color"), "000000")
                else:
                    e.set(qn("w:val"), "nil")
                b.append(e)
            ref = next((ch for ch in tcPr if ch.tag.split("}")[1] in order), None)
            if ref is not None:
                ref.addprevious(b)
            else:
                tcPr.append(b)


def vmerge_rows(tbl):
    """Rows that must stay with the next one because a vertically merged cell continues there.
    Word prints the text of a merged cell only on the page where it starts, so a page break
    inside the group leaves the cells on the next page empty."""
    keep, start = set(), {}   # start: grid column -> first row of the open vMerge group
    for i, tr in enumerate(tbl._tbl.findall(qn("w:tr"))):
        col = 0
        for tc in tr.findall(qn("w:tc")):
            tcPr = tc.find(qn("w:tcPr"))
            span, vm = 1, None
            if tcPr is not None:
                gs = tcPr.find(qn("w:gridSpan"))
                span = int(gs.get(qn("w:val"))) if gs is not None else 1
                vm = tcPr.find(qn("w:vMerge"))
            if vm is not None and vm.get(qn("w:val")) != "restart" and col in start:
                keep.update(range(start[col], i))   # rows start .. i-1 keep with the next
            elif vm is not None:
                start[col] = i
            else:
                start.pop(col, None)
            col += span
    return keep


def free_notes_row(tbl):
    """A last row that is one full-width cell (the table notes) may split across pages, so that a
    long notes cell does not push the whole table end onto the next page."""
    trs = tbl._tbl.findall(qn("w:tr"))
    if len(trs) < 2:
        return
    tcs = trs[-1].findall(qn("w:tc"))
    span = tcs[0].find(qn("w:tcPr")) if len(tcs) == 1 else None
    span = span.find(qn("w:gridSpan")) if span is not None else None
    ncols = len(tbl._tbl.tblGrid.findall(qn("w:gridCol")))
    if ncols > 1 and span is not None and int(span.get(qn("w:val"))) == ncols:
        trPr = trs[-1].find(qn("w:trPr"))
        for cs in (trPr.findall(qn("w:cantSplit")) if trPr is not None else []):
            trPr.remove(cs)


def keep_rows_together(tbl, nrows, hdr):
    """keepNext on every paragraph (vMerge continuations included) of the rows that must stay
    with the next one: short tables whole; long ones header + 2 rows, the last 3 rows, and the
    rows of every vertically merged cell."""
    merged = vmerge_rows(tbl)
    for i, tr in enumerate(tbl._tbl.findall(qn("w:tr"))):
        if i >= nrows - 1:
            break
        if nrows <= 14 or i < hdr + 2 or i >= nrows - 3 or i in merged:
            for p in tr.iter(qn("w:p")):
                pPr = p.find(qn("w:pPr"))
                if pPr is None:
                    pPr = OxmlElement("w:pPr"); p.insert(0, pPr)
                if pPr.find(qn("w:keepNext")) is None:
                    kn = OxmlElement("w:keepNext")
                    ps = pPr.find(qn("w:pStyle"))
                    if ps is not None:
                        ps.addnext(kn)
                    else:
                        pPr.insert(0, kn)


def merge_note_rows(t):
    """Trailing full-width rows (notes, footnotes) that the PDF line split cut apart -> one cell."""
    ncols, nrows = len(t["widths"]), t["nrows"]
    full = lambda c: c["c0"] == 0 and c["c1"] == ncols
    r = nrows
    while r > 0:
        cs = [c for c in t["cells"] if c["r0"] <= r - 1 < c["r1"]]
        if len(cs) == 1 and full(cs[0]) and cs[0]["r0"] == r - 1 and cs[0]["paras"]:
            r -= 1
        else:
            break
    if nrows - r < 2:
        return t
    tail = sorted([c for c in t["cells"] if c["r0"] >= r], key=lambda c: c["r0"])
    paras = [p for c in tail for p in c["paras"]]
    cell = dict(tail[0], r0=r, r1=r + 1, paras=paras, hide_top=False, hide_bottom=False)
    cells = [c for c in t["cells"] if c["r0"] < r] + [cell]
    return dict(t, cells=cells, nrows=r + 1)


def fit_short_cells(t, hdr, ws):
    """Column widths (pt, summing to TEXT_W_PT) widened so that short body entries such as
    "1 200 min." stay on one line in the output font, taking the room from columns with slack.
    The source font is often narrower than FONT, so the PDF column widths alone make them wrap."""
    font, pad = fitz.Font("tiro"), 2 * 70 / 20 + 2   # Times metrics; cell margins + border
    need = [0.0] * len(ws)
    for c in t["cells"]:
        if c["r0"] < hdr or c["c1"] - c["c0"] != 1:
            continue
        for p in c["paras"]:
            plain = re.sub(r"[*$]|[_^]\{[^}]*\}", "", p["t"]).strip()
            if 0 < len(plain) <= 12:
                need[c["c0"]] = max(need[c["c0"]], font.text_length(plain, fontsize=TABLE_PT) + pad)
    short = sum(max(0.0, n - w) for n, w in zip(need, ws))
    slack = [max(0.0, w - n) for n, w in zip(need, ws)]
    if short == 0 or sum(slack) < short:
        return ws
    return [max(w, n) - (slack[k] * short / sum(slack) if w > n else 0) for k, (n, w) in enumerate(zip(need, ws))]


def build_table(doc, t):
    t = dict(t, cells=[dict(c, paras=[dict(p, t=TABLE_FIX.get(p["t"], p["t"])) for p in c["paras"]]) for c in t["cells"]])
    t, hdr = collapse_header(t, detect_header(t))
    t = merge_note_rows(t)
    ws = fit_short_cells(t, hdr, [w * TEXT_W_PT / sum(t["widths"]) for w in t["widths"]])
    tot = sum(ws)
    scale = TEXT_W_PT / tot
    nrows, ncols = t["nrows"], len(ws)
    tbl = doc.add_table(rows=nrows, cols=ncols)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    tblPr = tbl._tbl.tblPr
    lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tblPr.append(lay)
    tw = OxmlElement("w:tblW"); tw.set(qn("w:w"), str(int(TEXT_W_PT * 20))); tw.set(qn("w:type"), "dxa")
    old = tblPr.find(qn("w:tblW"))
    if old is not None:
        tblPr.remove(old)
    tblPr.append(tw)
    cm = OxmlElement("w:tblCellMar")
    for side, w in (("top", 20), ("left", 70), ("bottom", 20), ("right", 70)):
        e = OxmlElement(f"w:{side}"); e.set(qn("w:w"), str(w)); e.set(qn("w:type"), "dxa"); cm.append(e)
    tblPr.append(cm)
    for k, gc in enumerate(tbl._tbl.tblGrid.findall(qn("w:gridCol"))):
        gc.set(qn("w:w"), str(int(ws[k] * scale * 20)))
    for row in tbl.rows:
        for k in range(ncols):
            row.cells[k].width = Pt(ws[k] * scale)
    # header rows: leading rows whose cells are all bold
    for i in range(min(hdr, nrows)):
        trPr = tbl.rows[i]._tr.get_or_add_trPr()
        th = OxmlElement("w:tblHeader"); trPr.append(th)
    for i in range(nrows):
        trPr = tbl.rows[i]._tr.get_or_add_trPr()
        cs = OxmlElement("w:cantSplit"); trPr.append(cs)
    used = set()
    for c in sorted(t["cells"], key=lambda c: (c["r0"], c["c0"])):
        span = {(i, j) for i in range(c["r0"], c["r1"]) for j in range(c["c0"], c["c1"])}
        if span & used or c["r1"] > nrows:
            continue
        used |= span
        cell = tbl.cell(c["r0"], c["c0"])
        if c["r1"] - c["r0"] > 1 or c["c1"] - c["c0"] > 1:
            cell = cell.merge(tbl.cell(c["r1"] - 1, c["c1"] - 1))
        set_cell_border(cell, top=not c.get("hide_top"), bottom=not c.get("hide_bottom"), left=True, right=True)
        if c["r0"] < hdr:
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            shade(cell, "F2F2F2")
        elif c.get("va") == "b":
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.BOTTOM
        paras = c["paras"]
        if paras and re.match(r"^(\**CHÚ THÍCH|\$\{?\}?\^|Các ký hiệu)", paras[0]["t"]) and c["c1"] - c["c0"] == ncols:
            # note cell: re-flow the PDF lines into one paragraph per note
            joined = []
            for p in paras:
                txt = p["t"].strip()
                cont = (re.match(r"^[a-zà-ỹđ,.;:)(\-–−$]", txt)
                        and not re.match(r"^(\$[^$]*\$|\S{1,6})\s*là\b", txt)
                        and not re.match(r"^\$\{?\}?\^", txt))
                if joined and cont:
                    sep = "" if re.match(r"[,.;:)]", txt) else " "
                    joined[-1] = dict(joined[-1], t=joined[-1]["t"] + sep + txt)
                else:
                    joined.append(dict(p, t=txt, a="l"))
            paras = [dict(p, a="j") for p in joined]
        elif c["r0"] < hdr and len(paras) > 1:
            paras = [dict(paras[0], t=" ".join(p["t"].strip() for p in paras), a="c")]
        first = True
        for p in paras:
            par = cell.paragraphs[0] if first else cell.add_paragraph()
            first = False
            par.style = doc.styles["Table Text"]
            par.alignment = {"c": WD_ALIGN_PARAGRAPH.CENTER, "r": WD_ALIGN_PARAGRAPH.RIGHT,
                             "j": WD_ALIGN_PARAGRAPH.JUSTIFY}.get(p["a"], WD_ALIGN_PARAGRAPH.LEFT)
            plain = re.sub(r"[*$]|[_^]\{[^}]*\}", "", p["t"]).strip()
            if c["r0"] >= hdr and p["a"] == "c" and (len(plain) > 30 or re.match(r"^(\d+\.|[a-zđ]\))\s", plain)):
                par.alignment = WD_ALIGN_PARAGRAPH.LEFT
            if c["r0"] < hdr:
                par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            # short tables stay on one page; long ones keep the header with two body rows
            if c["r1"] < nrows and (nrows <= 12 or c["r0"] < hdr + 2):
                par.paragraph_format.keep_with_next = True
            txt = p["t"]
            if re.fullmatch(r"\s*[-–−+]\s*\d+(,\d+)?\s*", txt):
                txt = re.sub(r"^\s*[-–−]\s*", "−", txt.strip())
                txt = re.sub(r"^\+\s*", "+", txt)
            note = txt.startswith("CHÚ THÍCH")
            if not add_cell_math(par, txt, NOTE_PT if note else TABLE_PT):
                add_runs(par, txt, size=NOTE_PT if note else TABLE_PT)
        if first:
            cell.paragraphs[0].style = doc.styles["Table Text"]
    # unify borders of unmerged cells left untouched
    for row in tbl.rows:
        for cell in row.cells:
            tcPr = cell._tc.get_or_add_tcPr()
            if tcPr.find(qn("w:tcBorders")) is None:
                set_cell_border(cell, top=True, bottom=True, left=True, right=True)
    hidden = set()
    for c in t["cells"]:
        for col in range(c["c0"], c["c1"]):
            if c.get("hide_top"):
                hidden.add((c["r0"], col))
            if c.get("hide_bottom"):
                hidden.add((c["r1"], col))
    apply_borders(tbl, hidden)
    keep_rows_together(tbl, nrows, hdr)
    free_notes_row(tbl)
    # paragraph after the table for spacing
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(0)
    sp.paragraph_format.line_spacing = Pt(6)
    return tbl


# ------------------------------------------------------------------ figures

def autocrop(pix):
    """Trim near-white margins; returns fitz.IRect in pixel space."""
    g = fitz.Pixmap(fitz.csGRAY, pix) if pix.n > 1 else pix
    w, h = g.width, g.height
    s = g.samples
    rows = [y for y in range(h) if min(s[y * w:(y + 1) * w]) < 235]
    if not rows:
        return fitz.IRect(0, 0, w, h)
    y0, y1 = rows[0], rows[-1]
    cols = [x for x in range(w) if any(s[y * w + x] < 235 for y in range(y0, y1 + 1, 2))]
    x0, x1 = cols[0], cols[-1]
    pad = 8
    return fitz.IRect(max(0, x0 - pad), max(0, y0 - pad), min(w, x1 + pad + 1), min(h, y1 + pad + 1))


def crop_pixmap(pix, r):
    out = fitz.Pixmap(pix.colorspace, r, pix.alpha)
    out.copy(pix, r)
    return out


def add_figure(doc, name, max_w_pt=None, scale=1.0):
    pix = fitz.Pixmap(f"{EX}/img/{name}.png")
    if pix.alpha:
        pix = fitz.Pixmap(pix, 0)
    r = autocrop(pix)
    sub = crop_pixmap(pix, r)
    sub.set_origin(0, 0)
    data = sub.tobytes("png")
    w_pt = r.width * 72 / 300.0
    max_w = max_w_pt or TEXT_W_PT
    w_pt = min(w_pt, max_w) * scale
    p = doc.add_paragraph(style=doc.styles["Figure"])
    p.add_run().add_picture(io.BytesIO(data), width=Pt(w_pt))
    return p


def build_grid(doc, widths, rows, hdr):
    nr, nc = len(rows), len(widths)
    tot = sum(widths)
    tbl = doc.add_table(rows=nr, cols=nc)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tblPr = tbl._tbl.tblPr
    lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tblPr.append(lay)
    cm = OxmlElement("w:tblCellMar")
    for side, w in (("top", 30), ("left", 70), ("bottom", 30), ("right", 70)):
        e = OxmlElement(f"w:{side}"); e.set(qn("w:w"), str(w)); e.set(qn("w:type"), "dxa"); cm.append(e)
    tblPr.append(cm)
    wpt = [TEXT_W_PT * w / tot for w in widths]
    for k, gc in enumerate(tbl._tbl.tblGrid.findall(qn("w:gridCol"))):
        gc.set(qn("w:w"), str(int(wpt[k] * 20)))
    for row in tbl.rows:
        for k in range(nc):
            row.cells[k].width = Pt(wpt[k])
    for r in range(min(hdr, nr)):
        tbl.rows[r]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    for r in range(nr):
        tbl.rows[r]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    # owners
    for r in range(nr):
        for c in range(nc):
            v = rows[r][c] if c < len(rows[r]) else ""
            if v in ("^", "<"):
                continue
            r1, c1 = r + 1, c + 1
            while c1 < nc and c1 < len(rows[r]) and rows[r][c1] == "<":
                c1 += 1
            while r1 < nr and c < len(rows[r1]) and rows[r1][c] == "^":
                r1 += 1
            cell = tbl.cell(r, c)
            if r1 - r > 1 or c1 - c > 1:
                cell = cell.merge(tbl.cell(r1 - 1, c1 - 1))
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if r < hdr:
                shade(cell, "F2F2F2")
            first = True
            for part in v.split(" // "):
                par = cell.paragraphs[0] if first else cell.add_paragraph()
                first = False
                par.style = doc.styles["Table Text"]
                left = part.startswith("L:")
                if left:
                    part = part[2:]
                par.alignment = WD_ALIGN_PARAGRAPH.LEFT if left else WD_ALIGN_PARAGRAPH.CENTER
                if r1 < nr and (nr <= 12 or r < hdr + 2):
                    par.paragraph_format.keep_with_next = True
                mm = re.fullmatch(r"\{img (\S+) ([\d.]+)\}", part.strip())
                if mm:
                    pix = fitz.Pixmap(f"{EX}/img/{mm.group(1)}.png")
                    rr = autocrop(pix)
                    sub = crop_pixmap(pix, rr)
                    par.add_run().add_picture(io.BytesIO(sub.tobytes("png")), width=Cm(float(mm.group(2))))
                    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    continue
                lead = len(part) - len(part.lstrip(" "))
                if lead:
                    par.paragraph_format.left_indent = Cm(0.5)
                if not add_cell_math(par, part.strip(), TABLE_PT):
                    add_runs(par, part.strip(), size=TABLE_PT)
    for row in tbl.rows:
        for cell in row.cells:
            set_cell_border(cell, top=True, bottom=True, left=True, right=True)
    apply_borders(tbl)
    keep_rows_together(tbl, nr, hdr)
    free_notes_row(tbl)
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(0)
    sp.paragraph_format.line_spacing = Pt(6)


# ------------------------------------------------------------------ page layout

def page_break_before(el):
    """Start a body element on a new page (a table: through the first paragraph of its first cell)."""
    p = el if el.tag == qn("w:p") else next(el.iter(qn("w:p")))
    Paragraph(p, None).paragraph_format.page_break_before = True


def el_text(e):
    return "".join(t.text or "" for t in e.iter(qn("w:t")))


def el_style(e):
    ps = e.find(qn("w:pPr") + "/" + qn("w:pStyle"))
    return ps.get(qn("w:val")) if ps is not None else ""


def landscape_groups():
    """standard.json "landscape_tables": a list whose items are a caption prefix ("Bảng 6",
    "Table B.2") or a list of prefixes of consecutive tables that share one landscape section."""
    return [[g] if isinstance(g, str) else list(g) for g in CFG.get("landscape_tables") or []]


def landscape_block(ch, names, cap_style, note_style, fig_style):
    """(first, last) body indices of a landscape group: from the caption of names[0] to the
    caption of names[-1], then that table with what belongs to it: a right-aligned unit line,
    continuation captions ("(tiếp theo)", "(kết thúc)") and their tables, spacer paragraphs and
    notes.  It stops at body text, a figure, an equation or another caption.
    In a lane (scripts/lanes.py), a group with a caption the lane does not hold is another
    lane's: None (skipped) instead of an error."""
    M_OMATH = "{http://schemas.openxmlformats.org/officeDocument/2006/math}oMath"
    starts = lambda t, n: re.match(re.escape(n) + r"(?![\w.])", t.strip()) is not None
    caps = [(i, el_text(e)) for i, e in enumerate(ch) if e.tag == qn("w:p") and el_style(e) == cap_style]
    first = next((i for i, t in caps if starts(t, names[0])), None)
    if first is None:
        if stdcfg.lane():
            return None
        sys.exit(f"build.py: landscape_tables: no caption starts with {names[0]!r}")
    pos = first
    for n in names[1:]:
        pos = next((i for i, t in caps if i > pos and starts(t, n)), None)
        if pos is None:
            if stdcfg.lane():
                return None
            sys.exit(f"build.py: landscape_tables: no caption starts with {n!r} after {names[0]!r}")
    last, table_seen = pos, False
    for i in range(pos + 1, len(ch)):
        e = ch[i]
        if e.tag == qn("w:tbl"):
            last, table_seen = i, True
            continue
        if e.tag != qn("w:p") or e.find(qn("w:pPr") + "/" + qn("w:sectPr")) is not None:
            break
        st, t = el_style(e), el_text(e)
        jc = e.find(qn("w:pPr") + "/" + qn("w:jc"))
        if st == cap_style:
            if not any(starts(t, n) for n in names):
                break
            continue
        if st == fig_style or next(e.iter(qn("w:drawing")), None) is not None or e.find(".//" + M_OMATH) is not None:
            break
        if st == note_style or not t.strip():
            if table_seen:
                last = i
            continue
        if jc is not None and jc.get(qn("w:val")) == "right":   # "@R" unit line above a table
            continue
        break
    if not table_seen:
        sys.exit(f"build.py: landscape_tables: no table after the caption {names[-1]!r}")
    return first, last


def landscape_table(tbl, f, size_pt):
    """Widen a table from the portrait to the landscape text width; optional smaller font."""
    for e in tbl.iter(qn("w:gridCol"), qn("w:tcW"), qn("w:tblW")):
        if e.tag == qn("w:gridCol") or e.get(qn("w:type")) == "dxa":
            e.set(qn("w:w"), str(int(round(int(e.get(qn("w:w"))) * f))))
    if size_pt:
        for e in tbl.iter(qn("w:sz"), qn("w:szCs")):
            if e.get(qn("w:val")) in (str(int(TABLE_PT * 2)), str(int(NOTE_PT * 2))):
                e.set(qn("w:val"), str(int(round(size_pt * 2))))
        for e in tbl.iter(qn("w:left"), qn("w:right")):
            if e.getparent().tag == qn("w:tblCellMar"):
                e.set(qn("w:w"), "40")


def section_break(sect):
    """An empty, minimal-height paragraph that ends a section with the given sectPr."""
    p = OxmlElement("w:p")
    ppr = OxmlElement("w:pPr")
    sp = OxmlElement("w:spacing")
    for k, v in (("w:before", "0"), ("w:after", "0"), ("w:line", "20"), ("w:lineRule", "exact")):
        sp.set(qn(k), v)
    ppr.append(sp)
    ppr.append(sect)
    p.append(ppr)
    return p


def apply_landscape(doc):
    """Put the tables listed in standard.json "landscape_tables" on A4 landscape pages, as the
    source prints them.  Layout only: no text changes.  "landscape_table_pt" sets their font size."""
    groups = landscape_groups()
    if not groups:
        return
    body = doc.element.body
    final = body.find(qn("w:sectPr"))
    ch = list(body)
    sid = lambda name: doc.styles[name].style_id
    found = [(landscape_block(ch, g, sid("Caption TCVN"), sid("Note"), sid("Figure")), g) for g in groups]
    other = [g for b, g in found if b is None]   # in a lane: groups of the other lanes
    groups = [g for b, g in found if b is not None]
    if other:
        print("landscape: not in this lane:", ", ".join("+".join(g) for g in other))
    blocks = sorted(b for b, g in found if b is not None)
    if not blocks:
        return
    for (a0, a1), (b0, b1) in zip(blocks, blocks[1:]):
        if b0 <= a1:
            sys.exit("build.py: landscape_tables: two groups overlap; list consecutive tables in one group")
    f = LAND_TEXT_W / TEXT_W
    size = CFG.get("landscape_table_pt")
    for first, last in reversed(blocks):
        for k in range(first, last + 1):
            if ch[k].tag == qn("w:tbl"):
                landscape_table(ch[k], f, size)
        land = deepcopy(final)
        for tag in ("w:headerReference", "w:footerReference", "w:pgNumType", "w:titlePg"):
            for e in land.findall(qn(tag)):
                land.remove(e)
        pg = land.find(qn("w:pgSz"))
        pg.set(qn("w:w"), str(int(PAGE_H / 635))); pg.set(qn("w:h"), str(int(PAGE_W / 635)))
        pg.set(qn("w:orient"), "landscape")
        mar = land.find(qn("w:pgMar"))
        for k, v in (("top", LM_T), ("bottom", LM_B), ("left", LM_L), ("right", LM_R)):
            mar.set(qn("w:" + k), str(int(v / 635)))
        ch[last].addnext(section_break(land))
        ch[first].addprevious(section_break(deepcopy(final)))   # ends the portrait part before
    # page numbering restarts only in the first section that set it; later sections continue
    seen = False
    for sp in body.iter(qn("w:sectPr")):
        for pn in sp.findall(qn("w:pgNumType")):
            if seen:
                sp.remove(pn)
            seen = True
    for sec in doc.sections:
        if sec.page_width > sec.page_height:
            build_header_footer(sec, LAND_TEXT_W)
    print(f"landscape: {len(blocks)} section(s)", ", ".join("+".join(g) for g in groups))


# ------------------------------------------------------------------ main

def load_eqs():
    eqs = {}
    if not os.path.exists(f"{EX}/eqs.txt"):  # phase 1 builds before any equation is typed
        return eqs
    for line in open(f"{EX}/eqs.txt", encoding="utf-8"):
        if not line.strip() or line.startswith("#"):
            continue
        name, num, tex = [x.strip() for x in line.split("|", 2)]
        eqs[name] = (num, tex)
    return eqs


def add_equation(doc, tex, num, left=None, pt=None):
    """Display equation (oMathPara); a number is set with Word's '#(n)' equation-array syntax.
    left: None = centred; otherwise left-aligned with this indent in cm (an unnumbered formula
    the source sets flush left).  pt: equation font size, for a formula wider than the line
    (the number keeps the body size)."""
    Mn = "http://schemas.openxmlformats.org/officeDocument/2006/math"
    mk = lambda tag: etree.Element("{%s}%s" % (Mn, tag))
    om = omml_elem(tex)
    set_math_font(om, pt or BODY)
    for nary in om.iter("{%s}nary" % Mn):
        pr = nary.find("{%s}naryPr" % Mn)
        if pr is None:
            pr = mk("naryPr"); nary.insert(0, pr)
        ll = pr.find("{%s}limLoc" % Mn)
        if ll is None:
            ll = mk("limLoc"); pr.insert(0, ll)
        ll.set("{%s}val" % Mn, "undOvr")
    para = mk("oMathPara")
    if left is not None:
        ppr = mk("oMathParaPr"); para.append(ppr)
        jc = etree.SubElement(ppr, "{%s}jc" % Mn); jc.set("{%s}val" % Mn, "left")
    o = mk("oMath"); para.append(o)
    if num:
        ea = mk("eqArr"); o.append(ea)
        pr = mk("eqArrPr"); md = etree.SubElement(pr, "{%s}maxDist" % Mn); md.set("{%s}val" % Mn, "1"); ea.append(pr)
        e = mk("e"); ea.append(e)
        for ch in list(om):
            e.append(ch)
        r0 = etree.SubElement(e, "{%s}r" % Mn)
        etree.SubElement(r0, "{%s}t" % Mn).text = "#"
        r = etree.SubElement(e, "{%s}r" % Mn)
        mrpr = etree.SubElement(r, "{%s}rPr" % Mn)
        etree.SubElement(mrpr, "{%s}nor" % Mn)
        rpr = etree.SubElement(r, qn("w:rPr"))
        f = etree.SubElement(rpr, qn("w:rFonts")); f.set(qn("w:ascii"), FONT); f.set(qn("w:hAnsi"), FONT)
        sz = etree.SubElement(rpr, qn("w:sz")); sz.set(qn("w:val"), str(BODY * 2))
        t = etree.SubElement(r, "{%s}t" % Mn); t.text = num
    else:
        for ch in list(om):
            o.append(ch)
    p = doc.add_paragraph(style=doc.styles["Equation"])
    if left is not None:
        p.paragraph_format.left_indent = Cm(left)
    p._p.append(etree.fromstring(etree.tostring(para)))
    return p


def directive_opts(line):
    """Options of an @EQ / @FIG line: the `name=value` and bare-word tokens after the key and
    before a `%%` comment ("[499x34]" size notes are ignored)."""
    opts = {}
    for tok in line.split("%%")[0].split()[2:]:
        if tok.startswith("["):
            continue
        k, _, v = tok.partition("=")
        opts[k] = v
    return opts


def eq_layout(opts):
    """(left, pt) of add_equation from @EQ options: `left` or `left=<indent cm>`, `pt=<size>`."""
    left = None
    if "left" in opts:
        left = float(opts["left"]) if opts["left"] else 1.0
    return left, (float(opts["pt"]) if opts.get("pt") else None)


LIST_RE = re.compile(r"^([a-zđ]\)|\d+\)|–|-|−|•)\s+(.*)$")
CLAUSE_RE = re.compile(r"^\*\*((?:\d+|[A-Z])(?:\.\d+)+)\*\*\s*(.*)$")


def main():
    eqs = load_eqs()
    tables = json.load(open(f"{EX}/tables.json", encoding="utf-8"))
    src = [l.rstrip("\n") for l in open(f"{EX}/src.txt", encoding="utf-8")]
    # pass 1: items
    items = []
    for line in src:
        if not line.strip() or line.startswith("%%"):
            continue
        if line.startswith("@TABLE"):
            items.append(("TABLE", line.split()[1]))
        elif line.startswith("CAP ") and re.search(r"\((tiếp theo|kết thúc)\)", line) and "Bảng" in line:
            items.append(("CAPCONT", line[4:]))
        elif line.startswith("CAP "):
            items.append(("CAP", line[4:]))
        else:
            items.append(("LINE", line))
    items = merge_continuations(items, tables)

    doc = docx.Document()
    setup_styles(doc)
    build_cover(doc)
    # front matter section
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    setup_section(sec)
    build_header_footer(sec)
    pg = OxmlElement("w:pgNumType"); pg.set(qn("w:start"), "2"); sec._sectPr.append(pg)
    p = doc.add_paragraph()
    r = p.add_run("MỤC LỤC"); r.bold = True; r.font.size = Pt(14)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(12)
    tp = doc.add_paragraph()
    levels = int(CFG["toc_levels"])
    add_field(tp, f'TOC \\o "1-{levels}" \\h \\z \\u', "Nhấn chuột phải → Update Field để cập nhật mục lục.")
    pb = doc.add_paragraph(); pb.add_run().add_break(WD_BREAK.PAGE)
    if CFG["foreword"]:   # a source with no foreword gets no "Lời nói đầu" heading and no page for it
        p = doc.add_paragraph()
        r = p.add_run("Lời nói đầu"); r.bold = True; r.font.size = Pt(14)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(12)
        if CFG["foreword_in_toc"]:   # outline level 1: the TOC field (\u) lists it, the look stays
            ol = OxmlElement("w:outlineLvl"); ol.set(qn("w:val"), "0"); p._p.get_or_add_pPr().append(ol)
        for t in CFG["foreword"]:
            add_runs(doc.add_paragraph(), t)   # **bold**, *italic*, \* and $math$ as in src.txt
        pb = doc.add_paragraph(); pb.add_run().add_break(WD_BREAK.PAGE)

    i = 0
    last_was_fig = False
    fig_state = False
    doc_body = doc.element.body
    new_page = None          # index of the body element that @NEWPAGE puts on a new page
    while i < len(items):
        if new_page is not None and len(doc_body) - 1 > new_page:   # last child is the final sectPr
            page_break_before(doc_body[new_page])
            new_page = None
        kind, val = items[i]
        i += 1
        sv = str(val)
        last_was_fig = fig_state          # a figure precedes this item (through notes/legends)
        fig_state = kind == "LINE" and (sv.startswith("@FIG ") or (fig_state and sv.startswith(("NOTE ", "LEG ", "LEGH ", "@C "))))
        if kind == "TABLE":
            build_table(doc, tables[val] if isinstance(val, str) else val)
            continue
        if kind == "CAP":
            p = doc.add_paragraph(style=doc.styles["Caption TCVN"])
            add_runs(p, val)
            nxt = items[i] if i < len(items) else (None, "")
            if nxt[0] == "TABLE" or str(nxt[1]).startswith(("@R ", "@GRID", "@TABLE")):
                keep_next(p)
            continue
        line = val
        if line.startswith("@TITLE "):
            parts = line[7:].split("|")
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(4)
            r = p.add_run(parts[0].strip()); r.bold = True; r.font.size = Pt(13)
            para_border(p, "top", sz=12, space=6)
            p2 = doc.add_paragraph(); p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p2.paragraph_format.space_before = Pt(12); p2.paragraph_format.space_after = Pt(2)
            r = p2.add_run(parts[1].strip()); r.bold = True; r.font.size = Pt(18)
            p3 = doc.add_paragraph(); p3.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p3.add_run(parts[2].strip()); r.italic = True; r.font.size = Pt(13)
            p3.paragraph_format.space_after = Pt(18)
            para_border(p3, "bottom", sz=12, space=10)
            continue
        if line.startswith("@RULE") or line.startswith("@SKIP"):
            continue
        if line.strip() == "@NEWPAGE":
            new_page = len(doc_body) - 1
            continue
        if line.startswith("#A "):
            # appendix: "#A Phụ lục X | (quy định) | Title"
            parts = [x.strip() for x in line[3:].split("|")]
            p = doc.add_paragraph(style=doc.styles["Appendix"])
            p.add_run(parts[0])
            for extra in parts[1:]:
                p.add_run().add_break()
                if extra.startswith("("):
                    r = p.add_run(extra)
                    r.bold = False; r.italic = True; r.font.size = Pt(12)
                else:
                    p.add_run().add_break()
                    add_runs(p, extra)
            continue
        m = re.match(r"^(#{1,3}) (.*)$", line)
        if m:
            lvl = len(m.group(1))
            p = doc.add_paragraph(style=doc.styles[f"Heading {lvl}"])
            add_runs(p, m.group(2))
            continue
        if line.startswith("@EQ "):
            name = line.split()[1]
            if name in eqs:
                num, tex = eqs[name]
                add_equation(doc, tex, num, *eq_layout(directive_opts(line)))
            else:
                p = doc.add_paragraph(f"[[missing eq {name}]]")
            continue
        if line.startswith(("@MATH ", "@MATH[")):
            # "@MATH[left=1.0,pt=10.5] (n) LaTeX": options as for @EQ, comma-separated
            mm = re.match(r"@MATH(?:\[([^\]]*)\])?\s+(\([^)]*\))?\s*(.*)$", line)
            opts = dict(o.strip().partition("=")[::2] for o in (mm.group(1) or "").split(",") if o.strip())
            add_equation(doc, mm.group(3), mm.group(2) or "", *eq_layout(opts))
            continue
        if line.startswith("@FIG "):
            parts = line.split()
            add_figure(doc, parts[1], scale=float(directive_opts(line).get("scale") or 1.0))
            continue
        if line.startswith("@IMG "):
            parts = line.split()
            p = doc.add_paragraph(style=doc.styles["Figure"])
            p.add_run().add_picture(f"{EX}/{parts[1]}", width=Pt(float(parts[2]) if len(parts) > 2 else TEXT_W_PT))
            continue
        nxt_line = str(items[i][1]) if i < len(items) else ""
        before_caption = nxt_line.startswith(("CAP ", "NOTE ", "LEG ", "LEGH ", "@C ")) or (i < len(items) and items[i][0] == "CAP")
        if line.startswith("NOTE "):
            p = doc.add_paragraph(style=doc.styles["Note"])
            add_runs(p, line[5:], size=NOTE_PT)
            if before_caption and last_was_fig:
                keep_next(p)
            continue
        if line.startswith("@R "):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.keep_with_next = True
            add_runs(p, line[3:], size=NOTE_PT)
            continue
        if line.startswith("@C "):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            if before_caption and last_was_fig:   # a sub-caption under a figure stays with its caption
                keep_next(p)
            add_runs(p, line[3:])
            continue
        if line.startswith("SYM "):
            # symbol \t description: with a tab, everything before it is the symbol, which may hold
            # several $math$ parts ("SYM $E_{x}$, $E_{y}$\t..."); without one, the first $math$, or
            # plain upright text up to the first space ("SYM RQD chỉ số...")
            body = line[4:]
            mm = re.match(r"^([^\t]+)\t\s*(.*)$", body) or re.match(r"^(\$[^$]*\$)\s*(.*)$", body) \
                or re.match(r"^(\S+)\s+(.*)$", body)
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.left_indent = Cm(2.0); pf.first_line_indent = Cm(-2.0); pf.space_after = Pt(2)
            pf.tab_stops.add_tab_stop(Cm(2.0))
            add_runs(p, mm.group(1) if mm else body)
            p.add_run("\t")
            add_runs(p, mm.group(2) if mm else "")
            continue
        m = re.match(r"^(>{2,3}) (.*)$", line)
        if m:
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.left_indent = Cm(1.0 * len(m.group(1))); pf.space_after = Pt(3)
            add_runs(p, m.group(2))
            continue
        if line.startswith(("@T ", "@T[")):
            # "@T[3,8] a\tb\tc": tab stops in cm for this line (default standard.json "t_tab_stops")
            mm = re.match(r"@T(?:\[([\d.,\s]*)\])?\s(.*)$", line)
            stops = [float(x) for x in mm.group(1).split(",") if x.strip()] if mm.group(1) else CFG["t_tab_stops"]
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.left_indent = Cm(1.0); pf.space_after = Pt(2)
            for x in stops:
                pf.tab_stops.add_tab_stop(Cm(float(x)))
            parts = mm.group(2).split("\\t")
            for k, part in enumerate(parts):
                if k:
                    p.add_run("\t")
                add_runs(p, part)
            continue
        if line.startswith("LEGH "):
            p = doc.add_paragraph(style=doc.styles["Note"])
            if before_caption and last_was_fig:
                keep_next(p)
            p.paragraph_format.space_after = Pt(0)
            add_runs(p, line[5:], size=NOTE_PT)
            continue
        if line.startswith("LEG "):
            p = doc.add_paragraph(style=doc.styles["Note"])
            if before_caption and last_was_fig:
                keep_next(p)
            p.paragraph_format.left_indent = Cm(0.75); p.paragraph_format.space_after = Pt(0)
            add_runs(p, line[4:], size=NOTE_PT)
            continue
        if line.startswith("@GRID"):
            spec = line.split()
            widths = [float(x) for x in spec[1].split(",")]
            hdr = 0
            for x in spec[2:]:
                if x.startswith("H="):
                    hdr = int(x[2:])
            rows = []
            while i < len(items) and items[i][1] != "@ENDGRID":
                rows.append([c.strip() for c in items[i][1].split(" | ")])
                i += 1
            i += 1
            build_grid(doc, widths, rows, hdr)
            continue
        if line.startswith("> "):
            body = line[2:]
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.left_indent = Cm(1.0); pf.space_after = Pt(3)
            add_runs(p, body)
            continue
        if line.startswith("TERM "):
            p = doc.add_paragraph()
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.space_before = Pt(6); p.paragraph_format.space_after = Pt(0)
            add_runs(p, "**" + line[5:] + "**")
            continue
        if line.startswith("TERMNAME "):
            p = doc.add_paragraph()
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.space_after = Pt(3)
            add_runs(p, line[9:])
            continue
        m = CLAUSE_RE.match(line)
        if m:
            p = doc.add_paragraph()
            r = p.add_run(m.group(1)); r.bold = True
            p.add_run(" ")
            add_runs(p, m.group(2))
            continue
        m = LIST_RE.match(line)
        if m:
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.left_indent = Cm(0.75); pf.first_line_indent = Cm(-0.75); pf.space_after = Pt(3)
            pf.tab_stops.add_tab_stop(Cm(0.75))
            p.add_run(m.group(1) + "\t")   # the marker as src.txt has it: "−" is not "–" (lessons.md)
            add_runs(p, m.group(2))
            continue
        p = doc.add_paragraph()
        add_runs(p, line)

    if new_page is not None and len(doc_body) - 1 > new_page:
        page_break_before(doc_body[new_page])
    apply_landscape(doc)
    # main body uses the same section setup; settings
    settings = doc.settings.element
    for cs in settings.iter(qn("w:compatSetting")):
        if cs.get(qn("w:name")) == "compatibilityMode":
            cs.set(qn("w:val"), "15")
    doc.core_properties.title = CFG["doc_title"]
    doc.core_properties.subject = CFG["doc_subject"]
    doc.core_properties.author = CFG["doc_author"]   # python-docx's template says "python-docx"
    doc.core_properties.last_modified_by = CFG["doc_author"]
    doc.save(OUT)


main()
