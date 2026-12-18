#!/bin/zsh
# Create the work folder for one standard: setup.sh <file.pdf> <work folder>
# Safe to rerun: refreshes scripts/ and the qa/*.py tools from the plugin, never touches ex/, standard.json,
# HANDOFF.md or the data in qa/ (review_conclusions.tsv, out/, sheets).
# macOS: run it with zsh.  Windows: run it with bash (Git Bash, the shell Claude Code uses there); the
# script is valid in both shells.  On Windows venv/bin/python is a small wrapper around the venv's
# Scripts/python.exe that turns on Python's UTF-8 mode, so every command of the workflow stays the same.
set -e
PDF="$1"; WORK="$2"
HERE="$(cd "$(dirname "$0")" && pwd)"
if [[ -z "$PDF" || -z "$WORK" ]]; then echo "Usage: setup.sh <file.pdf> <work folder>"; exit 2; fi
if [[ ! -f "$PDF" ]]; then echo "PDF not found: $PDF"; exit 1; fi
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) WIN=1 ;; *) WIN=0 ;; esac
mkdir -p "$WORK"
WORK="$(cd "$WORK" && pwd)"
if [[ -f "$WORK/src.pdf" ]] && ! cmp -s "$PDF" "$WORK/src.pdf"; then
  echo "The work folder already has a different src.pdf. Use another folder."; exit 1
fi
cp "$PDF" "$WORK/src.pdf"
rm -rf "$WORK/scripts"
cp -R "$HERE/scripts" "$WORK/"
# qa/ also holds work data (review_conclusions.tsv, out/, sheets): replace only the tools
mkdir -p "$WORK/qa"
find "$WORK/qa" -maxdepth 1 -type f -name '*.py' -exec rm -f {} +
cp "$HERE"/qa/*.py "$WORK/qa/"
[[ -f "$WORK/standard.json" ]] || cp "$HERE/templates/standard.json" "$WORK/standard.json"
[[ -f "$WORK/HANDOFF.md" ]] || cp "$HERE/templates/HANDOFF.md" "$WORK/HANDOFF.md"

# Python 3.9 or later: python3, else python or py (Windows often has no python3, or only the Store stub)
PY3=""
for c in python3 python py; do
  if command -v "$c" >/dev/null 2>&1 &&
     "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1; then
    PY3="$c"; break
  fi
done
if [[ -z "$PY3" ]]; then
  echo "Python 3.9 or later (python3, python or py) is required."; exit 1
fi
if [[ ! -x "$WORK/venv/bin/python" && ! -f "$WORK/venv/Scripts/python.exe" ]]; then
  "$PY3" -m venv "$WORK/venv"
fi
if [[ -f "$WORK/venv/Scripts/python.exe" ]]; then
  # Windows venv: venv/bin/python runs Scripts/python.exe in UTF-8 mode (the files and the output are UTF-8)
  mkdir -p "$WORK/venv/bin"
  cat >"$WORK/venv/bin/python" <<'SH'
#!/bin/sh
# Written by setup.sh: the venv's Python in UTF-8 mode, at the path the workflow's commands use.
PYTHONUTF8=1; export PYTHONUTF8
exec "$(dirname "$0")/../Scripts/python.exe" "$@"
SH
  chmod +x "$WORK/venv/bin/python"
fi
"$WORK/venv/bin/python" -m pip install -q --disable-pip-version-check -r "$HERE/requirements.txt"
"$WORK/venv/bin/python" "$WORK/scripts/wordpath.py" || true
if (( WIN )) && ! command -v powershell.exe >/dev/null 2>&1; then
  echo "WARNING: powershell.exe not found. scripts/finalize.sh drives Word through it on Windows."
fi
"$WORK/venv/bin/python" - "$WORK/src.pdf" <<'PY'
import sys, fitz
d = fitz.open(sys.argv[1])
chars = [len(p.get_text().strip()) for p in d]
body = sorted(chars)[len(chars) // 2]
print(f"PDF: {len(d)} pages, median {body} characters/page")
if body < 200:
    print("WARNING: the PDF has almost no text layer (a scan?). This workflow needs a PDF with a text layer.")
PY
echo "Done: $WORK"
