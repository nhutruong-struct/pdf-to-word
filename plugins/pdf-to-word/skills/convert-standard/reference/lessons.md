# Lessons from real conversions

Part of the pdf-to-word workflow. Read [`../WORKFLOW.md`](../WORKFLOW.md) sections 1–3 first.

Add a lesson as one short bullet written for any document, under a heading per source document.

## Lessons from TCVN 2737:2023

- **Equation numbers** use Word's equation-array syntax with two runs: the `#` run is a normal math run, the `(n)` run has `m:nor`.
  - Setting `m:nor` on the `#` too makes Word print "#(7)".
  - Leaving `(B.1)` in math mode makes Word print "(B. 1)".
- **Table borders** must be set explicitly on **every cell**, including the continuation parts of vertically merged cells (`apply_borders` in `build.py`). Otherwise merged cells lose edges.
- **Hand-editing many lines easily loses content.** Equations (19)–(21) and the β list were lost once. After each large round of edits:
  - recount equations, tables and figures;
  - run `structure.py` and `textdiff.py`.
- **Spaces get lost during extraction**, because the PDF places characters by coordinates:
  - errors like "A1:**Căn", ")đối", "0°,áp", "dấu.Các", "2010(ISO";
  - `build.py` fixes them (`fix_text_spacing`), and `spacing.py` checks again.
- **Errors that slipped through the first delivery and were caught by the separate review session:**
  - "(xem F.19)" lost;
  - the `*` lost in "СНиП/SNiP 2.01.07-85*";
  - an extra space in "2.01.07- 85";
  - "–" added to an empty cell of Table F.1;
  - "z0" turned into "Z0";
  - about 27 lost spaces;
  - unannounced normalizations: "∈̄" to "ε̄", "т" to "m", W_K to W_k, an added ";".

  The line reporting the lost "(xem F.19)" was already in the `textdiff.py` output, but was dismissed as noise. That is why phase 7 must be a separate session and every `REVIEW` line must be checked by hand.
- **Text inside figures** is part of an image cropped from the source and cannot be edited. This is an accepted limitation.

## Lessons from TCVN 5574:2018

These apply to any document; the 5574 cases are only the examples.

- **Equations: pick the LaTeX that gives the right OMML.**
  - Write a bar over a symbol as `\bar{M}`, never `\overline{M}`: `\overline` becomes an accent with U+2015, which Word draws as a line *through* the letter. `\bar` gives `m:bar`, a real overbar.
  - Other accents (arc ν̑, tilde γ̃) are typed as the combining character after the letter (U+0311, U+0303); `\hat` or `\overparen` come out as a limit, not an accent.
  - Check brackets made with `\left( … \right)` on the PDF; when the size looks wrong, type the brackets plainly.
