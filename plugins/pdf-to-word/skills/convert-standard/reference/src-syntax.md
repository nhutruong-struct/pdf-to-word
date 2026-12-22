# `ex/src.txt` syntax

Part of the pdf-to-word workflow. Read [`../WORKFLOW.md`](../WORKFLOW.md) sections 1–3 first.

| Line starts with | Meaning |
|---|---|
| `@TITLE a \| b \| c` | Title lines at the top of the document |
| `# 8 Name`, `## 8.7 Name`, `### 8.7.1 Name` | Level 1/2/3 headings; the TOC lists levels 1–2, or 1–3 with `toc_levels` 3. An introduction before clause 1 is `# Lời giới thiệu` |
| `#A Phụ lục A \| (tham khảo) \| Name` | Appendix heading |
| `**8.7.2** Text…` | Unnamed clause (bold number at the start of the paragraph) |
| (plain text) | Paragraph |
| `> …`, `>> …`, `>>> …` | Indented paragraph, level 1/2/3 (symbol explanations, lists) |
| `− …`, `– …`, `- …`, `• …`, `a) …`, `1) …` | List item with a hanging indent. The marker is printed exactly as typed: type the sign the page shows (the Symbol-font bullets of TCVN 5575:2024 print "−" U+2212, not "–" U+2013; [`lessons.md`](lessons.md)) |
| `@C …` / `@R …` | Centered / right-aligned paragraph. A `@C` sub-caption under a figure stays on the page of the figure's legend and caption |
| `@T a\tb\tc` | Line with tabs, stops at 2 and 7 cm (`t_tab_stops` in `standard.json`). `@T[3.5,9] a\tb\tc` sets the stops in cm for one line, e.g. when a long abbreviation passes the first stop |
| `CAP Bảng 6 – …` / `CAP Hình F.2 – …` | Table/figure caption. "(tiếp theo)" or "(kết thúc)" joins it onto the previous table |
| `NOTE …` | Small-print note |
| `LEGH CHÚ DẪN:` / `LEG 1 – …` | Figure legend |
| `SYM $F$ Tải trọng` | One line of the list of symbols. With a tab, everything before it is the symbol, several `$math$` parts included (`SYM $E_{x}$, $E_{y}$<tab>…`); without one, the symbol is the first `$math$`, or plain upright text up to the first space: `SYM OCR hệ số…`. The symbol column is 2 cm: measure a longer symbol in `out.pdf` |
| `TERM 3.1.1` + `TERMNAME **Name** (english), $X$` | Term |
| `@EQ key` | Equation, LaTeX taken from `eqs.txt`. Options after the key: `left` or `left=<cm>` (flush left with that indent, default 1.0 cm, for an unnumbered formula the source does not centre), `pt=<size>` (smaller font for a formula wider than the line; the number keeps the body size), e.g. `@EQ p71_1 left`, `@EQ p111_2 pt=10.5` |
| `@MATH (number) LaTeX` | Display equation typed inline. Options in brackets: `@MATH[left=0.5,pt=10.5] (n) LaTeX` |
| `@FIG key` | Figure cropped from the PDF. `@FIG key scale=0.9` shrinks it, e.g. so that it fits under the text above instead of leaving half a page empty |
| `@NEWPAGE` | The next paragraph, heading or table starts a new page (for example the bibliography, where the source starts a new page) |
| `@TABLE key` | Table taken from `tables.json` |
| `@GRID 1.6,1,1 H=1` … `@ENDGRID` | Hand-typed table |
| `@RULE …`, `@SKIP …` | Ignored |

The Vietnamese keywords (`Bảng`, `Hình`, `Phụ lục`, `CHÚ DẪN`, `tiếp theo`, `kết thúc`) are matched by the scripts as they appear in Vietnamese standards. Keep them exactly as in the source.

Inside a line:
- `**bold**`, `*italic*`;
- `\*` is a literal asterisk, e.g. `СНиП 2.01.07-85\*`;
- `$W_{k}$`, `$h^{2}$`, `$\bar{α}$` are math symbols. Greek letters can be written directly or as `\gamma`. A subscript is printed as typed: write `$W_{k,t}$` where the page shows "k,t"; `_{k t}` stays "k t" (the build adds no comma). Consecutive groups are joined without adding anything: `_{a}_{b}` is `_{ab}`, `_{k t}_{,}` is `_{k,t}`.
- Simple inline math (no `\frac`, `\sqrt`, `\bar`…) is set as text runs: letters italic, `\mathrm{max}`, `\text{tb}` and function names (`\sin`, `\arcsin`, `\min`…) upright. As Word's equation editor sets them, a relation sign on the baseline gets one space on each side, also after a subscript (`$a=b$` → "a = b", `$m_{ef}≤20$` → "mef ≤ 20"), and so does a binary `+ − ± ∓` between two operands (`$1,2-0,5β+0,3β^{2}$` → "1,2 − 0,5β + 0,3β²"); a sign at the start, after `(`, a relation or a comma stays glued (`$x = -1$` → "x = −1"). `-` is a minus sign "−", as in display equations. `\ ` is a space and `\,` a thin space.
- `\text{…}` keeps its spaces in display equations too (`\text{trong đó}`).
- A superscript or subscript written right after a word (`thử${}^{1)}$`, a footnote mark) stays on the word; only a letter without an accent is taken into the math (`x${}_{y}$` is set as `$x_{y}$`).
- A digit written right before inline math stays glued to it: `0,1$g$` → "0,1g", `25$d$` → "25d". Write the space when the page shows one (`bằng 2 $h$`).
- A superscript lost in extraction can show up as the first character of the next line ("kN/m" then a line starting "3 …", even read as `NOTE 3 …`): put it back on the unit as a superscript, as the page shows it.

`@GRID` tables:
- The numbers after `@GRID` are the relative column widths.
- `H=n` is the number of header rows.
- One row per line, cells separated by ` | `.
- A `<` cell merges with the cell to its left; a `^` cell merges with the cell above.
- A cell starting with `L:` is left-aligned.
- A last row that is one full-width cell (`text | < | <`, usually the notes) may split across pages; other rows never split, and short tables and the last rows of long ones keep together.
- An empty cell stays empty: nothing between the two `|`.
- `{img <key> <width cm>}` as a whole cell puts the picture `ex/img/<key>.png` in it (a drawing inside a table cell).
- A cell (or a `//` part of one) that holds only one `$…$` with a fraction, root or sum, and at most a closing `.,;:`, is set as a display equation, so its fractions are full size (Word sets inline math in a cell at script size, even `\dfrac`).
- A formula number in a cell has no right tab: it follows the formula (`… // (A.7)`, a part of its own, puts it on its own line).

```
@GRID 1.6,1,1,1,1,1 H=1
**Dạng địa hình** | $c_{r}$ | $ℓ$, m | $\bar{ε}$ | $\bar{b}$ | $\bar{α}$
A | 0,15 | 198,12 | 1/8 | 0,80 | 1/9
@ENDGRID
```
