"""draft.md -> src.txt : headings, cross-page joins, subscript fixes."""
import re, sys

lines = open(sys.argv[1], encoding="utf-8").read().split("\n")
out = []
page = 0
first_on_page = False
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import stdcfg
CFG = stdcfg.load()
SKIP_PAGES = set(CFG["skip_pages"])


def fix_subs(t):
    # merge consecutive sub/sup groups: X_{k i}_{,} -> X_{k,i};  ψ_{L}_{,1} -> ψ_{L,1}
    def merge(m):
        a, b = m.group(1), m.group(2)
        if b.replace(" ", "") and set(b.replace(" ", "")) <= {","}:
            parts = a.split()
            if len(parts) >= 2:
                return "_{" + ",".join(parts) + "}"
            return "_{" + a + b.strip() + "}"
        return "_{" + a + b + "}"
    prev = None
    while prev != t:
        prev = t
        t = re.sub(r"_\{([^{}]*)\}_\{([^{}]*)\}", merge, t)
    # The text layer gives "2⋅10^{−6}" as "2", then "10⋅" and the exponent: "2 $10⋅^{−6}$". Put the
    # dot back between the 2 and the 10 so that src.txt shows what the page prints, where it can be
    # checked (sweep.py does the same on a work folder made before this rule moved here).
    t = re.sub(r"(\d+(?:,\d+)?) \$10⋅\^\{([^{}]*)\}\$", r"$\1⋅10^{\2}$", t)
    return t


def space_math(t):
    # ensure a space after closing $ when followed by a letter, and before opening $ when preceded by a letter
    parts = t.split("$")
    if len(parts) % 2 == 0:
        return t
    s = parts[0]
    for i in range(1, len(parts), 2):
        m, after = parts[i], parts[i + 1]
        if s and re.search(r"[\wÀ-ỹ,;:)]$", s):
            s += " "
        s += "$" + m + "$"
        if after and re.match(r"[\wÀ-ỹ(]", after):
            after = " " + after
        s += after
    return s


for raw in lines:
    m = re.match(r"%% ---- page (\d+)", raw)
    if m:
        page = int(m.group(1))
        first_on_page = True
        continue
    if not raw.strip() or page in SKIP_PAGES:
        continue
    if raw.startswith("@P["):
        m = re.match(r"@P\[([\d.]+),(-?\d+)\] (.*)", raw)
        size, x0, t = float(m.group(1)), int(m.group(2)), m.group(3)
        t = space_math(fix_subs(t))
        t = t.replace("**", "\x01")
        # bold heading?
        hb = re.fullmatch(r"\x01(\d+(?:\.\d+)*)\s+(.*?)\x01", t.replace("\x01 \x01", " "))
        if size >= 11.9 and hb and "\x01" not in hb.group(2):
            num = hb.group(1)
            lvl = num.count(".") + 1
            out.append("#" * lvl + f" {num} {hb.group(2)}")
            first_on_page = False
            continue
        if re.fullmatch(r"\x01Phụ lục [A-Z]\x01", t):
            out.append("#A " + t.strip("\x01"))
            first_on_page = False
            continue
        t = t.replace("\x01", "**")
        # cross-page continuation
        if first_on_page and out and re.match(r"[a-zà-ỹđ$(]", t) and not out[-1].startswith(("@", "#")) \
                and not re.search(r"[.:;]\s*$", out[-1]):
            out[-1] = out[-1] + " " + t
            first_on_page = False
            continue
        first_on_page = False
        prefix = ""
        if size < 10:
            prefix = "NOTE "
        elif t.startswith(("**Bảng", "**Hình")):
            prefix = "CAP "
        elif x0 > 60:
            prefix = "@C "
        elif x0 >= 15:
            prefix = "> "
        out.append(prefix + t)
    else:
        first_on_page = False
        out.append(raw)

open(sys.argv[2], "w", encoding="utf-8").write("\n".join(out) + "\n")
