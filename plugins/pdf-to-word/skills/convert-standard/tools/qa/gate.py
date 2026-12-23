"""Phase gate: objective checks a coordinator (or the phase itself) runs before the next phase.

usage: venv/bin/python qa/gate.py <phase> [--pages A-B] [--part K] [--all]
phase: 0 (prepare), 1 (extraction), 2 (equations), 3 (tables), 4 (figures), 5 (build, automatic
checks, layout), 6 (every textdiff.py REVIEW line concluded in qa/review_conclusions.tsv),
7 (independent review). Phase 8 (filing) has no gate.
The ids of plugin 2.7 and earlier, 3a, 3b, 4a and 4b, are still read as 3, 4, 5 and 6, and
"5 --part K" as "7 --part K", with a note; the old 5 alone now means the build gate.
--pages A-B (phases 2, 3, 4, 6): check only what lies on source pages A to B, for one chunk
of a long document; the last chunk runs the gate without --pages.
In a lane folder (lane.json, scripts/lanes.py) phases 2-6 check the lane's part of the source
against the lane's output, with no --pages.
--part K (phase 7): check REVIEW_REPORT.part<K>.md, written by the reviewer of one page range.
Uses out.docx (phase 1), out_f.docx + out.pdf (phases 2-6), REVIEW_REPORT.md (phase 7).
Every line is CHECK <name>: PASS | FAIL | MANUAL | ACCEPTED <detail>; the last line is GATE <n>: PASS | FAIL.
A CHECK shows at most SHOW lines of detail; the full output is in qa/out/gate-<phase>.txt, and the
check scripts write theirs to qa/out/<check>.txt.  --all prints every detail line.
MANUAL items do not fail the gate but must be checked by eye and reported.
ACCEPTED = an exception listed with its reason in standard.json "gate_accept" (checked by eye before).
"""
import ast, json, os, re, subprocess, sys

# The gate prints Vietnamese and Greek: on Windows the console and pipes default to a legacy code
# page (cp1252), where print() stops with UnicodeEncodeError. Write UTF-8 whatever the console is.
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import stdcfg  # noqa: E402
from outfile import out_name  # noqa: E402

CFG = stdcfg.load()
PY = sys.executable
results = []
LOG = []          # every line, for qa/out/gate-<phase>.txt
SHOW = 6          # detail lines shown per CHECK without --all
VERBOSE = "--all" in sys.argv
OUTFILE = {"structure": None, "spacing": "spacing", "charset": "charset", "table numbers": "tabcmp",
           "textdiff REVIEW lines": "textdiff", "unjoined lines": "wraps", "spacing against the source": "wsdiff",
           "list markers": "listmarks", "paragraph breaks": "paras"}


def check(name, status, detail=""):
    results.append(status)
    head, *rest = (detail or "").split("\n")
    full = [f"CHECK {name}: {status} {head}".rstrip()] + rest
    LOG.extend(full)
    if VERBOSE or len(rest) <= SHOW:
        print("\n".join(full))
        return
    print("\n".join(full[:SHOW + 1]))
    src = OUTFILE.get(name)
    more = f"qa/out/{out_name('gate-' + phase)}.txt" + (f", qa/out/{out_name(src)}.txt" if src else "")
    print(f"  ... {len(rest) - SHOW} more lines in {more}")


def child(*args):
    """Run a Python tool and return (exit code, stdout + stderr). The child writes UTF-8 whatever
    the Windows code page is (PYTHONUTF8=1, as setup.sh sets it) and the parent reads UTF-8."""
    p = subprocess.run([PY, *args], cwd=ROOT, capture_output=True, encoding="utf-8", errors="replace",
                       env={**os.environ, "PYTHONUTF8": "1"})
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def run(*args):
    """Run a check script with --all (the gate parses its full output; it also writes qa/out/)."""
    return child(*args, "--all")


def path(name):
    return os.path.join(ROOT, name)


def need(name):
    if not os.path.exists(path(name)):
        check(f"file {name}", "FAIL", "missing")
        return False
    return True


# Cyrillic and Greek capitals that look like Latin ones, as source PDFs sometimes type them in
# equation labels: "(В.1)" with Cyrillic В (TCVN 10304:2025 p105). Only for reading the labels.
HOMOGLYPHS = str.maketrans("АВСЕНКМОРТХΑΒΕΗΙΚΜΝΟΡΤΧ", "ABCEHKMOPTXABEHIKMNOPTX")
COLNUM = re.compile(r"\(\d+\)")
# equation labels: (12), (12a), (5.1), (5.50b), (A.3), (B.3.2); chapter labels such as (5.1) are
# the usual form in TCVN 9386:2012 (only 60 of 241 labels counted when only (n) and (X.n) did)
EQLABEL = re.compile(r".*?\(((?:\d+|[A-Z]\.\d+)(?:\.\d+)*[a-z]?)\)")