- **Measure the page geometry in phase 0**, before extracting: `page_offset` (printed page = PDF page + offset; 2 in 5574, so inner and outer margins swapped), `header_y` and `footer_y` (60 and 782 in 5574). Wrong values leave the running header and page numbers in the text, and each one becomes a `REVIEW` line in every later phase.
- **Layout that the source needs goes into options, not patch scripts.** 5574 needed landscape tables, flush-left unnumbered formulas, a smaller font for one wide formula and a page break before the bibliography; the build phase first patched `out.docx` with scripts in `ex/`. Use the options instead (`landscape_tables`, `@EQ key left`, `pt=`, `@NEWPAGE`, `@FIG key scale=`, in `src-syntax.md` and `standard-json.md`), and report anything still missing as a tool defect for the plugin.
- **If a work folder does need a patch script, the rebuild order is part of the document.** Run `scripts/build.py` → every patch in `ex/`, in a fixed order → `scripts/finalize.sh`, from one script (for example `ex/rebuild.sh`), and write that command in `HANDOFF.md`. A later session that rebuilds with the plain command silently loses the patches. A patch may change layout only, never text.
- **One missing space usually means a pattern.** The review of 5574 found 33 lost spaces; a sweep of `src.txt` for the same patterns found 108 more lines: a relation sign glued to a symbol or number (`$μ$= 0,01`), a digit or ")" glued to a word ("14thì", "(1/r)được"), a dash glued to a word ("−theo"), a prime glued to a word ("S′đến"). The source text layer is split around inline formulas, so the comparison with the source misses these; `spacing.py` checks them as rules (`[relation]`, `[paren]`, `[symbol]`, `[dash]`). After every fix of this kind, sweep `src.txt` for the same pattern.
- **A dash that explains a symbol is "–" (U+2013), a minus is "−" (U+2212).** "$e_0$ – theo 8.1.2.2.4" is an explanation dash with spaces; "h − a" is subtraction. Keep what the page shows.
  - List bullets follow the same rule. In TCVN 5575:2024 the Word list bullets come from the Symbol font: the text layer gives "−" (U+2212, font SymbolMT) and the page prints that minus glyph, thinner and shorter than the Arial "–" of the explanation dashes. Up to plugin 3.0.0 `build.py` printed every "−" or "-" list marker as "–" without a word in part (b), 278 items in 5575; the reviewer saw it and let it pass as a bullet style. The build now prints the marker as `src.txt` has it, and gate 5 checks it (`qa/listmarks.py`). To tell the signs apart, compare the font and the glyph width with a known "–" on the same page, not the look alone.
- **Look-alike letters from other scripts.** The 5574 text layer had Cyrillic "В" and "С" for Latin B and C in concrete classes ("В25"). Replacing them is a normalization: part (b), with the user's approval, then replace everywhere (`src.txt`, `tables.json`) and check that no Cyrillic letter is left. `charset.py` now finds them in gate 1, before they spread through every later phase.
- **Source errors stay unless the user decides otherwise.** In 5574 the user approved fixing obvious typos listed in part (c) (for example "ISO 6394-2" for "ISO 6934-2", a heading numbered "1.1" under clause 11). Fix only those, one by one against the page image, and record each as "fixed: old → new".
- **`gate_accept` records the exceptions checked by eye**, each with its reason, the page looked at and, for a user decision, its date (`standard-json.md`):
  - `table numbers`: a table whose numbers differ from `find_tables` for a known reason, such as a rotated page number caught in the table frame of a landscape page, a header row repeated on a continuation page, or a typo the user approved fixing;
  - `spacing`: a token that is notation, not a lost space, such as `R_bt b` (R_bt times b);
  - `charset`: a token that is right as the page shows it, such as notation typed as text or a real Cyrillic abbreviation;
  - `structure`: a heading number the user approved correcting, as `"1.1 -> 11.1"`.
  Never add an entry to make the gate pass without having looked at the page.
- **Word needs access to the work folder.** The first `finalize.sh` run in a new folder makes Word ask for access ("Grant File Access"). Answer it in Word; `finalize.sh` stops with a message instead of hanging when the dialog is left open.

## Lessons from TCVN 10304:2025

These apply to any document; the 10304 cases (124 pages, plugin 2.6.4, unattended Coordinator) are only the examples.

