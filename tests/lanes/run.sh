#!/bin/zsh
# End-to-end test of lanes (scripts/lanes.py) on a synthetic document: no copyrighted text.
#
# usage: tests/lanes/run.sh [work folder]
#
# Needs macOS with Microsoft Word.  The default work folder is in Word's own container, where Word
# may write without a "Grant File Access" dialog.  VENV=<folder> reuses a venv that has
# tools/requirements.txt installed (otherwise one is created in the work folder).
#
# Steps: synthetic data -> build + finalize -> the exported PDF becomes src.pdf -> split into three
# lanes -> in parallel, each lane makes its own edits, builds, finalizes (the finalize lock makes
# Word take one at a time), runs gates 2-5, concludes its REVIEW lines and runs gate 6 -> join ->
# whole build, finalize, gates 5 and 6 -> clear.  Exit 0 when every step passes.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
TOOLS="$(cd "$HERE/../../plugins/pdf-to-word/skills/convert-standard/tools" && pwd)"
W="${1:-$HOME/Library/Containers/com.microsoft.Word/Data/tmp/struct-lanes-test}"
fail() { echo "FAIL: $*" >&2; exit 1 }
step() { echo "== $*" }

step "work folder $W"
rm -rf "${W:?}"; mkdir -p "$W" || fail "cannot create $W"
W="$(cd "$W" && pwd)"
cp -R "$TOOLS/scripts" "$W/"; mkdir -p "$W/qa"; cp "$TOOLS"/qa/*.py "$W/qa/"; cp "$TOOLS/templates/HANDOFF.md" "$W/"
if [[ -n "${VENV:-}" ]]; then
  ln -s "$VENV" "$W/venv"
else
  python3 -m venv "$W/venv" && "$W/venv/bin/pip" install -q --disable-pip-version-check -r "$TOOLS/requirements.txt" || fail "venv"
fi
cd "$W"
PY="$W/venv/bin/python"
"$PY" "$HERE/make_fixture.py" "$W" || fail "fixture"

step "source: build and export the synthetic document"
"$PY" scripts/build.py out.docx >/dev/null || fail "build"
zsh scripts/finalize.sh out.docx out_f.docx out.pdf || fail "finalize"
mv out.pdf src.pdf; rm -f out.docx out_f.docx
# body pages start at the page of "1 Scope"; the cuts are the pages of clauses 2 and 3 (the last
# page that shows the heading: the table of contents shows it too)
read FIRST P2 P3 < <("$PY" - <<'EOF'
import fitz
d = fitz.open("src.pdf")
find = lambda s: max(i + 1 for i, p in enumerate(d) if p.search_for(s))
print(find("1 Scope"), find("2 Terms"), find("3 Design"))
EOF
)
"$PY" - "$FIRST" <<'EOF'
import json, sys
c = json.load(open("standard.json", encoding="utf-8")); c["first_body_page"] = int(sys.argv[1])
json.dump(c, open("standard.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
EOF
echo "body from page $FIRST; clause 2 on page $P2, clause 3 on page $P3"

step "split"
"$PY" scripts/lanes.py split --cut "# 2@$P2" --cut "# 3@$P3" || fail "split"

# Each lane edits only its own files, as a phase agent would, then builds, finalizes and runs its gates.
lane_run() {
  local k=$1 d="$W/lanes/$1"
  cd "$d" || return 1
  "$PY" - "$k" <<'EOF' || return 1
import json, sys
k = int(sys.argv[1])
rects = json.load(open("ex/rects.json"))
rects[f"p9{k}_1"] = [1, 0, 0, 1, 1]               # each lane adds its own key
json.dump(rects, open("ex/rects.json", "w"), indent=1)
c = json.load(open("standard.json", encoding="utf-8"))
if k == 1:
    c["gate_accept"].setdefault("equation numbers", {})["99"] = "test: lane 1"
elif k == 2:
    c["table_fix"]["zz-test-only"] = "zz-test-only"
json.dump(c, open("standard.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
EOF
  "$PY" scripts/build.py out.docx >/dev/null || return 1
  zsh scripts/finalize.sh out.docx out_f.docx out.pdf || return 1
  for g in 2 3 4 5; do
    "$PY" qa/gate.py $g >/dev/null 2>&1; grep -h "^GATE\|: FAIL" "qa/out/gate-$g.txt" | sed "s/^/lane $k: /"
    grep -q "GATE $g: PASS" "qa/out/gate-$g.txt" || return 1
  done
  # phase 6: every REVIEW line gets a conclusion (here the synthetic source's equation numbers,
  # which have no rect in ex/rects.json, and its title block)
  "$PY" qa/textdiff.py out_f.docx --all | "$PY" -c '
import re, sys
rows = ["id\tpage\tverdict\tnote"]
for l in sys.stdin:
    m = re.match(r"REVIEW p(\d+) .*\[(r[0-9a-f]{6})\]$", l.strip())
    if m:
        rows.append(f"{m.group(2)}\t{m.group(1)}\tnoise\ttest fixture: text outside rects.json")
open("qa/review_conclusions.tsv", "w").write("\n".join(rows) + "\n")
print(f"lane concluded {len(rows) - 1} REVIEW lines")'
  "$PY" qa/gate.py 6 >/dev/null 2>&1; grep -h "^GATE\|: FAIL" qa/out/gate-6.txt | sed "s/^/lane $k: /"
  grep -q "GATE 6: PASS" qa/out/gate-6.txt || return 1
  printf '| 2–6 | done (test) | – |\n' >>HANDOFF.md
  echo "lane $k: done"
}

step "lanes 1-3 in parallel"
typeset -a pids
for k in 1 2 3; do
  ( lane_run $k >"$W/lane-$k.log" 2>&1 ) &
  pids+=($!)
done
ok=1
for k in 1 2 3; do
  wait ${pids[$k]} || ok=0
  cat "$W/lane-$k.log"
done
(( ok )) || fail "a lane failed (logs above)"
grep -h "waiting for" "$W"/lane-*.log >/dev/null && echo "finalize lock: a lane waited for Word, as it should"

step "join"
"$PY" scripts/lanes.py join || fail "join"
"$PY" - <<'EOF' || fail "join lost a lane's edit"
import json
r = json.load(open("ex/rects.json")); c = json.load(open("standard.json", encoding="utf-8"))
assert all(f"p9{k}_1" in r for k in (1, 2, 3)), r
assert c["gate_accept"]["equation numbers"]["99"] == "test: lane 1", c["gate_accept"]
assert c["table_fix"]["zz-test-only"] == "zz-test-only", c["table_fix"]
print("join kept every lane's edits")
EOF

step "whole document"
"$PY" scripts/build.py out.docx >/dev/null || fail "build"
zsh scripts/finalize.sh out.docx out_f.docx out.pdf || fail "finalize"
for g in 5 6; do
  "$PY" qa/gate.py $g >/dev/null 2>&1; grep -h "^GATE\|: FAIL" "qa/out/gate-$g.txt"
  grep -q "GATE $g: PASS" "qa/out/gate-$g.txt" || fail "gate $g of the whole document"
done
"$PY" scripts/lanes.py clear || fail "clear"
echo "LANES TEST: PASS"