LABEL = re.compile(r"\(((?:\d+|[A-Z]\.\d+)(?:\.\d+)*[a-z]?)\)")


def label_skips():
    """What eqnums leaves out, the same way on both sides, from src.txt:
    - figures: {page: [Rect]} of the `@FIG` keys' rectangles in ex/rects.json.  A label drawn
      inside a figure (a table printed as a picture band, before phase 3 types it) is text in
      src.pdf but part of an image in out.pdf; only the source side uses these;
    - grid: the labels written in `@GRID` cells ("(G.8)" in a table of formulas) and not also
      used by a display equation (`@EQ`, `@MATH`).  In out.pdf they sit in a Word table, which
      find_tables finds; in src.pdf a table drawn without ruled cells is missed.  Both sides
      leave them out.
    Returns (figures, grid labels, skipped labels seen), the last filled by eqnums."""
    import fitz
    src = open(path("ex/src.txt"), encoding="utf-8").read() if os.path.exists(path("ex/src.txt")) else ""
    rects = json.load(open(path("ex/rects.json"), encoding="utf-8")) if os.path.exists(path("ex/rects.json")) else {}
    nums = {}
    if os.path.exists(path("ex/eqs.txt")):
        for line in open(path("ex/eqs.txt"), encoding="utf-8"):
            f = [x.strip() for x in line.split("|", 2)]
            if len(f) == 3 and not line.lstrip().startswith("#"):
                nums[f[0]] = f[1].strip("()")
    figs, grid, display, in_grid = {}, set(), set(), False
    for line in src.splitlines():
        if line.startswith("@GRID"):
            in_grid = True
            continue
        if line.startswith("@ENDGRID"):
            in_grid = False
            continue
        if in_grid:
            grid |= set(LABEL.findall(line.translate(HOMOGLYPHS)))
            continue
        m = re.match(r"@FIG (\S+)", line)
        if m and m.group(1) in rects:
            pno, *r = rects[m.group(1)]
            figs.setdefault(int(pno), []).append(fitz.Rect(r))
        m = re.match(r"@EQ (\S+)", line)
        if m and nums.get(m.group(1)):
            display.add(nums[m.group(1)].translate(HOMOGLYPHS))
        m = re.match(r"@MATH(?:\[[^\]]*\])?\s+\(([^)]*)\)", line)
        if m:
            display.add(m.group(1).translate(HOMOGLYPHS))
    return figs, grid - display, []


def eqnums(pdf, first, looks=None, lane=False, skip=None, figures=False):
    """[(equation number, page)] of the numbers printed at the right edge of the text.
    Labels typed with look-alike letters are read as Latin; when `looks` is a list, it gets
    (label as printed, page) for each of them.  lane=True (src.pdf in a lane) reads only the
    lane's part of the pages.  skip = label_skips(): labels in @GRID cells are left out, and with
    figures=True (the source) labels inside @FIG rectangles too; each one left out is added to
    skip[2] as (label, page)."""
    import fitz
    out = []
    for i, p in enumerate(fitz.open(pdf)):
        if i + 1 < first or (lane and not stdcfg.lane_has_page(i + 1)):
            continue
        tabs = None  # table areas, found only on pages with a candidate
        lines = [l for b in p.get_text("dict")["blocks"] for l in b.get("lines", [])]
        text = lambda l: "".join(s["text"] for s in l["spans"]).replace(" ", "").strip()
        # column-number rows of tables: "(1) (2) ... (10)", each number on its own line
        colnums = [l["bbox"] for l in lines if COLNUM.fullmatch(text(l))]
        for l in lines:
            raw = text(l)
            t = raw.translate(HOMOGLYPHS)
            m = EQLABEL.fullmatch(t)
            if not (m and l["bbox"][0] > p.rect.width * 0.75):
                continue
            if lane and not stdcfg.in_lane(i + 1, l["bbox"][1]):
                continue
            x0, y0, x1, y1 = l["bbox"]
            if COLNUM.fullmatch(t) and any(b[0] < x0 and b[1] < y1 and b[3] > y0 for b in colnums):
                continue   # another "(n)" to its left on the same row: a table column number
            if tabs is None:
                tabs = [fitz.Rect(tb.bbox) for tb in p.find_tables().tables]
            # a "(400)" inside a table cell is cell content, not an equation number
            if any(r.contains(fitz.Rect(l["bbox"])) for r in tabs):
                continue
            if skip and (m.group(1) in skip[1] or (figures and any(
                    r.contains(fitz.Rect(l["bbox"]).tl) for r in skip[0].get(i + 1, ())))):
                skip[2].append((m.group(1), i + 1))
                continue
            if t != raw and looks is not None:
                looks.append((raw[raw.rindex("("):], i + 1))
            out.append((m.group(1), i + 1))
    return out


PAGES = None   # (first, last) source page from --pages


def in_pages(p):
    return PAGES is None or PAGES[0] <= p <= PAGES[1]


