"""Summarize the token use of Claude Code transcripts (JSONL) for the work folder.

usage: venv/bin/python qa/usage.py [FOLDER_OR_FILE ...] [--since YYYY-MM-DD[THH:MM]] [--handoff [PATH]] [--tools]
Reads the Claude Code transcripts of the work folder (~/.claude/projects/<mangled>, the work folder
being the parent of this qa/ folder) or the folders and .jsonl files given: every <id>.jsonl is a
main session and every <id>/subagents/*.jsonl an agent of that session.  Prints one markdown table
row per transcript (model, turns, context at the start and at the peak, input tokens with the
cache-read part, output tokens, images returned by tools, duration in minutes) and a Total row.
Options:
  --since    skip transcripts whose last entry is older than the date (this computer's local time; a date alone is 00:00)
  --tools    after the table, print the top 5 tools by characters of output and the images per tool
  --handoff  replace the body of the "## Usage" section of HANDOFF.md (or PATH, a .md file) with the
             table; a folder or .jsonl file right after --handoff is read as a transcript, not as PATH
With no FOLDER_OR_FILE and no project folder for the work folder (a Coordinator started from the
desktop app or from another folder, such as the source PDF's folder), the sessions whose transcript
names the work folder are read.  The name is matched as the transcripts write it: JSON-escaped
backslashes and non-ASCII letters as UTF-8 (Windows), or with forward slashes (Git Bash).
Read-only except for --handoff.  Never prints message contents beyond the 50-character label.
"""
import argparse, datetime, glob, json, os, re, sys
from collections import Counter

# Vietnamese and Greek output: on Windows the console and pipes default to a legacy code page
# (cp1252), where print() stops with UnicodeEncodeError. Write UTF-8 whatever the console is.
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

S = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TS = re.compile(r"^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::(\d{2}))?")
SINCE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?$")
REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)
USAGE_KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
COLUMNS = ("Transcript", "Model", "Turns", "Start ctx", "Peak ctx", "Input (cache read)", "Output",
           "Images", "Min")


def mangle(path):
    """Claude Code project folder name of a path: every character outside [A-Za-z0-9] becomes '-'."""
    return re.sub(r"[^A-Za-z0-9]", "-", path)


def mentions(path, needles, size=1 << 20):
    """True if the file contains one of the byte strings (read in chunks, stops at the first hit)."""
    keep = max(len(n) for n in needles)
    tail = b""
    with open(path, "rb") as f:
        while True:
            chunk = f.read(size)
            if not chunk:
                return False
            block = tail + chunk
            if any(n in block for n in needles):
                return True
            tail = block[-keep:]


def path_needles(path):
    """Byte strings a transcript (JSONL) may hold for a folder path: as written, JSON-escaped
    with UTF-8 letters (Claude Code writes "C:\\\\Kết cấu" for C:\\Kết cấu) or with \\u escapes,
    with "/" for "\\" (Git Bash commands), in NFC and NFD, the drive letter in either case."""
    import unicodedata
    forms = set()
    for p in {path, path.replace("\\", "/")}:
        for q in {p, p[:1].swapcase() + p[1:] if re.match(r"[A-Za-z]:", p) else p}:
            for n in ("NFC", "NFD"):
                t = unicodedata.normalize(n, q)
                forms |= {t.encode("utf-8"), json.dumps(t, ensure_ascii=False)[1:-1].encode("utf-8"),
                          json.dumps(t)[1:-1].encode("ascii")}
    return forms


def default_targets():
    """The Claude Code project folder of the work folder; failing that, the sessions of any project
    folder whose transcript names the work folder (a Coordinator run from the desktop app or from
    another folder), each with its subagents folder.  Exits with a clear message if none is found."""
    root = os.path.join(os.path.expanduser("~"), ".claude", "projects")
    mangled = mangle(S)
    path = os.path.join(root, mangled)
    if os.path.isdir(path):
        return [path]
    for entry in sorted(glob.glob(os.path.join(root, mangled[:200] + "*"))):
        if os.path.isdir(entry):
            return [entry]
    needles = path_needles(S)
    targets = []
    for session in sorted(glob.glob(os.path.join(root, "*", "*.jsonl"))):
        if mentions(session, needles):
            targets.append(session)
            sub = os.path.join(session[:-6], "subagents")
            if os.path.isdir(sub):
                targets.append(sub)
    if targets:
        print(f"no project folder for the work folder; {sum(t.endswith('.jsonl') for t in targets)} "
              f"sessions elsewhere name it", file=sys.stderr)
        return targets
    sys.exit(f"no transcript folder: {path}, and no transcript names the work folder; "
             "pass the folder explicitly")