- **Get Word's folder access while the user is still there.** In an unattended run the first `finalize.sh` of phase 2 hung on Word's "Grant File Access" dialog (AppleEvent -1712, then -1728) and the phase was `BLOCKED`. The Coordinator now finalizes an empty document in the work folder at the start, while the user can answer the dialog (`coordinate-standard` section 1).
- **A typo fix after phase 6 means a 6 rerun.** Each line a fix touches gets a new `REVIEW` id, so gate 6 fails again. With the "fix obvious typos" decision, fix typos when phase 5 or 6 meets them; a fix that comes from the review goes with a planned 6 rerun.
- **A superscript lost in extraction moves to the next line.** "kN/m" at the end of a line and a next line starting with "3 …" is "kN/m³"; in 10304 that "3" had even become the number of a note (`NOTE 3 …`). Rejoin it. An `@EQ` line of the draft can also hold plain prose, not an equation: check what the page shows before writing LaTeX.
- **Labels with look-alike letters.** The source typed "(В.1)", "(В.2)", "(В.4)" with a Cyrillic В (p105–106). `gate.py` now reads equation labels through a Cyrillic/Greek → Latin map and lists them (MANUAL): the Latin label in the docx is a normalization for part (b).
- **Table column numbers are not equation numbers.** A header row "(1) (2) … (10)" (Bảng 3, 4, 7, 8, p33–42) reached the right edge of the text, and before the tables were built `gate.py` counted "(9)", "(10)" as equations. A "(n)" with another "(n)" to its left on the same row is now skipped.
- **φ and ϕ swap shapes in Word.** Word's math font draws U+03C6 and U+03D5 the other way round from many source fonts, so every φ in the Word file showed the other shape. WORKFLOW rule 6 follows what is visible: choose the code point that gives the page's shape, check it on the `eqsheet.py` images (`greek.py` prints a `φ+ϕ` row), and record the swap in part (b).
- **`tabcmp.py` OK is not enough.** It compares numbers only: tables E.1 (values out of line with their items), 25 (fraction bars lost) and D.1 (bar over N̄ lost) were `OK`. A continuation page cropped as a figure (p33, p34) is not read at all; it now gets a `WARN` line. Check every table by eye in `out.pdf`.
- **Wrapped lines left unjoined pass every text check.** `textdiff.py` ignores paragraph breaks and type style, so a `NOTE` line followed by its own continuation as a plain line (or the reverse) reached the review: 3 content deviations and 5 layout rows. `qa/wraps.py` (gates 1 and 5) now finds a line ending without closing punctuation followed by one starting lowercase, with a digit or `$`.
- **A digit before inline math is a product.** "0,1g", "25d" are printed glued; `build.py` used to add a space ("0,1 g"), which phase 6 had to undo. It now keeps what `src.txt` has; write the space only where the page shows one.
- **After a fix round, re-check whole pages.** Reviewers compared only the fixed spots; a neighbouring change on the same page could pass. Compare every page that holds a fix character by character.
- **Front matter options.** The source's TOC listed level-3 clauses (`toc_levels` 3), set its edition line under the code (`cover_subtitle_place` `"code"`), had italics in the foreword (markup now allowed) and an introduction besides the foreword (`# Lời giới thiệu` in `src.txt`). A list of abbreviations needed wider tab stops (`@T[…]`, `t_tab_stops`) and plain symbols (`SYM OCR …`).

## Lessons from TCVN 9386:2012

These apply to any document; the 9386 cases (230 pages in two parts, Letter size, no printed page numbers, plugin 2.7.0, unattended Coordinator) are only the examples.