def key_page(key):
    """Source page of an extraction key such as p28_2 or p45t1 (None if it has none)."""
    m = re.match(r"p(\d+)[_t]", key)
    return int(m.group(1)) if m else None


LANE = stdcfg.lane()   # lane.json: this folder is a lane of scripts/lanes.py; every tool reads its part only


def where():
    if PAGES:
        return f" (source pages {PAGES[0]}-{PAGES[1]})"
    if LANE:
        return f" (lane {LANE['lane']}, source pages {LANE['pages'][0]}-{LANE['pages'][1]})"
    return ""


def gate_structure(docx):
    if not need(docx):
        return
    _, out = child("qa/structure.py", docx)
    accept = CFG.get("gate_accept", {}).get("structure", {})
    for kind in ("Clause numbers", "Captions"):
        m = re.search(kind + r": source (\d+), docx (\d+), differences (\d+)\n((?:  .*\n?)*)", out)
        if not m:
            check(f"structure {kind}", "FAIL", "no result: " + out.strip()[-300:])
            continue
        bad = []
        for l in m.group(4).splitlines():
            d = re.match(r"  \w+: source (\[.*?\]) \| docx (\[.*?\])", l)
            key = d and " -> ".join(", ".join(ast.literal_eval(x)) for x in d.groups())
            if key in accept:   # e.g. "1.1 -> 11.1"
                check(f"structure {kind} {key}", "ACCEPTED", accept[key])
            else:
                bad.append(l)
        # none in the source is a failed read, except in a lane, whose part may hold none
        ok = not bad and (m.group(1) != "0" or (LANE and m.group(2) == "0"))
        detail = f"source {m.group(1)}, docx {m.group(2)}, differences {len(bad)}"
        note = re.search(r"^note: (.*)$", out, re.M)
        if note and kind == "Clause numbers":   # no bold number in the source: read in any weight
            detail += f" ({note.group(1)})"
        if bad:
            detail += "\n" + "\n".join(bad)
        check(f"structure {kind}", "PASS" if ok else "FAIL", detail)


def gate_equations(manual=True):
    if not (need("out.pdf") and need("ex/eqs.txt") and need("ex/src.txt")):
        return
    looks = []
    skip = label_skips()
    a = [n for n, p in eqnums(path("src.pdf"), int(CFG["first_body_page"]), looks, lane=True, skip=skip,
                              figures=True) if in_pages(p)]
    skipped = sorted({f"{n} p{p}" for n, p in skip[2] if in_pages(p)})
    b = [n for n, _ in eqnums(path("out.pdf"), 1, skip=skip)]
    accept = CFG.get("gate_accept", {}).get("equation numbers", {})
    for n in sorted(set(a + b) & set(accept)):
        check(f"equation number {n}", "ACCEPTED", accept[n])
    a = [n for n in a if n not in accept]
    b = [n for n in b if n not in accept]
    if PAGES is None:
        ok = a == b
        detail = f"source {len(a)}, docx {len(b)}"
    else:   # this chunk's numbers appear in the docx, in order and together
        ok = not a or any(b[i:i + len(a)] == a for i in range(len(b) - len(a) + 1))
        detail = f"source {len(a)}{where()}, found in order in the docx: {'yes' if ok else 'no'}"
    if not ok:
        detail += f"; missing {[x for x in a if x not in b]}"
        if PAGES is None:
            detail += f", extra {[x for x in b if x not in a]}"
    if skipped:
        detail += f"; not counted (source labels inside a @FIG picture or written in @GRID cells): {', '.join(skipped)}"
    check("equation numbers", "PASS" if ok else "FAIL", detail)
    looks = [(t, p) for t, p in looks if in_pages(p)]
    if looks:
        check("equation labels with look-alike letters", "MANUAL",
              "the source types these labels with Cyrillic or Greek letters, read as Latin; the docx "
              "label is a normalization for part (b): " + ", ".join(f"{t} p{p}" for t, p in looks))
    keys = {l.split("|")[0].strip() for l in open(path("ex/eqs.txt"), encoding="utf-8") if l.strip()}
    used = re.findall(r"^@EQ (\S+)", open(path("ex/src.txt"), encoding="utf-8").read(), re.M)
    used = [k for k in used if key_page(k) is None or in_pages(key_page(k))]
    miss = [k for k in used if k not in keys]
    check("@EQ keys in eqs.txt", "PASS" if not miss else "FAIL", f"{len(used)} used" + (f"; missing {miss}" if miss else ""))
    if manual:
        check("equation images", "MANUAL", "run qa/eqsheet.py out.pdf and compare every qa/eq*.png" + where())


