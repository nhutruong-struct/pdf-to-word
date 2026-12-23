# `standard.json`

Part of the pdf-to-word workflow. Read [`../WORKFLOW.md`](../WORKFLOW.md) sections 1–3 first.

| Key | Meaning | Example (TCVN 2737:2023) |
|---|---|---|
| `code` | Document number, used in the header and on the cover | `"TCVN 2737:2023"` |
| `file_stem` | File name when filed | `"TCVN 2737-2023"` |
| `header_title` | Title in the header | `"Tải trọng và tác động"` |
| `header_rule` | Thin line under the running header (`true` by default); `false` leaves it out | `false` (TCVN 10304:2025, at the user's request) |
| `cover_emblem`, `cover_kind` | Top line of the cover: the big letters on the left and the kind of document next to them (defaults `"T C V N"`, `"TIÊU CHUẨN QUỐC GIA"`). With `cover_emblem` `""` the kind is centred alone; `""` for both leaves the line empty. Set them as the source's cover prints them; a line the source does not print goes into part (b) | `""` and `"QUY CHUẨN KỸ THUẬT QUỐC GIA"` (QCVN 03:2022/BXD), `"TIÊU CHUẨN VIỆT NAM"` (TCVN 4453:1995) |
| `doc_subject`, `doc_author` | Word document properties Subject (default `"Tiêu chuẩn quốc gia"`) and Author / Last modified by (default empty) | `"Quy chuẩn kỹ thuật quốc gia"` |
| `cover_title`, `cover_subtitle`, `cover_title_en` | Title lines on the cover (plain text, no markup) | `"TẢI TRỌNG VÀ TÁC ĐỘNG"`, `"TIÊU CHUẨN THIẾT KẾ"`, `"Loads and Actions – Design standard"` |
| `cover_subtitle_place` | Where `cover_subtitle` goes: `"title"` (under the title, bold; default) or `"code"` (under the document number, as an edition line) | `"code"` for `"Xuất bản lần 2"` (TCVN 10304:2025) |
| `cover_place_year` | Last line of the cover | `"HÀ NỘI – 2023"` |
| `cover_national_standard_en` | Small line under the colour band (`""` if unused) | `"NATIONAL STANDARD"` |
| `foreword` | "Lời nói đầu" paragraphs, **copied verbatim**. Empty (`[]`, a source with no foreword): no "Lời nói đầu" heading and no page for it. They take the inline markup of `src.txt` (`**bold**`, `*italic*`, `$math$`); write a literal asterisk as `\*`, in JSON `"85\\*"` (gate 0 fails on a lone `*`) | |
| `foreword_in_toc` | List "Lời nói đầu" in the TOC, when the source's TOC lists it (`false` by default) | `true` |
| `toc_levels` | Heading levels in the TOC: `2` (`#`, `##`; default) or `3` (adds `###`), as the source's TOC lists them | `3` (TCVN 10304:2025) |
| `t_tab_stops` | Tab stops in cm of `@T` lines (default `[2.0, 7.0]`); `@T[3,8] …` sets them for one line | `[3.5, 9.0]` for a list of long abbreviations |
| `skip_pages` | Pages left out of the draft | `[2, 3, 4, 5]` |
| `first_body_page` | First page of body content, used by the check scripts. `extract.py` skips page 1 as the cover unless this is `1` (a source with no cover, whose body starts on page 1) | `6` |
| `page_offset` | Printed page number = PDF page + `page_offset`. Decides inner/outer margins during extraction. With no page numbers printed (TCVN 9386:2012), `gate.py 0` gives a MANUAL line instead of a value; keep the default | `1` (TCVN 5574:2018: `2`) |
| `margin_left`, `margin_right`, `mirror_margins` | Text block of the source for `extract.py`: pt from the left page edge to the text and from the text to the right edge, on an odd printed page; with `mirror_margins` (`true` by default) the even pages swap them. Defaults `56.7`, `42.6` (the A4 TCVN layout). A source with other margins gets every paragraph indented (`> `) and wrapped lines left unjoined: `gate.py 0` measures the margins and reports the values to set | `85`, `56.7`, `false` (one fixed left margin) |
| `header_y`, `footer_y` | Text above `header_y` (header) or below `footer_y` (page number) is ignored; pt coordinates on a portrait page | `50`, `788` (TCVN 5574:2018: `60`, `782`) |
| `glue_split` | Glued words specific to this standard | `{"giátrị": "giá trị"}` |
| `no_space` | Regular expressions for text that `build.py`'s spacing rules must set exactly as `src.txt` has it. The rules add a space after ")", "," and "." before a letter and around a relation sign next to inline math; a match (outside `$…$`) gets no space inside or at its edges. Use it where the source prints the text glued, checked on the page | `["\\(\\d+\\)P"]` keeps "(1)P" (TCVN 9386:2012, 664 places) |
| `table_fix` | Fixes for misread table cells | |
| `merge_figs` | Figures to merge from several pieces, by caption prefix: `{"Hình D.1": null, "Hình F.15a": "Mặt bằng"}`. The value is `null`, or the text of a label printed above the first piece where the picture must start. Sub-captions between the pieces go into the picture; legends (`LEGH`/`LEG`) and notes below stay text | |
| `landscape_tables` | Tables the source prints on landscape pages, by caption prefix. A list item groups consecutive tables into one landscape section; each table takes its continuation captions, unit line and notes with it. The caption prefix matches whole numbers only ("Bảng 1" does not match "Bảng 10") | `["Bảng 10", ["Bảng 6", "Bảng 7"]]` (TCVN 5574:2018) |
| `landscape_table_pt` | Font size of the landscape tables (`null`: the normal table size) | `9` (TCVN 5574:2018, 24 columns) |
| `max_lanes` | How many lanes (`scripts/lanes.py`) the Coordinator runs at the same time; more lanes wait for one to finish. Lower it when parallel agents hit the plan's rate limit | `3` (default), `2` |
| `gate_accept` | `qa/gate.py` exceptions checked by eye, with reasons: `{"table numbers": {"4": "reason"}, "spacing": {"Rbtb": "reason"}, "spacing source": {"(1)·P": "reason"}, "charset": {"Δt": "reason"}, "structure": {"1.1 -> 11.1": "reason"}, "equation numbers": {"B.3": "reason"}, "wraps": {"bảng 5 khi": "reason"}, "paragraphs": {"p12 Mẫu thử được lấy": "reason"}}` (a `paragraphs` key is the `[key]` at the end of a `paras.py` line, the page and first words of the source line; a `spacing` or `charset` key is the token as `spacing.py` / `charset.py` prints it; a `structure` key is "source -> docx" of one `structure.py` difference, for a heading number the user approved correcting; an `equation numbers` key is a label left out of the count on both sides; a `wraps` key is the quoted start of the line as `wraps.py` prints it; a `spacing source` key is the `[key]` at the end of a `wsdiff.py` line, the source text with · where the output differs in spacing) | Tables 4, F.10 |

There is no key for an introduction ("Lời giới thiệu") besides the foreword: put it at the top of `ex/src.txt` as `# Lời giới thiệu` and its paragraphs (verbatim), and leave its page out of `skip_pages` only if the extraction needs it (TCVN 10304:2025, p6).

To change the font, size or margins, edit `FONT`, `BODY`, `TABLE_PT`, `M_L…` (landscape pages: `LM_L…`) at the top of `scripts/build.py`.
