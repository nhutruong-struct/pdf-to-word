# Phase 1. Extraction and structure — Sonnet, high

Part of the pdf-to-word workflow. Read [`../WORKFLOW.md`](../WORKFLOW.md) sections 1–3 first.
Also needed: `../reference/src-syntax.md`, `../reference/standard-json.md` (`glue_split`, `gate_accept`); in `../reference/lessons.md` the lessons on lost spaces and look-alike letters.

```bash
venv/bin/python scripts/extract.py src.pdf ex
```

```bash
venv/bin/python scripts/clean.py ex/draft.md ex/src.txt
```

- `extract.py` produces:
  - `ex/draft.md`: text per page, with bold/italic marks, subscripts, and the positions of equations, figures and tables;
  - `ex/tables.json`: the cells of each table;
  - `ex/rects.json`: coordinates of figures and equations;
  - `ex/img/`: figure images.

  After the page numbers it prints, one per line, what it left out: hidden text (`hidden text dropped`), chart labels, uncaptioned tables it rejected and tables it could not read. Check each against the PDF, and put back in `ex/src.txt` any text the page does show.
  It also lists `unreadable math glyphs`: math-font glyphs with no text mapping, as Word's Cambria Math writes a stacked tolerance ("+100" over "0" reaches the draft as `$là^{#$""}_{"}$`). Type each one from the page image (`../reference/src-syntax.md`).
  It reads page 1 only when `first_body_page` is 1 (a source with no cover); otherwise page 1 is the cover.
- `clean.py` detects headings, joins paragraphs across pages, merges subscripts, puts the dot back in "2⋅10^{−6}" (the text layer gives "2 $10⋅^{−6}$"; `extract.py` does the same in table cells; `build.py` no longer does it, and gate 5 fails on the old form left in `src.txt` or `tables.json`: `sweep.py` repairs it there) and tags each line's type.

Then edit `ex/src.txt` with the syntax in `../reference/src-syntax.md` until it matches the PDF:
- headings, lists, notes, terms, the list of symbols; a list marker is printed as typed, so it must be the sign the page shows ("−", "–", "-", "•");
- **normative references and the bibliography**: check every character of each document number (`*`, `/`, `-`, spaces);
- **the ends of sentences with inline symbols**: compare with the PDF. Sentences with Symbol-font characters (δ, Δ…) often lose their tail, e.g. F.14.1 of TCVN 2737 lost "(xem F.19)".

Gate:

```bash
venv/bin/python scripts/build.py out.docx
```

```bash
venv/bin/python qa/structure.py out.docx
```

The list of clause numbers and Table/Figure captions must match the source exactly (`differences 0`).

`gate.py 1` also runs two checks on `out.docx`, so that defects are fixed here and not carried through every later phase:
- `qa/spacing.py out.docx`: words glued by extraction and the spacing rules (as in phase 5);
- `qa/charset.py out.docx`: letters from another script inside a word, and invisible or private-use characters. It reports Cyrillic look-alikes (`В25` with a Cyrillic `В`, `°С` with a Cyrillic `С`, a lone Cyrillic `М` or `т`), Greek letters inside a Latin or Vietnamese word in text, and control, format or private-use characters (soft hyphen, zero-width space, Symbol-font code points such as U+F03D), each with the source pages where the same token occurs. Greek letters standing alone, with digits or in math are fine; so are real Cyrillic words such as "СНиП".
  - A look-alike letter is a normalization: record it in part (b), then replace it everywhere (`src.txt`, `tables.json`, `table_fix`) with a sweep (`venv/bin/python scripts/sweep.py 'В(\d)' 'B\1'`, dry run first, then `--apply`) and rerun until nothing is left. On TCVN 5574, 228 Cyrillic "В" stayed in the tables from phase 1 until the review.
  - Anything that is right as it is (notation typed as text, a real Cyrillic abbreviation) goes under `gate_accept` `charset` with its reason, after looking at the page.

- `qa/wraps.py` (on `ex/src.txt`): wrapped lines left unjoined, a line ending without closing punctuation followed by one that starts with a lowercase letter, a digit or `$` (also across a `NOTE ` or `> ` prefix). Join them; `textdiff.py` ignores paragraph breaks and type style, so nothing later finds them (TCVN 10304:2025: 3 content deviations and 5 layout rows of the review). A pair that is right as it is goes under `gate_accept` `wraps`.

`charset.py` also reads text files (`venv/bin/python qa/charset.py ex/src.txt`, or `ex/draft.md` with its page markers), which is quicker while editing. The checks print the count and the first lines; the full list is in `qa/out/spacing.txt` and `qa/out/charset.txt`.