def gate_tables(manual=True):
    if not need("out_f.docx"):
        return
    rc, out = run("qa/tabcmp.py", "out_f.docx")
    lines = [l for l in out.splitlines() if l.startswith(("OK", "DIFF"))]
    if PAGES is not None:   # a table with no source page (src 0) cannot be placed: keep it
        pg = lambda l: [int(x) for x in re.findall(r"\d+", l.rpartition("| pages")[2])]
        lines = [l for l in lines if not pg(l) or any(in_pages(p) for p in pg(l))]
    accept = CFG.get("gate_accept", {}).get("table numbers", {})
    bad = [l for l in lines if l.startswith("DIFF") and not re.search(r"\bsrc 0\b", l) and l.split()[1] not in accept]
    for l in lines:
        if l.startswith("DIFF") and l.split()[1] in accept:
            check(f"table {l.split()[1]}", "ACCEPTED", accept[l.split()[1]])
    grid = [l.split()[1] for l in lines if re.search(r"\bsrc 0\b", l)]
    ok_n = sum(l.startswith("OK") for l in lines)
    check("table numbers", "PASS" if not bad and (lines or PAGES or LANE) else "FAIL",
          f"{ok_n} OK{where()}" + ("\n" + "\n".join(bad) if bad else ""))
    if not manual:
        return
    if grid:
        check("hand-typed tables (@GRID)", "MANUAL", "compare cell by cell: " + ", ".join(grid))
    warns = [l for l in out.splitlines() if l.startswith("WARN")]
    if PAGES is not None:
        warns = [l for l in warns if in_pages(int(re.search(r" p(\d+):", l).group(1)))]
    if warns:
        check("tables inside figure rects", "MANUAL", "not read by tabcmp.py:\n" + "\n".join(warns))
    check("tables by eye", "MANUAL", "tabcmp.py compares numbers only: in out.pdf every table keeps its values "
          "in line with their rows, fraction bars, bars over symbols and separate notes; empty cells of the "
          "source stay empty" + where())


TOKEN = r"""('(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")"""


def gate_figures(manual=True):
    """Every @FIG / {img} key has its picture in ex/img; the crops themselves are checked by eye."""
    if not need("ex/src.txt"):
        return
    s = open(path("ex/src.txt"), encoding="utf-8").read()
    keys = re.findall(r"^@FIG (\S+)", s, re.M) + re.findall(r"\{img (\S+)", s)
    keys = [k for k in keys if key_page(k) is None or in_pages(key_page(k))]
    miss = [k for k in keys if not os.path.exists(path(f"ex/img/{k}.png"))]
    check("figure images", "PASS" if not miss else "FAIL",
          f"{len(keys)} figures{where()}" + (f"; missing ex/img/ for {miss}" if miss else ""))
    if manual:
        check("figures", "MANUAL", "side by side with the source: no piece missing, nothing cropped short, "
              "sub-captions and legends in place" + where())


def gate_spacing(docx):
    rc, out = run("qa/spacing.py", docx)
    m = re.search(r"glued: (\d+)", out)
    if not m:
        check("spacing", "FAIL", out.strip()[-300:])
    else:
        accept = CFG.get("gate_accept", {}).get("spacing", {})
        bad = []
        for l in out.splitlines():
            t = re.match(TOKEN + r"\s+= ", l)
            if not t:
                continue
            tok = ast.literal_eval(t.group(1))
            if tok in accept:
                check(f"spacing {tok}", "ACCEPTED", accept[tok])
            else:
                bad.append(l)
        check("spacing", "PASS" if not bad else "FAIL",
              f"glued: {len(bad)}" + ("\n" + "\n".join(bad) if bad else ""))


def gate_charset(docx):
    """Letters of other scripts inside words, invisible and private-use characters (qa/charset.py)."""
    rc, out = run("qa/charset.py", docx)
    if not re.search(r"suspects: \d+", out):
        check("charset", "FAIL", out.strip()[-300:])
        return
    accept = CFG.get("gate_accept", {}).get("charset", {})
    bad = []
    for l in out.splitlines():
        t = re.match(TOKEN + r"\s+\[", l)
        if not t:
            continue
        tok = ast.literal_eval(t.group(1))
        if tok in accept:
            check(f"charset {tok!r}", "ACCEPTED", accept[tok])
        else:
            bad.append(l)
    check("charset", "PASS" if not bad else "FAIL",
          f"suspects: {len(bad)}" + ("\n" + "\n".join(bad) if bad else ""))


def gate_wraps():
    """Wrapped lines left unjoined in ex/src.txt (qa/wraps.py): textdiff.py cannot see them."""
    if not need("ex/src.txt"):
        return
    rc, out = run("qa/wraps.py", "ex/src.txt")
    m = re.search(r"unjoined: (\d+)", out)
    if not m:
        check("unjoined lines", "FAIL", out.strip()[-300:])
        return
    accept = CFG.get("gate_accept", {}).get("wraps", {})
    bad = []
    for l in out.splitlines():
        t = re.match(TOKEN + r"\s+L\d+", l)
        if not t:
            continue
        tok = ast.literal_eval(t.group(1))
        if tok in accept:
            check(f"unjoined line {tok!r}", "ACCEPTED", accept[tok])
        else:
            bad.append(l)
    check("unjoined lines", "PASS" if not bad else "FAIL",
          f"unjoined: {len(bad)}" + ("\n" + "\n".join(bad) if bad else ""))