- **A page layout the extraction does not expect breaks phase 1.** `extract.py` and `conv.py` assume an A4 page with mirrored inside/outside margins. A Letter-size source with one fixed left margin came out one line per paragraph, every line tagged `> `, and `clean.py` found no heading (it wants a larger size and no trailing dot). Look at the draft of a few pages before cleaning; when it is one line per paragraph, rebuild `src.txt` from the page geometry (one source paragraph per line, wrapped lines and page breaks joined) and say so in `HANDOFF.md`, so nobody reruns `clean.py` over it.
- **A text line with a drawn mark is not an equation.** Lines with a drawn overbar or symbol became full-width `@EQ`/`@FIG` bands with their text only in the hint (60 bands, 14 of them plain text). Check every band's hint: a band that holds text and no formula goes back into `src.txt` as text, with the overbar as `$\bar{x}$`.
- **Chapter-numbered equations and captions.** The source numbers equations "(5.1)" and captions "Bảng 3.1 -" (with a hyphen), and Part 2 restarts at 3.1. The checks only knew "(n)", "(A.n)" and "Bảng N –": gate 2 counted 60 of 241 labels and `tabcmp.py` put every table under one key. `gate.py`, `structure.py`, `tabcmp.py` and `tabwords.py` now read these forms. Tables of the second part with the same numbers as the first still share a key: compare them by eye.
- **No printed page numbers.** Gate 0 took a lone exponent and a table cell low on two pages for page numbers and failed. It now gives a MANUAL line when no offset holds on most pages.
- **The spacing rules can add what the source does not have.** `build.py` added a space in "(1)P" (664 places), after "," or "." before a letter, and around "=" next to inline math, and no check saw it (`textdiff.py` ignores spaces). Compare these patterns between `src.pdf` and `out.pdf` in phase 5 and list the glued ones under `no_space` instead of patching the docx afterwards.
- **Keep extra crop rectangles out of `ex/rects.json`.** Equations typed from text lines have no band; their source rectangles go to a file passed with `eqsheet.py --rects`. `tabcmp.py` reads `ex/rects.json` to skip figure areas, so changing it for equations, or removing "stale" figure rects that now cover a `@GRID` table, changes what gate 3 reads.
- **A figure split by its labels.** A figure printed in two pieces with the sub-figure labels as text lines between them ("a) b) …", "c) d) …") is merged by `merge_figs.py` now; the labels go into the picture.
- **Equation forms that change in Word** (check them on the `eqsheet.py` images):
  - a dot before a number ("η.2,5") was read as a decimal point and set "η. 2,5"; `build.py` now sets it as a product dot;
  - `\min`, `\max` came out italic; they are now upright like `\sin`;
  - still open: `\left. … \right\}` around a matrix loses the matrix; a `cases` row whose last cell is empty is dropped; a full-size `*` after a letter (`m*`) is spaced as an operator; a `*` right after `$…$` in a text line is read as emphasis and vanishes; a unit typed as `$kN/m^{2}$` is italic (type units upright: `$\mathrm{kN/m^{2}}$`); `\textrm{ mm}` after a number loses its leading space; `\sin θ` gets no space and `\,` too much; a numbered `@EQ` ignores `left`.
- **A MathType "∓" in a substituted font** reads as "m" or "μ" ("1mk" for "1 ∓ k") in both the image and the text layer, so neither gate 2 nor `greek.py` sees it. Read every equation with a sign before a symbol on the image.
- **Parallel work needs separate folders.** The phase 7 reviewers ran at the same time and overwrote each other's scripts in a shared scratch folder; each part now keeps its own in `qa/part<K>/`. Phase 6 chunks are cut by `REVIEW`-line count, not pages: 154 lines over 227 pages needed 2 chunks, not 4.
- **Check spacing with whitespace kept.** The independent reviewers caught spaces added by the build and tabs inside symbols with their own token diff that keeps whitespace; every gate had passed. `review-standard` now asks for that diff.

### Tool defects still open (found on TCVN 9386:2012)

Each has a workaround; fix them in the tools when a document needs it again.

- `extract.py` / `conv.py`: fixed A4 page and mirrored margins (see above). Fix: measure the real text block (min x0, max x1) per document and group paragraphs by line pitch and line fullness; accept headings with a trailing dot at body size.
- `extract.py`: writes a sub/superscript after a letter as `${}_{y}$`, and `build.py` then pulls the letter into the math (italic); it pulls only a lone character now, so a unit stays whole ("mm${}^{2}$" used to print "m m²"); does not escape `*` / `**` footnote marks in `tables.json` cells (they vanish as emphasis: escape them `\*`); writes italic parentheticals with digits as math. An uncaptioned table not at the top of its page is cropped as a figure.
- `build.py` `SYM`: the 2 cm symbol column is too narrow for long symbols (a gap of 1–3 pt before the description). Workaround: widen the hanging indent of those paragraphs after the build and measure the gap; an option per line would be better. (A symbol made of two `$…$` parts used to be cut after the first one, putting a tab inside the description; everything before the tab is now the symbol.)
- `build.py` tables: no vertical centring of body cells (`va` knows only `b`); centred body paragraphs longer than 30 characters are set left; keep-with-next on every row of a vertical merge leaves half-empty pages in long tables; continuation tables are merged only after a "(tiếp theo)" caption, so a table continued without one becomes one Word table per page. `fix_text_spacing` also runs inside table cells.
- `tabcmp.py`: an uncaptioned table is counted under the previous caption's key, so a 22-page appendix table was compared only as one multiset with the table before it; compare such a table row by row with a script.
- `reviewsheet.py`: on a long document it finds the output place of most lines by their short context on the wrong `out.pdf` page; crop `out.pdf` by hand at the place found by the context or the equation label.
- `textdiff.py` ignores whitespace, punctuation, single letters and Greek letters, and lost paragraph breaks; a whitespace-preserving mode would catch build spacing and `SYM` defects in phase 5 instead of phase 7.
- `glue_split` keys used to be put into a regular expression unescaped (a key with `(`, `$` or `*` broke it); they are now escaped.

