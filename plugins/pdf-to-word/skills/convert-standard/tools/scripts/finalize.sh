#!/bin/zsh
# usage: finalize.sh in.docx out.docx out.pdf  — Word updates the TOC, saves the docx and exports the PDF.
# A document without a TOC (the folder-access probe the Coordinator runs at the start) is saved and
# exported only.
#
# macOS: run it with zsh; Word is driven by AppleScript.  Windows: run it with bash (Git Bash); Word
# is driven through COM by scripts/finalize_word.ps1, in a hidden Word instance of its own that it
# quits at the end (Word windows the user has open are never touched).
#
# Word works on a copy in $WORD_DIR (default: the work folder).  The copy has a name unique to this
# run, so two runs (two work folders, two sessions) never close each other's document.
# If Word does not finish within $FINALIZE_TIMEOUT seconds (default 300) the script stops with
# exit code 2 instead of hanging.  The usual cause on macOS is a dialog Word keeps open and waits on,
# above all "Grant File Access" the first time Word saves into a folder.  On Windows the hidden Word
# instance of the run is ended.
# In a lane (lanes/<k>/ of scripts/lanes.py, marked by lane.json) the default is the work folder
# itself, which Word was granted in phase 0.
#
# Word converts one document at a time: the script takes a lock (a folder, $FINALIZE_LOCK, one per
# user by default) and waits up to $FINALIZE_LOCK_WAIT seconds (default 1800) for another run
# (another lane, another work folder) to finish.  A lock left by a run that no longer exists is
# taken over; the lock is removed when the script ends, however it ends.
# The script is valid in zsh and in bash.
HERE="$(cd "$(dirname "$0")/.." && pwd)"
if [[ -f "$HERE/lane.json" ]]; then HERE="$(cd "$HERE/../.." && pwd)"; fi
W="${WORD_DIR:-$HERE}"
LIMIT="${FINALIZE_TIMEOUT:-300}"
LOCK="${FINALIZE_LOCK:-${TMPDIR:-/tmp}/pdf-to-word-finalize.lock}"
LOCK_WAIT="${FINALIZE_LOCK_WAIT:-1800}"
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) WIN=1 ;; *) WIN=0 ;; esac
if [[ $# -ne 3 ]]; then
  echo "usage: finalize.sh in.docx out.docx out.pdf" >&2; exit 1
fi
if (( WIN )); then
  if ! command -v powershell.exe >/dev/null 2>&1; then
    echo "finalize.sh: powershell.exe not found; it drives Word on Windows" >&2; exit 1
  fi
  PS_SCRIPT="$(cd "$(dirname "$0")" && pwd)/finalize_word.ps1"
  if [[ ! -f "$PS_SCRIPT" ]]; then
    echo "finalize.sh: $PS_SCRIPT not found; rerun setup.sh to refresh scripts/" >&2; exit 1
  fi
elif [[ ! -d "/Applications/Microsoft Word.app" ]]; then
  echo "finalize.sh: Microsoft Word is not installed in /Applications" >&2; exit 1
fi
if [[ ! -f "$1" ]]; then
  echo "finalize.sh: $1 not found" >&2; exit 1
fi
# ---- one Word run at a time
OWN=0
release() { if (( OWN )); then rm -rf "$LOCK"; fi; OWN=0; }
trap release EXIT
trap 'exit 130' INT TERM HUP
waited=0
until mkdir "$LOCK" 2>/dev/null; do
  holder="$(cat "$LOCK/pid" 2>/dev/null)"
  if [[ -n "$holder" ]] && ! kill -0 "$holder" 2>/dev/null; then
    echo "finalize.sh: removing a stale lock of process $holder" >&2
    rm -rf "$LOCK"; continue
  fi
  if (( waited == 0 )); then
    echo "finalize.sh: Word is busy with another run (${holder:-starting}): waiting for $LOCK" >&2
  fi
  if (( waited >= LOCK_WAIT )); then
    echo "finalize.sh: still locked after $LOCK_WAIT s by process ${holder:-?} ($LOCK); stopped." >&2
    echo "If no other finalize.sh is running, delete $LOCK and run again." >&2
    exit 3
  fi
  sleep 2; waited=$(( waited + 2 ))
done
OWN=1
echo $$ >"$LOCK/pid"

N="_f_$$"
cp "$1" "$W/$N.docx" || exit 1
rm -f "$W/$N.pdf"
LOG="$W/$N.log"
WPID="$W/$N.wordpid"

# ---- Windows: Word through COM (scripts/finalize_word.ps1)
if (( WIN )); then
  for attempt in 1 2; do
    rm -f "$WPID"
    powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "$(cygpath -w "$PS_SCRIPT")" \
      -Docx "$(cygpath -w "$W/$N.docx")" -Pdf "$(cygpath -w "$W/$N.pdf")" \
      -PidFile "$(cygpath -w "$WPID")" >"$LOG" 2>&1 &
    PID=$!
    t=0
    while kill -0 $PID 2>/dev/null; do
      if (( t >= LIMIT )); then
        kill $PID 2>/dev/null
        wp="$(cat "$WPID" 2>/dev/null | tr -dc '0-9')"
        [[ -n "$wp" ]] && taskkill //PID "$wp" //F >/dev/null 2>&1
        cat >&2 <<EOF
finalize.sh: Word did not finish within $LIMIT s; stopped, and the hidden Word instance of this run
(process ${wp:-unknown}) was ended.  Run finalize.sh again; FINALIZE_TIMEOUT=600 gives Word more time
on a very long document.  If it stops again, open $W/$N.docx in Word by hand to see what it waits on.
EOF
        rm -f "$LOG" "$WPID"
        exit 2
      fi
      sleep 1
      t=$(( t + 1 ))
    done
    wait $PID
    RC=$?
    rm -f "$WPID"
    (( RC == 0 )) && [[ -f "$W/$N.pdf" ]] && break
    # 0x800706BA "RPC server is unavailable", 0x80010108 "object disconnected": Word quit or crashed
    if (( attempt == 1 )) && grep -q -i -e "0x800706BA" -e "0x80010108" -e "0x80010001" "$LOG"; then
      echo "finalize.sh: Word quit during the run; trying once more" >&2
      sleep 5
      continue
    fi
    echo "finalize.sh: Word failed (exit $RC):" >&2
    cat "$LOG" >&2
    rm -f "$LOG"
    echo "Delete $W/$N.docx once you have read the error." >&2
    exit 1
  done
  rm -f "$LOG"
  cp "$W/$N.docx" "$2" && mv "$W/$N.pdf" "$3" && rm -f "$W/$N.docx"
  exit $?
fi

# ---- macOS: Word through AppleScript
for attempt in 1 2; do
  osascript -e "
with timeout of $LIMIT seconds
tell application \"Microsoft Word\"
  open POSIX file \"$W/$N.docx\"
  set n to 0
  repeat while (name of documents) does not contain \"$N.docx\" and n < 180
    delay 1
    set n to n + 1
  end repeat
  set d to document \"$N.docx\"
  if (count of tables of contents of d) > 0 then update (table of contents 1 of d)
  save d
  save as d file name \"$W/$N.pdf\" file format format PDF
  close document \"$N.docx\" saving no
end tell
end timeout" >"$LOG" 2>&1 &
  PID=$!
  t=0
  while kill -0 $PID 2>/dev/null; do
    if (( t >= LIMIT )); then
      kill $PID 2>/dev/null
      cat >&2 <<EOF
finalize.sh: Word did not finish within $LIMIT s; stopped.
Most likely Word is showing a dialog and waiting for you:
  - "Grant File Access" / "Additional permissions are required" for
      $W
    switch to Word, click "Select…" or "Grant Access" and allow that folder;
  - or another dialog (file in use, recovered documents, sign-in): close it.
Then run finalize.sh again.  Word may still have $N.docx open: close it without saving.
To make Word work in a folder it can already write to, set WORD_DIR to that folder.
EOF
      rm -f "$LOG"
      exit 2
    fi
    sleep 1
    t=$(( t + 1 ))
  done
  wait $PID
  RC=$?
  (( RC == 0 )) && [[ -f "$W/$N.pdf" ]] && break
  # -609 "Connection is invalid": Word quit or restarted during the run; the next call starts it again
  if (( attempt == 1 )) && grep -q -- "-609" "$LOG"; then
    echo "finalize.sh: Word quit during the run (-609); trying once more" >&2
    sleep 5
    continue
  fi
  echo "finalize.sh: Word failed (exit $RC):" >&2
  cat "$LOG" >&2
  if grep -q -- "-1712\|timed out" "$LOG"; then
    echo "An AppleEvent timed out: Word is probably waiting on a dialog (\"Grant File Access\"?). Answer it and run again." >&2
  fi
  rm -f "$LOG"
  echo "If Word still has $N.docx open, close it without saving; then delete $W/$N.docx." >&2
  exit 1
done
rm -f "$LOG"
cp "$W/$N.docx" "$2" && mv "$W/$N.pdf" "$3" && rm -f "$W/$N.docx"