def gate_listmarks(docx):
    """Each list item of ex/src.txt keeps its marker in the docx (qa/listmarks.py)."""
    if not need("ex/src.txt"):
        return
    rc, out = run("qa/listmarks.py", docx)
    m = re.search(r"differences: (\d+)", out)
    if not m:
        check("list markers", "FAIL", out.strip()[-300:])
        return
    bad = [l for l in out.splitlines() if l.startswith("L")]
    items = re.search(r"items: (.*)", out)
    check("list markers", "PASS" if not bad else "FAIL",
          f"differences: {len(bad)}, items {items.group(1) if items else '?'}" + ("\n" + "\n".join(bad) if bad else ""))


def gate_tenpower():
    """The text layer's "2 $10⋅^{−6}$" (for "2⋅10^{−6}") left in ex/src.txt or ex/tables.json: extract.py
    and clean.py repair it, but a work folder made before, a @GRID cell and a hand edit keep it."""
    from subfix import OLD_10N
    bad = []
    if os.path.exists(path("ex/src.txt")):
        for n, line in enumerate(open(path("ex/src.txt"), encoding="utf-8"), 1):
            bad += [f"src.txt L{n}: {m.group(0)!r}" for m in OLD_10N.finditer(line)]
    if os.path.exists(path("ex/tables.json")):
        def walk(x, key):   # every paragraph text "t" of every cell, as sweep.py reads them
            if isinstance(x, dict):
                for k, v in x.items():
                    if k == "t" and isinstance(v, str):
                        bad.extend(f"tables.json {key}: {m.group(0)!r}" for m in OLD_10N.finditer(v))
                    else:
                        walk(v, key)
            elif isinstance(x, list):
                for v in x:
                    walk(v, key)
        for key, tj in json.load(open(path("ex/tables.json"), encoding="utf-8")).items():
            walk(tj, key)
    check("exponent 10^n order", "PASS" if not bad else "FAIL",
          f"left: {len(bad)}" + ("; repair with scripts/sweep.py (see phase 5)\n" + "\n".join(bad) if bad else ""))


def gate_wsdiff():
    """Spaces the build added or lost against the visible spaces of the source (qa/wsdiff.py)."""
    if not need("out.pdf"):
        return
    rc, out = run("qa/wsdiff.py", "out.pdf")
    m = re.search(r"spacing places: (\d+) \(accepted (\d+)\)", out)
    if not m:
        check("spacing against the source", "FAIL", "no result: " + out.strip()[-300:])
        return
    lines = [l for l in out.splitlines() if l.startswith("SPACE")]
    if PAGES is not None:
        lines = [l for l in lines if in_pages(int(re.match(r"SPACE p(\d+)", l).group(1)))]
    if m.group(2) != "0":
        check("spacing against the source (accepted)", "ACCEPTED", f"{m.group(2)} places under gate_accept \"spacing source\"")
    check("spacing against the source", "PASS" if not lines else "FAIL",
          f"{len(lines)} places{where()} where only the spaces differ from the source page (a space the "
          "build added or lost, a tab inside a symbol): fix them (`no_space`, src.txt) or, checked on "
          "the page, list the [key] under gate_accept \"spacing source\"" + ("\n" + "\n".join(lines) if lines else ""))


def gate_paras():
    """Source paragraphs split in two or joined in the docx (qa/paras.py): textdiff.py cannot see them."""
    if not (need("out_f.docx") and need("ex/src.txt")):
        return
    rc, out = run("qa/paras.py", "out_f.docx")
    m = re.search(r"paragraph places: (\d+) \(accepted (\d+)\)(.*)", out)
    if not m:
        check("paragraph breaks", "FAIL", "no result: " + out.strip()[-300:])
        return
    lines = [l for l in out.splitlines() if l.startswith("PARA")]
    if PAGES is not None:
        lines = [l for l in lines if in_pages(int(re.match(r"PARA p(\d+)", l).group(1)))]
    if m.group(2) != "0":
        check("paragraph breaks (accepted)", "ACCEPTED", f"{m.group(2)} places under gate_accept \"paragraphs\"")
    check("paragraph breaks", "PASS" if not lines else "FAIL",
          f"{len(lines)} places{where()} where the docx splits a source paragraph (SPLIT) or joins two "
          "(JOINED): fix src.txt or, checked on the page, list the [key] under gate_accept \"paragraphs\""
          f"{m.group(3)}" + ("\n" + "\n".join(lines) if lines else ""))


CONCLUSIONS = "qa/review_conclusions.tsv"
VERDICTS = ("noise", "fixed", "deviation", "normalization")