## Lessons from TCVN 5575:2024

These apply to any document; the 5575 cases (248 pages, 4 lanes, plugin 2.9.0, the first full run on Windows) are only the examples. The run ended with no content deviation, but its agents worked around about 30 tool gaps; most are fixed in the tools now.

- **A source set with Word's equation editor** has inline symbols in almost every clause. `extract.py` made every text line with one into a full-width `@EQ`/`@FIG` band with the words only in the hint (148 of 580 bands were prose), and `clean.py` left sub-headings as bold lines, no `TERM`/`SYM`, wrapped lines as `@C` and 349 wraps unjoined. Check every band's hint and list the prose bands (here `ex/prose_bands.txt`, which `lanes.py split` now copies into each lane with the other files of `ex/`).
- **Captions on rotated pages or inside a table frame** are not read by `structure.py` (D.2, Bảng D.2, Bảng G.6): look at the page and accept the "insert" difference with the `structure` key `" -> D.2"`.
- **Inline math spacing.** Word's equation editor spaces relation signs and binary `+ − ± ∓`; the build did so only for a relation sign between two letters of one run, so `$m_{ef}≤20$` printed "mef≤20" and inline sums "a−b+c" (64 places typed with explicit spaces, and the review still found sums without them). The build now spaces both and sets `-` as a minus sign. After any change to math spacing, rebuild and look at every hand-typed table again: four checked grids wrapped after one.
- **`\text{trong đó}` lost its space** in display equations (it is set as `\mathrm`); `\arcsin` was italic in simple inline math; `\,` printed as "\,". All three are fixed.
- **A letter pulled into the math.** A footnote mark written as `thử${}^{1)}$` took the "ử" into the math and printed "th ử¹⁾" in a table header; no check saw it before the review. The build now leaves an accented letter in its word, and `charset.py` reports a word cut by a math run (`[math-split]`) in gates 1 and 5.
- **A sentence broken before a reference.** A paragraph left as two lines, the second starting "Bảng F.1 thì …", passed every check. `wraps.py` now reports a line without closing punctuation followed by one that starts with "Bảng", "Hình" or "Phụ lục" and a number.
- **Fractions in table cells** were set at script size even as `\dfrac`: Word sets a fraction full size only in a display equation. A cell that holds only one such formula is now a display equation in its cell. Cells with drawings (sketches of members, load cases) are `@GRID` tables with `{img key width}` picture cells.
- **A table of formulas printed as a picture** (equation labels in its cells) failed gate 2 in phase 2 and gate 3 once typed as `@GRID`, because `find_tables` found the Word table in `out.pdf` but not the drawn one in `src.pdf`. Gate 2 now leaves out, on both sides, labels inside a `@FIG` picture and labels written in `@GRID` cells, and lists them.
- **Delimiters in Word.** A `\left( … \right)` with one operator inside (`\left(2+η\right)`) became an `m:d` with "+" as its separator; the build now groups the content itself (it was written `\left({2+η}\right)` before). A one-sided brace is `\left` with a zero-width space (U+200B) on the other side; `\left.` still loses a matrix inside.
- **A bold column-number row** ("1 | 2 | … | 7") under a table header was merged into the header cells by the build; it now stays a row of its own. `find_tables` reads a continuation caption inside the frame as a row: join the page parts of such a table in `tables.json`.
- **Lanes.** Parallel lane agents overwrote each other's helper scripts in the shared session scratchpad: helper scripts go in the lane's `qa/scratch/`. A band holding two numbered equations was split into a `_b` key with its rectangle in the lane's `qa/out/eq-rects-*.json`; after `lanes.py clear` the work folder had no rectangle for it, and `eqsheet.py --pages` put the key on every part's sheets. `join` now copies those files, `eqsheet.py` reads them itself and places a key without a rectangle by its page. `build.py` stopped in a lane that held none of the `landscape_tables` captions; it now skips another lane's groups. `reviewsheet.py` placed a lane's output crops on wrong pages (it mapped source pages over the whole document) and `zoom.py` took one page number for both PDFs; both are fixed (`zoom.py … 130:7 …`).
- **Paragraph layout on `REVIEW` crops.** `textdiff.py` and `wraps.py` do not see a paragraph broken in two or two paragraphs run together ("trong đó:" glued to a list item), so such a line looks like noise: look at the layout on every crop.
- **Bold and italic boundaries lose the space** (`**Nhóm 1:**Dây`, `*lớn nhất*của`). After cleaning, list the places with a dry run of `scripts/sweep.py '\*(?=[A-Za-zÀ-ỹđ])' '* '` and apply only the closing marks.
- **Windows.** `qa/usage.py` found no transcript: the sessions ran from the source PDF's folder, and it matched the work folder path neither as the transcripts write it (JSON-escaped backslashes, Vietnamese letters as UTF-8) nor with forward slashes; it now does. `sed -i` in Git Bash dropped the CRLF line ends of `ex/src.txt`; the Bash tool moves a 3–4 minute `build.py` to the background (`reference/troubleshooting.md`).
- **Library next to the source.** The user filed the files next to the source PDF with plain names, so the Word PDF would have replaced the source PDF; phase 8 stopped. The Coordinator now asks for the PDF's name, or whether to file the .docx only, with the library question.

