"""Lanes: work on page-range parts of a long standard at the same time, each in its own folder.

usage: lanes.py split --cut "<src.txt line start>@<page>[:<y>]" [--cut ...]
       lanes.py status
       lanes.py join [--force]
       lanes.py clear

Phases 2, 3, 4 and 6 all edit ex/src.txt and the other files of ex/, so on one work folder they
run one agent after another.  `split` cuts the work folder into lanes, lanes/1, lanes/2, ...,
each a small work folder of its own with the part of the data that belongs to its pages:

  lanes/<k>/ex/src.txt      the src.txt lines from its cut to the next cut
  lanes/<k>/ex/eqs.txt      the equations its src.txt uses (or, unused, whose key page is its own)
  lanes/<k>/ex/tables.json  the tables its src.txt uses (or whose key page is its own)
  lanes/<k>/ex/rects.json   a copy of the whole file (the checks read figure areas from it)
  lanes/<k>/ex/img          the work folder's ex/img (keys carry their page, so lanes never clash)
  lanes/<k>/ex/<other>      a copy of every other file of the work folder's ex/ (draft.md,
                            prose_bands.txt and other phase notes), for reading; join does not
                            bring these back
  lanes/<k>/standard.json   a copy
  lanes/<k>/HANDOFF.md      the lane's own notes: (a), (b), (c), lessons, continue here
  lanes/<k>/qa/             the check scripts, its own qa/out/ and review_conclusions.tsv
  lanes/<k>/scripts/        the scripts; src.pdf and venv point to the work folder's
  lanes/<k>/lane.json       {"lane", "start": [page, y], "end": [page, y] | null, "pages": [A, B]}

An agent works in its lane exactly as in a work folder (build, finalize, gates); every check
reads only the lane's part of src.pdf (scripts/stdcfg.py in_lane), so the lane's gates compare
the lane's out.pdf with its own pages.  Lanes run in parallel: no two lanes share a file they
write.  `finalize.sh` takes a lock, so Word converts one document at a time.

A cut is the start of the src.txt line that opens a lane (a clause or appendix heading, e.g.
"# 5." or "#A Phụ lục B") and the source page it is printed on; the script finds its height on
the page (give ":<y>" in pt when it cannot).  Lane 1 starts at the first body page.

`join` puts the lanes back together in the work folder: src.txt, eqs.txt and tables.json from the
lanes in order; rects.json and standard.json key by key from what each lane changed against the
copy it started from (a key two lanes changed differently is a conflict and nothing is written);
the lanes' review conclusions added to qa/review_conclusions.tsv; each lane's extra equation
rectangles (qa/out/eq-rects*.json, for eqsheet.py) copied to the work folder's qa/out/, so the
equation sheets of the whole document still find them after `clear`; each lane's HANDOFF.md notes
under "## Lane notes" in HANDOFF.md.  The work folder's ex/ files must not have changed since
the split (--force joins anyway, overwriting them).  Then build, finalize and run the gates of the
whole document as usual.  `clear` removes lanes/ after a join.
"""
import argparse
import glob
import json
import os
import re
import shutil
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import stdcfg  # noqa: E402

LANES = os.path.join(ROOT, "lanes")
BASE = os.path.join(LANES, ".base")
DATA = ("ex/src.txt", "ex/eqs.txt", "ex/tables.json", "ex/rects.json", "standard.json")
LANE_EX = {os.path.basename(f) for f in DATA if f.startswith("ex/")}   # ex/ files split or copied by name
KEY = re.compile(r"\b[pm]\d+(?:_\d+|t\d+)\w*")   # extraction keys: p28_2, p45t1, m37_1


def p(*a):
    return os.path.join(ROOT, *a)


def read(path, default=""):
    return open(path, encoding="utf-8").read() if os.path.exists(path) else default


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def link(target, path):
    """Symlink path -> target (relative to the folder of path).  Windows without the symlink privilege
    (no Developer Mode): a directory junction for a folder, a hard link (else a copy) for a file."""
    full = os.path.normpath(os.path.join(os.path.dirname(path), target))
    if os.name == "nt":   # Windows rejects "/" in a link target
        target, path = os.path.normpath(target), os.path.abspath(path)
    try:
        os.symlink(target, path, target_is_directory=os.path.isdir(full))
        return
    except OSError:
        if os.name != "nt":
            raise
    if os.path.isdir(full):
        import _winapi
        _winapi.CreateJunction(os.path.abspath(full), path)
        return
    try:
        os.link(full, path)
    except OSError:
        shutil.copy2(full, path)