def read_conclusions():
    """{id: (page, verdict, note)} from qa/review_conclusions.tsv, and the malformed rows.
    Row: id <tab> page <tab> verdict <tab> note; '#' lines and the 'id' header are skipped."""
    rows, bad = {}, []
    if not os.path.exists(path(CONCLUSIONS)):
        return rows, bad
    for n, line in enumerate(open(path(CONCLUSIONS), encoding="utf-8"), 1):
        if not line.strip() or line.startswith(("#", "id\t")):
            continue
        f = [x.strip() for x in line.rstrip("\n").split("\t", 3)]
        if (len(f) < 4 or not re.fullmatch(r"r[0-9a-f]{6}", f[0]) or f[2] not in VERDICTS
                or len(f[3]) < 3):
            bad.append(f"line {n}: {line.strip()[:120]}")
            continue
        rows[f[0]] = tuple(f[1:])
    return rows, bad


def gate_review_lines():
    """Phase 6: every REVIEW line of textdiff.py has a row in qa/review_conclusions.tsv
    (or, in a work folder from before 2.6.0, its id in HANDOFF.md)."""
    if not need("out_f.docx"):
        return
    rc, out = run("qa/textdiff.py", "out_f.docx")
    lines = [l for l in out.splitlines() if l.startswith("REVIEW")]
    if not re.search(r"groups \d+", out):
        check("textdiff REVIEW lines", "FAIL", out.strip()[-300:])
        return
    if PAGES is not None:
        lines = [l for l in lines if in_pages(int(re.match(r"REVIEW p(\d+)", l).group(1)))]
    rows, bad = read_conclusions()
    done = set(rows)
    if os.path.exists(path("HANDOFF.md")):   # conclusions written before 2.6.0
        done |= set(re.findall(r"\br[0-9a-f]{6}\b", open(path("HANDOFF.md"), encoding="utf-8").read()))
    ids = lambda l: re.findall(r"\[(r[0-9a-f]{6})\]$", l)
    open_ = [l for l in lines if not set(ids(l)) & done]
    m = re.search(r"groups .*", out)
    kinds = {}
    for l in lines:
        for i in ids(l):
            if i in rows:
                kinds[rows[i][1]] = kinds.get(rows[i][1], 0) + 1
    detail = (f"{len(lines)} lines{where()} ({m.group(0)}), {len(lines) - len(open_)} concluded"
              + (" (" + ", ".join(f"{k} {v}" for k, v in sorted(kinds.items())) + ")" if kinds else ""))
    if open_:
        detail += f"; {len(open_)} without a row in {CONCLUSIONS}:\n" + "\n".join(open_)
    check("textdiff REVIEW lines", "PASS" if not open_ else "FAIL", detail)
    if bad:
        check("review_conclusions.tsv rows", "FAIL",
              f"{len(bad)} rows not `id<TAB>page<TAB>{'|'.join(VERDICTS)}<TAB>reason`:\n" + "\n".join(bad))
    if kinds.get("deviation"):
        check("REVIEW deviations", "MANUAL", f"{kinds['deviation']} real differences not fixed: each must be in HANDOFF.md part (a)")


