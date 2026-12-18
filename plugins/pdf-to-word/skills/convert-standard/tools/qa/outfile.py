"""Full output of a check to qa/out/<name>.txt, a short version on screen.

A check script calls capture() before it prints anything.  Everything it prints is then written
to qa/out/<name>.txt when it ends; the screen shows only the summary lines (counts) and the first
LIMIT problem lines, followed by where the rest is.  With --all on the command line (removed from
sys.argv here) the screen shows everything, as before; qa/gate.py runs the checks that way and
parses the full output.  Read the file with grep or a line range, not whole.

With QA_OUT_SUFFIX set (for example QA_OUT_SUFFIX=part2 for a parallel reviewer of part 2), the
files are qa/out/<name>.<suffix>.txt, so two runs at the same time never overwrite each other.
"""
import atexit
import io
import os
import sys

QA = os.path.dirname(os.path.abspath(__file__))
LIMIT = 20


def out_name(name):
    """File stem in qa/out for a check or gate output, with QA_OUT_SUFFIX if it is set."""
    suffix = os.environ.get("QA_OUT_SUFFIX", "").strip()
    return f"{name}.{suffix}" if suffix else name


def capture(name, problem, summary):
    """problem(line) -> True for a problem line (shown up to LIMIT); summary(line) -> True for a
    line that is always shown.  Other lines go only to the file."""
    show_all = "--all" in sys.argv
    while "--all" in sys.argv:
        sys.argv.remove("--all")
    real, buf = sys.stdout, io.StringIO()
    sys.stdout = buf

    def done():
        sys.stdout = real
        text = buf.getvalue()
        path = os.path.join(QA, "out", out_name(name) + ".txt")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        if show_all:
            real.write(text)
            real.flush()
            return
        shown = hidden = 0
        for line in text.splitlines():
            if summary(line):
                print(line, file=real)
            elif problem(line):
                if shown < LIMIT:
                    print(line, file=real)
                    shown += 1
                else:
                    hidden += 1
        rel = os.path.relpath(path, os.path.dirname(QA))
        more = f"{hidden} more problem lines, " if hidden else ""
        print(f"({more}full output: {rel}; grep it or read a line range)", file=real)
        real.flush()

    atexit.register(done)