### Tool defects still open (found on TCVN 5575:2024)

- `clean.py` on a Word-math source: read the TOC page for `##`/`###`, build `TERM`/`SYM` from the layout of clauses 3.1/3.2, mark a band whose hint is prose as text, join `@C` continuation lines.
- `structure.py` skips rotated (landscape) pages and captions inside a table frame.
- `@T` always has a 1 cm left indent and the body size, so three or four one-line sub-captions measured on a 10 pt source do not fit one line at 12 pt; `LEG` has no tab stops for a legend in three columns. Workaround: one `LEG` per entry, or `@T[…]` stops measured on `out.pdf`. An option for both is needed.
- `find_tables` cell boxes can be off by up to 8 pt and cut a sketch in a cell: take crop boxes from the drawn border lines (`page.get_drawings()`).
- `tabcmp.py` reads `src 0` for a `@GRID` that replaces a band inside a figure rect, so gate 3 compares no numbers there; the agents compared the band's numbers with the grid by script.
- `build.py` has no per-cell font size (a long formula wraps in a narrow cell) and no right tab for a formula number in a `@GRID` cell.
- **A tool must not change source text where nobody looks.** `build.py` moved the dot of "2 $10⋅^{−6}$" into "$2⋅10^{−6}$" at build time; the repair now lives in `subfix.py`, called by `extract.py` (table cells) and `clean.py` (paragraphs), so `src.txt` and `tables.json` show it; gate 5 fails on the old form left (`@GRID`, hand edits, older work folders: `sweep.py`) and `build.py` only warns. Moving a fix out of the build means every input the build read needs the new place too. `qa/gate.py` starts its checks with `PYTHONUTF8=1` and reads their output as UTF-8, because on Windows a child printing Vietnamese or Greek stopped with `UnicodeEncodeError` and the gate showed FAIL with no detail.