def gate_page_geometry():
    """page_offset, header_y, footer_y in standard.json must match the page numbers and running header of src.pdf."""
    import fitz
    doc = fitz.open(path("src.pdf"))
    off, hy, fy = int(CFG["page_offset"]), float(CFG["header_y"]), float(CFG["footer_y"])
    offs, num_y0, head_y1, lone, n_pages = {}, [], [], [], 0
    for i in range(int(CFG["first_body_page"]) - 1, doc.page_count):
        p = doc[i]
        if p.rect.width > p.rect.height:
            continue  # header_y/footer_y are portrait coordinates; landscape pages are not filtered by them
        n_pages += 1
        # the running header is the topmost line with the code; the title block of the first body
        # page ("TIÊU CHUẨN QUỐC GIA" + code, under the header or alone) is not part of it
        head = None
        foot = None  # the page number is the lowest number-only line at the page foot
        for b in p.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                t = "".join(s["text"] for s in l["spans"]).strip()
                y0, y1 = l["bbox"][1], l["bbox"][3]
                if re.fullmatch(r"\d{1,4}", t) and y0 > p.rect.height * 0.85:
                    if foot is None or y0 > foot[1]:
                        foot = (int(t), y0)
                elif CFG["code"] in t and y1 < p.rect.height * 0.12:
                    if head is None or y0 < head[0]:
                        head = (y0, y1)
        if head and i + 1 > int(CFG["first_body_page"]):
            head_y1.append(head[1])
        if foot:
            offs[foot[0] - (i + 1)] = offs.get(foot[0] - (i + 1), 0) + 1
            num_y0.append((foot[0] - (i + 1), foot[1]))
            lone.append(f"p{i + 1} {foot[0]!r}")
    best = max(offs, key=offs.get) if offs else None
    # printed page numbers follow the pages: one offset on most pages. A few number-only lines
    # low on the page with scattered offsets are an exponent or a table cell (TCVN 9386:2012 has
    # no printed page numbers; 2 of 230 pages had such a line), not page numbers.
    if best is None or offs[best] < max(3, n_pages // 2):
        found = f" (number-only lines at the foot, not page numbers: {', '.join(lone[:6])})" if lone else ""
        check("page_offset", "MANUAL", "no consistent page numbers at the page foot: check printed numbers "
              "by eye; with none printed, page_offset and footer_y only set the margins" + found)
    else:
        check("page_offset", "PASS" if best == off else "FAIL",
              f"standard.json {off}, page numbers say {best} ({offs[best]} of {sum(offs.values())} pages)")
        ys = [y for o, y in num_y0 if o == best]  # only feet that are real page numbers
        check("footer_y", "PASS" if min(ys) > fy else "FAIL",
              f"standard.json {fy}, page numbers start at y {min(ys):.1f}")
    if head_y1:
        check("header_y", "PASS" if max(head_y1) < hy else "FAIL",
              f"standard.json {hy}, running header ends at y {max(head_y1):.1f}")
    else:
        check("header_y", "MANUAL", f"no running header with {CFG['code']!r} found: check by eye")
    gate_margins(doc, best if best is not None else off)


MARGIN_TOL = 6.0   # pt between the margins in standard.json and the measured text block


def gate_margins(doc, off):
    """margin_left, margin_right, mirror_margins in standard.json must match the text block of
    src.pdf, which extract.py reads paragraphs and indents against (TCVN 1651-1:2018 has an 85 pt
    margin: every paragraph came out indented with the 56.7 pt default)."""
    from collections import Counter
    import statistics
    side = {1: ([], []), 0: ([], [])}   # printed parity -> (left margins, right margins)
    for i in range(int(CFG["first_body_page"]) - 1, doc.page_count):
        p = doc[i]
        if p.rect.width > p.rect.height:
            continue
        ls = [l["bbox"] for b in p.get_text("dict")["blocks"] for l in b.get("lines", [])
              if "".join(s["text"] for s in l["spans"]).strip()
              and not stdcfg.in_header_footer(CFG, p, l["bbox"], "".join(s["text"] for s in l["spans"]), i + 1)]
        x0 = Counter(round(b[0]) for b in ls)
        if not x0 or x0.most_common(1)[0][1] < 3:
            continue
        # the leftmost start that 3 lines share: the margin extract.py reads indents against
        # (TCVN 4453:1995 sets clause numbers at 93 pt and most text at 138 pt)
        left = next(x for x in sorted(x0) if sum(n for y, n in x0.items() if abs(y - x) <= 1.5) >= 3)
        far = max(b[2] for b in ls)
        # the right edge: near the longest lines (justified lines all end there; ragged ones near it)
        ends = sorted(b[2] for b in ls if b[2] > left + 0.6 * (far - left))
        lefts, rights = side[(i + 1 + off) % 2]
        lefts.append(left)
        if len(ends) >= 3:
            rights.append(round(p.rect.width - ends[int(0.9 * (len(ends) - 1))], 1))
    odd_l, odd_r = side[1]
    even_l, even_r = side[0]
    if len(odd_l) + len(even_l) < 2:
        check("text margins", "MANUAL", "too few body pages with text to measure the margins: check margin_left, "
              "margin_right and mirror_margins by eye")
        return
    med = lambda v: round(statistics.median(v), 1) if v else None
    o_l, o_r, e_l, e_r = med(odd_l), med(odd_r), med(even_l), med(even_r)
    ml, mr, mirror = float(CFG["margin_left"]), float(CFG["margin_right"]), bool(CFG["mirror_margins"])
    want = {"odd left": ml, "odd right": mr, "even left": mr if mirror else ml, "even right": ml if mirror else mr}
    got = {"odd left": o_l, "odd right": o_r, "even left": e_l, "even right": e_r}
    bad = [f"{k} {want[k]:g} (measured {got[k]:g})" for k in want if got[k] is not None and abs(got[k] - want[k]) > MARGIN_TOL]
    # the values to set: from the odd pages, or the even ones when the odd have none
    s_l, s_r = (o_l, o_r) if o_l is not None else (e_r, e_l)
    s_mirror = o_l is not None and e_l is not None and abs(o_l - e_l) > MARGIN_TOL
    say = (f"measured: margin_left {s_l}, margin_right {s_r if s_r is not None else '?'}, "
           f"mirror_margins {str(s_mirror).lower()}")
    check("text margins", "FAIL" if bad else "PASS",
          (f"standard.json differs: {'; '.join(bad)}; " if bad else "") + say)


def stale():
    newest = max((os.path.getmtime(path(f)) for f in ("ex/src.txt", "ex/eqs.txt", "standard.json") if os.path.exists(path(f))), default=0)
    for f in ("out_f.docx", "out.pdf"):
        if os.path.exists(path(f)) and os.path.getmtime(path(f)) < newest:
            check(f"{f} up to date", "FAIL", "older than ex/ or standard.json: rebuild and finalize")


def gate_report(name):
    if need(name):
        s = open(path(name), encoding="utf-8").read()
        heads = [h for h in ("## (a)", "## (b)", "## (c)") if h not in s]
        check("report sections", "PASS" if not heads else "FAIL", ("missing " + ", ".join(heads)) if heads else "")
        part = re.split(r"^## ", s, flags=re.M)
        a = next((p for p in part if p.startswith("(a)")), "")
        rows = [l for l in a.splitlines() if re.match(r"\|\s*\d+\s*\|", l)]
        check("(a) content deviations", "PASS" if not rows else "FAIL", f"{len(rows)} rows")


args = sys.argv[1:]
phase = args[0] if args else ""
opt = lambda k: args[args.index(k) + 1] if k in args and args.index(k) + 1 < len(args) else None
OLD_IDS = {"3a": "3", "3b": "4", "4a": "5", "4b": "6"}   # phase ids of plugin 2.7 and earlier
if phase in OLD_IDS or (phase == "5" and opt("--part")):
    new = OLD_IDS.get(phase, "7")
    print(f"note: phase {phase} is now phase {new} (phases are numbered 0-8 now); "
          f"run qa/gate.py {new}", file=sys.stderr)
    phase = new
if LANE and phase not in ("2", "3", "4", "5", "6"):
    sys.exit(f"this folder is lane {LANE['lane']}: phases 2-6 run in a lane; run phase {phase} in the work folder "
             "(scripts/lanes.py join first)")
if opt("--pages"):
    m = re.fullmatch(r"(\d+)-(\d+)", opt("--pages"))
    if not m or phase not in ("2", "3", "4", "6"):
        sys.exit("--pages A-B is for phases 2, 3, 4, 6")
    PAGES = (int(m.group(1)), int(m.group(2)))
if phase == "0":
    need("src.pdf")
    placeholders = [k for k in ("code", "file_stem", "cover_title", "cover_place_year")
                    if not CFG.get(k) or "xxxx" in str(CFG.get(k)) or "yyyy" in str(CFG.get(k))]
    check("standard.json filled", "PASS" if not placeholders else "FAIL", ", ".join(placeholders))
    check("foreword", "PASS" if CFG["foreword"] else "MANUAL", f"{len(CFG['foreword'])} paragraphs (copied verbatim?)")
    # foreword paragraphs take src.txt markup: a lone "*" would set the rest of the paragraph italic
    odd = [n + 1 for n, t in enumerate(CFG["foreword"]) if re.sub(r"\\\*|\*\*", "", t).count("*") % 2]
    if odd:
        check("foreword asterisks", "FAIL", f"paragraphs {odd}: a literal * is written \\* (markup as in src.txt)")
    try:
        import fitz, docx, latex2mathml, lxml  # noqa: F401
        check("python packages", "PASS")
    except ImportError as e:
        check("python packages", "FAIL", str(e))
    import wordpath  # noqa: E402
    word_missing = wordpath.missing()
    check("Microsoft Word", "FAIL" if word_missing else "PASS", word_missing)
    if os.path.exists(path("src.pdf")):
        gate_page_geometry()
elif phase == "1":
    gate_structure("out.docx")
    gate_wraps()
    if os.path.exists(path("out.docx")):   # lost spaces and look-alike letters, before phases 2-5 build on them
        gate_spacing("out.docx")
        gate_charset("out.docx")
elif phase == "2":
    stale(); gate_structure("out_f.docx"); gate_equations()
elif phase == "3":
    stale(); gate_structure("out_f.docx"); gate_equations(manual=False); gate_tables()
elif phase == "4":
    stale(); gate_structure("out_f.docx"); gate_equations(manual=False); gate_tables(manual=False); gate_figures()
elif phase == "5":
    stale()
    gate_structure("out_f.docx"); gate_equations(); gate_tables(); gate_figures(manual=False)
    if need("out_f.docx"):
        gate_spacing("out_f.docx"); gate_charset("out_f.docx"); gate_listmarks("out_f.docx")
    gate_tenpower()
    gate_wraps(); gate_wsdiff(); gate_paras()
    check("layout", "MANUAL", "side-by-side pages: borders, equation numbers, figures, blank pages")
elif phase == "6":
    stale(); gate_review_lines(); gate_wsdiff(); gate_paras()
elif phase == "7":
    k = opt("--part")
    gate_report(f"REVIEW_REPORT.part{k}.md" if k else "REVIEW_REPORT.md")
else:
    sys.exit("phase must be 0, 1, 2, 3, 4, 5, 6 or 7")
verdict = f"GATE {phase}: {'FAIL' if 'FAIL' in results else 'PASS'}"
os.makedirs(path("qa/out"), exist_ok=True)
with open(path(f"qa/out/{out_name('gate-' + phase)}.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(LOG + [verdict]) + "\n")
print(verdict)