def resolve(path):
    """Absolute path; a relative path is taken from the work folder."""
    path = os.path.expanduser(path)
    return path if os.path.isabs(path) else os.path.join(S, path)


def parse_ts(value):
    """UTC datetime of an ISO timestamp such as 2026-12-07T15:34:37.569Z, or None."""
    if not isinstance(value, str):
        return None
    match = TS.match(value.strip())
    if not match:
        return None
    year, month, day, hour, minute, second = match.groups()
    try:
        return datetime.datetime(int(year), int(month), int(day), int(hour), int(minute),
                                 int(second or 0), tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


def parse_since(value):
    """UTC datetime of a --since value (YYYY-MM-DD or YYYY-MM-DDTHH:MM, local time), or exit."""
    match = SINCE.match(value.strip())
    if not match:
        sys.exit(f"bad --since value: {value} (expected YYYY-MM-DD or YYYY-MM-DDTHH:MM)")
    year, month, day, hour, minute = match.groups()
    try:
        local = datetime.datetime(int(year), int(month), int(day), int(hour or 0), int(minute or 0))
        # the owner reads the clock on the wall; transcripts stamp UTC
        return local.astimezone().astimezone(datetime.timezone.utc)
    except (ValueError, OverflowError, OSError):
        sys.exit(f"bad --since value: {value}")


def clean_text(text):
    """Text without <system-reminder> blocks, whitespace collapsed."""
    return " ".join(REMINDER.sub(" ", text).split())


def find_transcripts(args):
    """[(path, is_agent, parent_session_stem)] for the folders and files given.

    With no argument, the Claude Code project folder of the work folder is used (default_targets).  In a folder every
    *.jsonl directly in it is a main session and every <id>/subagents/*.jsonl an agent of <id>; a
    folder that is itself a subagents folder holds agents only.
    """
    targets = list(args) if args else default_targets()
    found = []
    seen = set()

    def add(path, is_agent, parent):
        key = os.path.realpath(path)
        if key in seen:
            return
        seen.add(key)
        found.append((path, is_agent, parent))

    for target in targets:
        if os.path.isdir(target):
            folder = os.path.normpath(target)
            if os.path.basename(folder) == "subagents":
                parent = os.path.basename(os.path.dirname(folder))
                for path in sorted(glob.glob(os.path.join(folder, "*.jsonl"))):
                    add(path, True, parent)
                continue
            for path in sorted(glob.glob(os.path.join(folder, "*.jsonl"))):
                add(path, False, None)
            for sub in sorted(glob.glob(os.path.join(folder, "*", "subagents"))):
                if not os.path.isdir(sub):
                    continue
                parent = os.path.basename(os.path.dirname(sub))
                for path in sorted(glob.glob(os.path.join(sub, "*.jsonl"))):
                    add(path, True, parent)
        elif os.path.isfile(target):
            path = os.path.abspath(target)
            if os.path.basename(os.path.dirname(path)) == "subagents":
                add(path, True, os.path.basename(os.path.dirname(os.path.dirname(path))))
            else:
                add(path, False, None)
        else:
            sys.exit(f"no such folder or file: {target}")
    return found


def summarize(path):
    """Counters of one transcript: label, model, turns, first, peak, input, cache_read, output,
    images, minutes, tools, tool_images, last_ts."""
    ids = set()
    anonymous = 0
    sums = {"input_tokens": 0, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0,
            "output_tokens": 0}
    peak = 0
    first = None
    models = Counter()
    tool_names = {}
    tool_chars = Counter()
    tool_images = Counter()
    images = 0
    first_ts = last_ts = None
    user_text = None
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if not isinstance(entry, dict):
                continue
            stamp = parse_ts(entry.get("timestamp"))
            if stamp is not None:
                if first_ts is None:
                    first_ts = stamp
                last_ts = stamp
            message = entry.get("message")
            if not isinstance(message, dict):
                continue
            kind = entry.get("type")
            if kind == "assistant":
                model = message.get("model")
                if model == "<synthetic>":
                    continue
                key = message.get("id")
                if not isinstance(key, str):
                    anonymous += 1
                    key = ("anonymous", anonymous)
                if key not in ids:
                    ids.add(key)
                    usage = message.get("usage")
                    context = 0
                    if isinstance(usage, dict):
                        for name in USAGE_KEYS:
                            value = usage.get(name)
                            if isinstance(value, int) and not isinstance(value, bool):
                                sums[name] += value
                                context += value
                        value = usage.get("output_tokens")
                        if isinstance(value, int) and not isinstance(value, bool):
                            sums["output_tokens"] += value
                    if first is None:
                        first = context
                    peak = max(peak, context)
                    if isinstance(model, str) and model:
                        models[model] += 1
                content = message.get("content")
                if isinstance(content, list):
                    for block in content:
                        if isinstance(block, dict) and block.get("type") == "tool_use":
                            block_id = block.get("id")
                            name = block.get("name")
                            if isinstance(block_id, str) and isinstance(name, str):
                                tool_names[block_id] = name
            elif kind == "user":
                content = message.get("content")
                if isinstance(content, str):
                    if user_text is None or not clean_text(user_text):
                        user_text = content
                elif isinstance(content, list):
                    for block in content:
                        if not isinstance(block, dict):
                            continue
                        block_type = block.get("type")
                        if block_type == "tool_result":
                            name = tool_names.get(block.get("tool_use_id"), "unknown")
                            inner = block.get("content")
                            if isinstance(inner, str):
                                tool_chars[name] += len(inner)
                            elif isinstance(inner, list):
                                for part in inner:
                                    if not isinstance(part, dict):
                                        continue
                                    part_type = part.get("type")
                                    if part_type == "text":
                                        text = part.get("text")
                                        if isinstance(text, str):
                                            tool_chars[name] += len(text)
                                    elif part_type == "image":
                                        images += 1
                                        tool_images[name] += 1
                        elif block_type == "text":
                            text = block.get("text")
                            if isinstance(text, str) and (user_text is None or not clean_text(user_text)):
                                user_text = text
    stem = os.path.basename(path)
    if stem.endswith(".jsonl"):
        stem = stem[:-6]
    label = None
    folder = os.path.dirname(os.path.abspath(path))
    if os.path.basename(folder) == "subagents":
        meta_path = os.path.join(folder, stem + ".meta.json")
        meta = None
        if os.path.exists(meta_path):
            try:
                with open(meta_path, encoding="utf-8") as handle:
                    meta = json.load(handle)
            except (OSError, ValueError):
                meta = None
        if isinstance(meta, dict):
            agent_type = meta.get("agentType")
            description = meta.get("description")
            agent_type = agent_type if isinstance(agent_type, str) and agent_type.strip() else None
            description = description if isinstance(description, str) and description.strip() else None
            if description and agent_type:
                label = f"{description} ({agent_type.rsplit(':', 1)[-1]})"
            elif description:
                label = description
            elif agent_type:
                label = agent_type
    if not label:   # a session title set in the app
        try:
            with open(os.path.join(folder, stem, "custom-title.json"), encoding="utf-8") as handle:
                title = json.load(handle).get("customTitle")
            label = title.strip() if isinstance(title, str) else None
        except (OSError, ValueError, AttributeError):
            label = None
    if not label:   # the brief's "Goal:" line, else the start of the first message
        raw = REMINDER.sub(" ", user_text) if isinstance(user_text, str) else ""
        goal = re.search(r"^\s*Goal:\s*(.+)$", raw, re.M)
        text = clean_text(goal.group(1) if goal else raw)
        label = text[:50].strip() if text else stem[:8]
    model = models.most_common(1)[0][0] if models else ""
    if model.startswith("claude-"):
        model = model[len("claude-"):]
    minutes = None
    if first_ts is not None and last_ts is not None:
        minutes = int((last_ts - first_ts).total_seconds() // 60)
    return {
        "label": label,
        "model": model,
        "turns": len(ids),
        "first": first,
        "peak": peak,
        "input": sums["input_tokens"] + sums["cache_creation_input_tokens"] + sums["cache_read_input_tokens"],
        "cache_read": sums["cache_read_input_tokens"],
        "output": sums["output_tokens"],
        "images": images,
        "minutes": minutes,
        "tools": dict(tool_chars),
        "tool_images": dict(tool_images),
        "last_ts": last_ts,
    }


def fmt(n):
    """Token count as 1.2M, 38k or 512."""
    if n >= 1000000:
        return "%.1fM" % (n / 1000000.0)
    if n >= 1000:
        return "%dk" % round(n / 1000.0)
    return str(int(n))


def table(rows):
    """The markdown table of the rows, with a Total row."""
    out = ["| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    for row in rows:
        label = ("↳ " if row["is_agent"] else "") + row["label"]
        out.append("| %s | %s | %d | %s | %s | %s (%s) | %s | %d | %s |" % (
            label.replace("|", "\\|"),
            row["model"],
            row["turns"],
            fmt(row["first"]) if row["first"] is not None else "",
            fmt(row["peak"]),
            fmt(row["input"]),
            fmt(row["cache_read"]),
            fmt(row["output"]),
            row["images"],
            row["minutes"] if row["minutes"] is not None else "",
        ))
    out.append("| **Total** | | %d | | %s | %s (%s) | %s | %d | |" % (
        sum(row["turns"] for row in rows),
        fmt(max((row["peak"] for row in rows), default=0)),
        fmt(sum(row["input"] for row in rows)),
        fmt(sum(row["cache_read"] for row in rows)),
        fmt(sum(row["output"] for row in rows)),
        sum(row["images"] for row in rows),
    ))
    return "\n".join(out)


def tool_line(row):
    """One --tools line: the top 5 tools by characters of output, then the images per tool."""
    label = ("↳ " if row["is_agent"] else "") + row["label"]
    top = sorted(row["tools"].items(), key=lambda item: (-item[1], item[0]))[:5]
    text = f"{label}: tool output " + (", ".join(f"{name} {fmt(chars)}" for name, chars in top) if top else "none")
    pictures = sorted(row["tool_images"].items(), key=lambda item: (-item[1], item[0]))[:5]
    if pictures:
        text += "; images " + ", ".join(f"{name} {count}" for name, count in pictures)
    return text


def update_handoff(path, table_text):
    """Replace the body of the "## Usage" section of path with table_text; append it if missing."""
    text = ""
    if os.path.exists(path):
        with open(path, encoding="utf-8", newline="") as handle:
            text = handle.read()
    lines = text.split("\n")
    start = None
    for index, line in enumerate(lines):
        if line.strip() == "## Usage":
            start = index
            break
    body = ["## Usage", ""] + table_text.split("\n") + [""]
    if start is None:
        new = text
        if new and not new.endswith("\n"):
            new += "\n"
        if new:
            new += "\n"
        new += "\n".join(body)
    else:
        end = len(lines)
        for index in range(start + 1, len(lines)):
            if lines[index].startswith("## "):
                end = index
                break
        new = "\n".join(lines[:start] + body + lines[end:])
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(new)
    count = sum(1 for line in table_text.split("\n")
                if line.startswith("| ") and not line.startswith("| Transcript")
                and not line.startswith("| **Total**"))
    print(f"{os.path.basename(path)}: ## Usage updated ({count} rows)")


def parse_args(argv=None):
    """Command line arguments, with relative paths resolved against the work folder."""
    parser = argparse.ArgumentParser(description="Summarize the token use of Claude Code transcripts.")
    parser.add_argument("paths", nargs="*", metavar="FOLDER_OR_FILE",
                        help="transcript folders or .jsonl files (default: the work folder's project folder)")
    parser.add_argument("--since", metavar="YYYY-MM-DD[THH:MM]",
                        help="skip transcripts whose last entry is older (local time)")
    parser.add_argument("--handoff", nargs="?", const="HANDOFF.md", metavar="PATH",
                        help="replace the body of the ## Usage section of PATH (default HANDOFF.md)")
    parser.add_argument("--tools", action="store_true",
                        help="also print the top 5 tools by characters of output and the images per tool")
    args = parser.parse_args(argv)
    args.paths = [resolve(path) for path in args.paths]
    if args.handoff is not None:
        args.handoff = resolve(args.handoff)
        # "--handoff FOLDER": the optional PATH swallowed a transcript folder or .jsonl file
        if os.path.isdir(args.handoff) or args.handoff.endswith(".jsonl"):
            args.paths.append(args.handoff)
            args.handoff = resolve("HANDOFF.md")
    return args


def main():
    args = parse_args()
    since = parse_since(args.since) if args.since else None
    rows = []
    for path, is_agent, parent in find_transcripts(args.paths):
        row = summarize(path)
        if since is not None and row["last_ts"] is not None and row["last_ts"] < since:
            continue
        row["path"] = path
        row["is_agent"] = is_agent
        row["parent"] = parent
        row["mtime"] = os.path.getmtime(path)
        rows.append(row)
    if not rows:
        print("no transcripts")
        return
    mains = sorted((row for row in rows if not row["is_agent"]), key=lambda row: row["mtime"])
    agents = [row for row in rows if row["is_agent"]]
    ordered = []
    placed = set()
    for row in mains:
        ordered.append(row)
        stem = os.path.basename(row["path"])
        if stem.endswith(".jsonl"):
            stem = stem[:-6]
        for agent in sorted((a for a in agents if a["parent"] == stem), key=lambda a: a["mtime"]):
            ordered.append(agent)
            placed.add(agent["path"])
    ordered += sorted((a for a in agents if a["path"] not in placed), key=lambda a: a["mtime"])
    text = table(ordered)
    print(text)
    if args.tools:
        for row in ordered:
            print(tool_line(row))
    if args.handoff is not None:
        update_handoff(args.handoff, text)


if __name__ == "__main__":
    main()