def key_page(key):
    m = re.match(r"[pm](\d+)", key)
    return int(m.group(1)) if m else None


def plain(line):
    """Printed text of a src.txt line: no directive, heading marks, markup or math."""
    t = re.sub(r"^(#+[A-Z]?|CAP|NOTE|@C|@T|>+)\s+", "", line)
    t = re.sub(r"\$[^$]*\$", " ", t).replace("**", "").replace("*", "")
    return " ".join(t.split())


def find_y(pno, text):
    """Top of the first line of page pno that starts with the first words of text, or None."""
    import fitz
    page = fitz.open(p("src.pdf"))[pno - 1]
    words = text.split()
    for n in (len(words), 4, 3, 2):
        probe = " ".join(words[:n])
        if probe:
            hits = page.search_for(probe)
            if hits:
                return round(min(h.y0 for h in hits) - 1, 1)
    return None


# ------------------------------------------------------------------ split

def parse_cut(spec):
    m = re.fullmatch(r"(.+)@(\d+)(?::([\d.]+))?", spec)
    if not m:
        sys.exit(f"lanes.py: a cut is \"<line start>@<page>[:<y>]\", got {spec!r}")
    return m.group(1), int(m.group(2)), float(m.group(3)) if m.group(3) else None


def split(cuts):
    if os.path.exists(LANES):
        sys.exit("lanes.py: lanes/ exists already: join and clear it first (lanes.py status)")
    for f in DATA:
        if f != "ex/eqs.txt" and not os.path.exists(p(f)):
            sys.exit(f"lanes.py: {f} not found")
    cfg = stdcfg.load()
    src = read(p("ex/src.txt")).split("\n")
    starts, bounds = [0], [[int(cfg["first_body_page"]), 0.0]]
    for spec in cuts:
        prefix, pno, y = parse_cut(spec)
        i = next((i for i in range(starts[-1] + 1, len(src)) if src[i].startswith(prefix)), None)
        if i is None:
            sys.exit(f"lanes.py: no src.txt line after line {starts[-1] + 1} starts with {prefix!r}")
        if y is None:
            y = find_y(pno, plain(src[i]))
            if y is None:
                sys.exit(f"lanes.py: {plain(src[i])[:40]!r} not found on page {pno}: give \"{prefix}@{pno}:<y>\"")
        if [pno, y] <= bounds[-1]:
            sys.exit(f"lanes.py: cut {spec!r} is not after the previous one")
        starts.append(i)
        bounds.append([pno, y])
    n = len(starts)
    ends = starts[1:] + [len(src)]
    last_page = None
    try:
        import fitz
        last_page = fitz.open(p("src.pdf")).page_count
    except Exception:
        pass
    lane_pages = [(bounds[k][0], bounds[k + 1][0] if k + 1 < n else last_page) for k in range(n)]

    def lane_of_page(pg):
        return max(k for k in range(n) if pg >= bounds[k][0]) if pg is not None and pg >= bounds[0][0] else None

    texts = ["\n".join(src[starts[k]:ends[k]]) for k in range(n)]
    used = [set(KEY.findall(t)) for t in texts]

    def owner(key):
        for k in range(n):
            if key in used[k]:
                return k
        return lane_of_page(key_page(key))

    # equations: lines `key | number | LaTeX`; other lines stay in the work folder's header
    eq_lines = [[] for _ in range(n)]
    eq_rest = []
    for line in read(p("ex/eqs.txt")).splitlines():
        key = line.split("|")[0].strip() if "|" in line and not line.lstrip().startswith("#") else None
        k = owner(key) if key else None
        (eq_lines[k] if k is not None else eq_rest).append(line)
    tables = json.load(open(p("ex/tables.json"), encoding="utf-8"))
    tab = [{} for _ in range(n)]
    tab_rest = {}
    for key, t in tables.items():
        k = owner(key)
        (tab[k] if k is not None else tab_rest)[key] = t
    # base copies: what join compares the lanes with
    os.makedirs(BASE)
    for f in DATA:
        if os.path.exists(p(f)):
            shutil.copy2(p(f), os.path.join(BASE, os.path.basename(f)))
    json.dump({"eqs_rest": eq_rest, "tables_rest": tab_rest, "lanes": n, "split": time.time()},
              open(os.path.join(BASE, "split.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    conclusions = read(p("qa/review_conclusions.tsv")).splitlines()
    for k in range(n):
        d = os.path.join(LANES, str(k + 1))
        os.makedirs(os.path.join(d, "ex"))
        write(os.path.join(d, "ex/src.txt"), texts[k])
        write(os.path.join(d, "ex/eqs.txt"), "\n".join(eq_lines[k]) + ("\n" if eq_lines[k] else ""))
        json.dump(tab[k], open(os.path.join(d, "ex/tables.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        shutil.copy2(p("ex/rects.json"), os.path.join(d, "ex/rects.json"))
        shutil.copy2(p("standard.json"), os.path.join(d, "standard.json"))
        link("../../../ex/img", os.path.join(d, "ex/img"))
        for f in sorted(os.listdir(p("ex"))):   # phase notes such as prose_bands.txt, draft.md
            if f not in LANE_EX and os.path.isfile(p("ex", f)):
                shutil.copy2(p("ex", f), os.path.join(d, "ex", f))
        for f in ("src.pdf", "venv"):
            if os.path.exists(p(f)):
                link(f"../../{f}", os.path.join(d, f))
        shutil.copytree(p("scripts"), os.path.join(d, "scripts"), ignore=shutil.ignore_patterns("__pycache__"))
        os.makedirs(os.path.join(d, "qa/out"))
        for f in os.listdir(p("qa")):
            if f.endswith(".py"):
                shutil.copy2(p("qa", f), os.path.join(d, "qa", f))
        a, b = lane_pages[k]
        rows = [r for r in conclusions if r.startswith(("#", "id\t")) or in_range(r, a, b)]
        if rows:
            write(os.path.join(d, "qa/review_conclusions.tsv"), "\n".join(rows) + "\n")
        lane = {"lane": k + 1, "start": bounds[k], "end": bounds[k + 1] if k + 1 < n else None,
                "pages": [a, b], "cut": src[starts[k]][:60]}
        json.dump(lane, open(os.path.join(d, "lane.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        write(os.path.join(d, "HANDOFF.md"), LANE_HANDOFF.format(k=k + 1, code=cfg["code"], a=a, b=b or "end",
                                                                  cut=src[starts[k]][:60]))
        print(f"lane {k + 1}: pages {a}-{b or 'end'}, from {src[starts[k]][:40]!r}: {ends[k] - starts[k]} src.txt "
              f"lines, {len(eq_lines[k])} equations, {len(tab[k])} tables")


def in_range(row, a, b):
    f = row.split("\t")
    return len(f) > 1 and f[1].isdigit() and a <= int(f[1]) <= (b or 10 ** 6)


LANE_HANDOFF = """# Lane {k} of {code}: source pages {a}–{b}

This folder is one lane of the work folder two levels up (`lanes.py`): it holds the part of the
document from the src.txt line `{cut}` on. Work here exactly as in a work folder; write the
notes of this lane below. `lanes.py join` copies them into the work folder's HANDOFF.md.

## Status

| Phase | Status | Date |
|---|---|---|

## Continue here

## (a) Content deviations from the source

## (b) Deliberate normalizations awaiting the user's approval

## (c) Suspected errors in the source (noted only)

## Lessons for the plugin
"""


# ------------------------------------------------------------------ join

def merge3(base, lanes, where, conflicts):
    """Key-by-key merge of JSON values: what each lane changed against base wins; two lanes that
    changed one key differently are a conflict."""
    present = [x for x in lanes if x is not MISSING]
    if base is MISSING and present and all(isinstance(x, dict) for x in present):
        # a dict some lanes added: the lanes without it left it as it was (absent, i.e. empty)
        base = {}
        lanes = [{} if x is MISSING else x for x in lanes]
    if isinstance(base, dict) and all(isinstance(x, dict) for x in lanes):
        out = {}
        for key in list(base) + [k for ln in lanes for k in ln if k not in base]:
            if key in out:
                continue
            vals = [ln.get(key, MISSING) for ln in lanes]
            out_v = merge3(base.get(key, MISSING), vals, f"{where}.{key}", conflicts)
            if out_v is not MISSING:
                out[key] = out_v
        return out
    changed = [v for v in lanes if v != base]
    distinct = []
    for v in changed:
        if v not in distinct:
            distinct.append(v)
    if len(distinct) > 1:
        conflicts.append(where)
        return base
    return distinct[0] if distinct else base


class _Missing:
    def __repr__(self):
        return "MISSING"

    def __eq__(self, other):
        return isinstance(other, _Missing)

    def __hash__(self):
        return 0


MISSING = _Missing()


def lane_dirs():
    if not os.path.isdir(LANES):
        sys.exit("lanes.py: no lanes/ in this work folder")
    n = json.load(open(os.path.join(BASE, "split.json"), encoding="utf-8"))["lanes"]
    return [os.path.join(LANES, str(k + 1)) for k in range(n)]


def join(force):
    dirs = lane_dirs()
    info = json.load(open(os.path.join(BASE, "split.json"), encoding="utf-8"))
    changed = [f for f in DATA if os.path.exists(p(f)) and read(p(f)) != read(os.path.join(BASE, os.path.basename(f)))]
    if changed and not force:
        sys.exit(f"lanes.py: {', '.join(changed)} changed in the work folder since the split; a join would "
                 "overwrite them (--force joins anyway)")
    conflicts = []
    srcs = [read(os.path.join(d, "ex/src.txt")).rstrip("\n") for d in dirs]
    eqs = list(info["eqs_rest"])
    for d in dirs:
        eqs += read(os.path.join(d, "ex/eqs.txt")).splitlines()
    tables = dict(info["tables_rest"])
    for d in dirs:
        for key, t in json.load(open(os.path.join(d, "ex/tables.json"), encoding="utf-8")).items():
            if key in tables:
                conflicts.append(f"tables.json {key} (in two lanes)")
            tables[key] = t
    loadj = lambda path: json.load(open(path, encoding="utf-8"))
    rects = merge3(loadj(os.path.join(BASE, "rects.json")), [loadj(os.path.join(d, "ex/rects.json")) for d in dirs],
                   "rects.json", conflicts)
    cfg = merge3(loadj(os.path.join(BASE, "standard.json")), [loadj(os.path.join(d, "standard.json")) for d in dirs],
                 "standard.json", conflicts)
    if conflicts:
        sys.exit("lanes.py: nothing written; changed differently in two lanes: " + ", ".join(conflicts))
    write(p("ex/src.txt"), "\n".join(srcs) + "\n")
    write(p("ex/eqs.txt"), "\n".join(eqs) + "\n")
    json.dump(tables, open(p("ex/tables.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(rects, open(p("ex/rects.json"), "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(cfg, open(p("standard.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    # review conclusions: the work folder's rows, then each lane's (a lane's row for an id wins)
    rows, order = {}, []
    head = []
    for path in [p("qa/review_conclusions.tsv")] + [os.path.join(d, "qa/review_conclusions.tsv") for d in dirs]:
        for line in read(path).splitlines():
            if not line.strip():
                continue
            if line.startswith(("#", "id\t")):
                if line not in head:
                    head.append(line)
                continue
            rid = line.split("\t")[0]
            if rid not in rows:
                order.append(rid)
            rows[rid] = line
    if rows:
        write(p("qa/review_conclusions.tsv"), "\n".join(head + [rows[r] for r in order]) + "\n")
    rect_files = copy_rect_files(dirs)
    # lane notes into HANDOFF.md, one marked block per lane (a rerun replaces it)
    hand = read(p("HANDOFF.md"))
    if "## Lane notes" not in hand:
        hand = hand.rstrip("\n") + "\n\n## Lane notes\n"
    for k, d in enumerate(dirs, 1):
        notes = read(os.path.join(d, "HANDOFF.md")).split("\n## ", 1)
        body = ("## " + notes[1]).replace("\n## ", "\n#### ").replace("## ", "#### ", 1) if len(notes) > 1 else ""
        block = f"<!-- lane {k} -->\n### Lane {k}\n\n{body.strip()}\n<!-- /lane {k} -->"
        old = re.search(rf"<!-- lane {k} -->.*?<!-- /lane {k} -->", hand, re.S)
        hand = hand[:old.start()] + block + hand[old.end():] if old else hand.rstrip("\n") + "\n\n" + block + "\n"
    write(p("HANDOFF.md"), hand)
    for f in DATA:   # the joined files are the new base: a second join of unchanged lanes is a no-op
        if os.path.exists(p(f)):
            shutil.copy2(p(f), os.path.join(BASE, os.path.basename(f)))
    write(os.path.join(BASE, "joined"), time.strftime("%Y-%m-%d %H:%M:%S"))
    print(f"joined {len(dirs)} lanes: src.txt {sum(s.count(chr(10)) + 1 for s in srcs)} lines, "
          f"{len([l for l in eqs if '|' in l])} equations, {len(tables)} tables, {len(rows)} review conclusions"
          + (f", equation rectangle files {', '.join(rect_files)}" if rect_files else ""))


def copy_rect_files(dirs):
    """Copy each lane's qa/out/eq-rects*.json (source rectangles of equations with no band, such
    as split "_b" keys, phase 2) to the work folder's qa/out/, where eqsheet.py reads them.  A
    name another lane already used for different content gets the prefix "eq-rects-lane<k>-"."""
    done = []
    os.makedirs(p("qa/out"), exist_ok=True)
    for k, d in enumerate(dirs, 1):
        for f in sorted(glob.glob(os.path.join(d, "qa", "out", "eq-rects*.json"))):
            name = os.path.basename(f)
            dest = p("qa/out", name)
            if os.path.exists(dest) and read(dest) != read(f) and name in done:
                name = f"eq-rects-lane{k}-" + name[len("eq-rects"):].lstrip("-")
                dest = p("qa/out", name)
            shutil.copy2(f, dest)
            done.append(name)
    return done


def status():
    for d in lane_dirs():
        ln = json.load(open(os.path.join(d, "lane.json"), encoding="utf-8"))
        outs = [f for f in ("out.docx", "out_f.docx", "out.pdf") if os.path.exists(os.path.join(d, f))]
        gates = sorted(f[5:-4] for f in os.listdir(os.path.join(d, "qa/out")) if re.fullmatch(r"gate-\d\.txt", f))
        last = {}
        for g in gates:
            tail = read(os.path.join(d, f"qa/out/gate-{g}.txt")).strip().splitlines()[-1:]
            last[g] = tail[0].split(": ")[-1] if tail else "?"
        print(f"lane {ln['lane']}: pages {ln['pages'][0]}-{ln['pages'][1] or 'end'}, from {ln['cut'][:30]!r}; "
              f"{', '.join(outs) or 'not built'}; gates " + (", ".join(f"{g} {v}" for g, v in last.items()) or "none"))
    if os.path.exists(os.path.join(BASE, "joined")):
        print("joined: " + read(os.path.join(BASE, "joined")))


def clear():
    stamp = os.path.join(BASE, "joined")
    if not os.path.exists(stamp):
        sys.exit("lanes.py: the lanes were not joined: run lanes.py join first")
    t = os.path.getmtime(stamp)
    newer = [os.path.relpath(os.path.join(r, f), ROOT) for d in lane_dirs() for r, _, fs in os.walk(d)
             for f in fs if f in ("src.txt", "eqs.txt", "tables.json", "rects.json", "standard.json",
                                  "review_conclusions.tsv", "HANDOFF.md")
             and os.path.getmtime(os.path.join(r, f)) > t]
    if newer:
        sys.exit("lanes.py: changed after the join, join again first: " + ", ".join(newer))
    shutil.rmtree(LANES)
    print("lanes/ removed")


def main():
    ap = argparse.ArgumentParser(description="Split a work folder into page-range lanes and join them back.")
    ap.add_argument("action", choices=("split", "status", "join", "clear"))
    ap.add_argument("--cut", action="append", default=[], help='"<src.txt line start>@<page>[:<y>]"')
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.action == "split":
        if not a.cut:
            sys.exit("lanes.py split: give at least one --cut")
        split(a.cut)
    elif a.action == "join":
        join(a.force)
    elif a.action == "status":
        status()
    else:
        clear()


if __name__ == "__main__":
    main()
