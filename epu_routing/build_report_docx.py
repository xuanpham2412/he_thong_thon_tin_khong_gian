"""Build the full 4-chapter academic report in DOCX format matching:
- Dàn ý báo cáo Xây dựng hệ thống tìm đường (4 chapters + front matter + conclusion/refs/appendix)
- Exact student cover & grade-sheet metadata from the user's target document
- Verified GIS curriculum citations (HTTTKG-00 .. HTTTKG-04B) from scratch/expert_gis_spec.md
- 100% self-run experimental data from epu_routing/results/ and epu_routing/report_figs/
"""

from __future__ import annotations

import csv
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
EXPORTS = ROOT / "exports"
FIGS = ROOT / "report_figs"
LOGO_PATH = Path(
    r"C:\Users\xuanc\.gemini\antigravity\brain\dd571edf-3fff-4089-9b4f-3930ac0990b9\scratch\epu_logo.png"
)
OUT_DOCX = ROOT / "BaoCao_EPU_Draft.docx"

EXP = json.loads((RESULTS / "experiment_results.json").read_text(encoding="utf-8"))
TOY = json.loads((RESULTS / "toy_graph_6nodes.json").read_text(encoding="utf-8"))
with (RESULTS / "benchmark_500.csv").open(encoding="utf-8") as f:
    BENCH_ROWS = list(csv.DictReader(f))
with (EXPORTS / "ways.csv").open(encoding="utf-8") as f:
    WAY_SAMPLE = list(csv.DictReader(f))[:6]
with (EXPORTS / "nodes.csv").open(encoding="utf-8") as f:
    NODE_SAMPLE = list(csv.DictReader(f))[:6]
with (EXPORTS / "edges.csv").open(encoding="utf-8") as f:
    EDGE_SAMPLE = list(csv.DictReader(f))[:6]

# Pure black text + light thin table grid palette
C_BLACK = RGBColor(0x00, 0x00, 0x00)
C_NAVY = C_BLACK
C_TEAL = C_BLACK
C_BLUE = C_BLACK
C_SLATE = C_BLACK
C_INK = C_BLACK
C_RED = C_BLACK

HEX_GRID = "BFBFBF"


def vf(v: float, d: int = 2) -> str:
    q = Decimal("1") if d == 0 else Decimal("1." + "0" * d)
    val = Decimal(str(v)).quantize(q, rounding=ROUND_HALF_UP)
    s = f"{val:,.{d}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def vi(v: int | float) -> str:
    return f"{int(round(v)):,}".replace(",", ".")


# ---------------- XML & OMML Helpers ----------------
def set_run_font(run, font_name: str = "Times New Roman", size_pt: float = 13.0, bold: bool = False, italic: bool = False, color: Optional[RGBColor] = None) -> None:
    run.font.name = font_name
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), font_name)
    rFonts.set(qn("w:hAnsi"), font_name)
    rFonts.set(qn("w:cs"), font_name)
    rFonts.set(qn("w:eastAsia"), font_name)
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = color


def set_cell_shading(cell, fill_hex: str) -> None:
    # Disabled per user request: no background shading inside tables
    return None


def set_cell_margins(cell, top: int = 75, bottom: int = 75, left: int = 110, right: int = 110) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    for old in tcPr.findall(qn("w:tcMar")):
        tcPr.remove(old)
    tcPr.append(
        parse_xml(
            f'<w:tcMar {nsdecls("w")}>'
            f'<w:top w:w="{top}" w:type="dxa"/><w:bottom w:w="{bottom}" w:type="dxa"/>'
            f'<w:left w:w="{left}" w:type="dxa"/><w:right w:w="{right}" w:type="dxa"/>'
            f"</w:tcMar>"
        )
    )


def set_table_borders(tbl, color: str = HEX_GRID, sz: str = "4", all_grid: bool = True) -> None:
    tblPr = tbl._tbl.tblPr
    for old in tblPr.findall(qn("w:tblBorders")):
        tblPr.remove(old)
    iv = f'<w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>' if all_grid else '<w:insideV w:val="none"/>'
    ih = f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>' if all_grid else '<w:insideH w:val="none"/>'
    tblPr.append(
        parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f"{ih}{iv}</w:tblBorders>"
        )
    )


def set_table_borders_none(tbl) -> None:
    tblPr = tbl._tbl.tblPr
    for old in tblPr.findall(qn("w:tblBorders")):
        tblPr.remove(old)
    tblPr.append(
        parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            f'<w:top w:val="none"/><w:left w:val="none"/><w:bottom w:val="none"/>'
            f'<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
            f"</w:tblBorders>"
        )
    )


def set_table_grid_cm(tbl, widths_cm: Sequence[float]) -> None:
    total_tw = sum(int(round(w * 566.929)) for w in widths_cm)
    tblPr = tbl._tbl.tblPr
    for tag in ("w:tblW", "w:tblLayout"):
        for old in tblPr.findall(qn(tag)):
            tblPr.remove(old)
    tblPr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{total_tw}" w:type="dxa"/>'))
    tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
    old_grid = tbl._tbl.find(qn("w:tblGrid"))
    if old_grid is not None:
        tbl._tbl.remove(old_grid)
    grid = OxmlElement("w:tblGrid")
    for w in widths_cm:
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(int(round(w * 566.929))))
        grid.append(gc)
    tbl._tbl.insert(1, grid)
    for row in tbl.rows:
        # Handle merged cells safely by checking gridSpan
        col_idx = 0
        for tc in row._tr.tc_lst:
            tcPr = tc.get_or_add_tcPr()
            span_el = tcPr.find(qn("w:gridSpan"))
            span = int(span_el.get(qn("w:val"))) if span_el is not None else 1
            span_w = sum(widths_cm[col_idx : col_idx + span])
            for old in tcPr.findall(qn("w:tcW")):
                tcPr.remove(old)
            tcPr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{int(round(span_w * 566.929))}" w:type="dxa"/>'))
            col_idx += span


def set_row_cant_split(row) -> None:
    row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))


def set_row_header(row) -> None:
    row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))


def add_field(p, field_code: str, placeholder: str = "", font_name: str = "Times New Roman", size_pt: float = 11.0, color: RGBColor = C_SLATE, bold: bool = False) -> None:
    r1 = p.add_run()
    set_run_font(r1, font_name, size_pt, bold, False, color)
    r1._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>'))

    r2 = p.add_run()
    set_run_font(r2, font_name, size_pt, bold, False, color)
    r2._r.append(parse_xml(f'<w:instrText {nsdecls("w")} xml:space="preserve"> {field_code} </w:instrText>'))

    r3 = p.add_run()
    r3._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>'))

    r4 = p.add_run(placeholder)
    set_run_font(r4, font_name, size_pt, bold, False, color)

    r5 = p.add_run()
    r5._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>'))


def set_pg_num_type(section, fmt: str = "decimal", start: Optional[int] = None) -> None:
    sectPr = section._sectPr
    for old in sectPr.findall(qn("w:pgNumType")):
        sectPr.remove(old)
    attrs = f'w:fmt="{fmt}"' + (f' w:start="{start}"' if start is not None else "")
    sectPr.append(parse_xml(f'<w:pgNumType {nsdecls("w")} {attrs}/>'))


# OMML builders
def mr(t: str, italic: bool = False) -> str:
    sty = '<m:rPr><m:sty m:val="p"/></m:rPr>' if not italic else ""
    safe_t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return f'<m:r>{sty}<m:t xml:space="preserve">{safe_t}</m:t></m:r>'


def mfrac(num: str, den: str) -> str:
    return f"<m:f><m:num>{num}</m:num><m:den>{den}</m:den></m:f>"


def msup(base: str, exp: str) -> str:
    return f"<m:sSup><m:e>{base}</m:e><m:sup>{exp}</m:sup></m:sSup>"


def msub(base: str, sub: str) -> str:
    return f"<m:sSub><m:e>{base}</m:e><m:sub>{sub}</m:sub></m:sSub>"


def msqrt(inner: str) -> str:
    return f'<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg/><m:e>{inner}</m:e></m:rad>'


def add_omath(doc: Document, omml_inner: str, eq_num: str = "") -> None:
    tbl = doc.add_table(rows=1, cols=2 if eq_num else 1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders_none(tbl)
    widths = [14.0, 2.0] if eq_num else [16.0]
    set_table_grid_cm(tbl, widths)
    c0 = tbl.rows[0].cells[0]
    set_cell_margins(c0, 45, 45, 40, 40)
    p = c0.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    omath_xml = (
        f'<m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" '
        f'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<m:oMath>{omml_inner}</m:oMath></m:oMathPara>"
    )
    p._p.append(parse_xml(omath_xml))
    if eq_num:
        c1 = tbl.rows[0].cells[1]
        c1.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_margins(c1, 45, 45, 10, 10)
        p1 = c1.paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r = p1.add_run(f"({eq_num})")
        set_run_font(r, "Times New Roman", 11.5, False, False, C_SLATE)
    set_row_cant_split(tbl.rows[0])
    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)


# ---------------- Report Builder ----------------
class ReportBuilder:
    def __init__(self) -> None:
        self.doc = Document()
        self.chap = 0
        self.fig_no = 0
        self.tbl_no = 0
        self.setup_styles()

    def setup_styles(self) -> None:
        st_n = self.doc.styles["Normal"]
        st_n.font.name = "Times New Roman"
        st_n.font.size = Pt(13)
        st_n.font.color.rgb = C_BLACK
        st_n.paragraph_format.line_spacing = 1.25
        st_n.paragraph_format.space_before = Pt(0)
        st_n.paragraph_format.space_after = Pt(6)
        rPr = st_n._element.get_or_add_rPr()
        rPr.append(parse_xml(f'<w:rFonts {nsdecls("w")} w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>'))

        h1 = self.doc.styles["Heading 1"]
        h1.font.name = "Times New Roman"
        h1.font.size = Pt(16)
        h1.font.bold = True
        h1.font.color.rgb = C_BLACK
        h1.paragraph_format.space_before = Pt(6)
        h1.paragraph_format.space_after = Pt(10)
        h1.paragraph_format.keep_with_next = True

        h2 = self.doc.styles["Heading 2"]
        h2.font.name = "Times New Roman"
        h2.font.size = Pt(14)
        h2.font.bold = True
        h2.font.color.rgb = C_BLACK
        h2.paragraph_format.space_before = Pt(12)
        h2.paragraph_format.space_after = Pt(5)
        h2.paragraph_format.keep_with_next = True

        h3 = self.doc.styles["Heading 3"]
        h3.font.name = "Times New Roman"
        h3.font.size = Pt(13)
        h3.font.bold = True
        h3.font.color.rgb = C_BLACK
        h3.paragraph_format.space_before = Pt(8)
        h3.paragraph_format.space_after = Pt(4)
        h3.paragraph_format.keep_with_next = True

        # Dedicated styles for automatic Figure & Table Lists + compact TOC entries
        from docx.enum.style import WD_STYLE_TYPE
        for sname in ("CaptionFig", "CaptionTbl"):
            st = self.doc.styles.add_style(sname, WD_STYLE_TYPE.PARAGRAPH)
            st.font.name = "Times New Roman"
            st.font.size = Pt(11.5)
            st.font.italic = True
            st.font.color.rgb = C_BLACK

        for toc_name, sz, bld, sp_b, sp_a in [
            ("TOC 1", 11.5, True, 4, 2),
            ("TOC 2", 11.0, False, 1, 1.5),
            ("TOC 3", 10.5, False, 0, 1),
        ]:
            try:
                tst = self.doc.styles[toc_name]
            except KeyError:
                tst = self.doc.styles.add_style(toc_name, WD_STYLE_TYPE.PARAGRAPH)
            tst.font.name = "Times New Roman"
            tst.font.size = Pt(sz)
            tst.font.bold = bld
            tst.font.color.rgb = C_BLACK
            tst.paragraph_format.line_spacing = 1.15
            tst.paragraph_format.space_before = Pt(sp_b)
            tst.paragraph_format.space_after = Pt(sp_a)

    def configure_section(self, sec, add_hf: bool = False, header_text: str = "", page_fmt: Optional[str] = None, page_start: Optional[int] = None) -> None:
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.left_margin = Cm(3.0)
        sec.right_margin = Cm(2.0)
        sec.top_margin = Cm(2.2)
        sec.bottom_margin = Cm(2.2)
        sec.header_distance = Cm(1.1)
        sec.footer_distance = Cm(1.1)
        sec.header.is_linked_to_previous = False
        sec.footer.is_linked_to_previous = False

        if page_fmt is not None:
            set_pg_num_type(sec, fmt=page_fmt, start=page_start)

        if add_hf:
            # Remove all header/footer text and lines; keep only centered bare page number in footer
            fp = sec.footer.paragraphs[0]
            fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_field(fp, "PAGE", "1", "Times New Roman", 12.0, C_BLACK, False)

    def p(self, text: str = "", bold_prefix: str = "", align=WD_ALIGN_PARAGRAPH.JUSTIFY, size_pt: float = 13.0, italic: bool = False, space_after: float = 6.0, indent: bool = True):
        par = self.doc.add_paragraph()
        par.alignment = align
        par.paragraph_format.line_spacing = 1.25
        par.paragraph_format.space_before = Pt(0)
        par.paragraph_format.space_after = Pt(space_after)
        if indent and (text or bold_prefix) and align in (WD_ALIGN_PARAGRAPH.JUSTIFY, WD_ALIGN_PARAGRAPH.LEFT):
            par.paragraph_format.first_line_indent = Cm(1.27)
        if bold_prefix:
            rb = par.add_run(bold_prefix)
            set_run_font(rb, "Times New Roman", size_pt, True, italic, C_BLACK)
        if text:
            r = par.add_run(text)
            set_run_font(r, "Times New Roman", size_pt, False, italic, C_BLACK)
        return par

    def bullet(self, lead_bold: str, body: str) -> None:
        par = self.doc.add_paragraph()
        par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        par.paragraph_format.left_indent = Cm(1.77)
        par.paragraph_format.first_line_indent = Cm(-0.5)
        par.paragraph_format.line_spacing = 1.25
        par.paragraph_format.space_after = Pt(4.5)
        rb0 = par.add_run("-  ")
        set_run_font(rb0, "Times New Roman", 13.0, False, False, C_BLACK)
        if lead_bold:
            rb = par.add_run(lead_bold)
            set_run_font(rb, "Times New Roman", 13.0, True, False, C_BLACK)
        r = par.add_run(body)
        set_run_font(r, "Times New Roman", 13.0, False, False, C_BLACK)

    def callout(self, title: str, text: str, warn: bool = False) -> None:
        self.p(text, bold_prefix=title + " ", align=WD_ALIGN_PARAGRAPH.JUSTIFY, size_pt=13.0, space_after=6.0, indent=True)

    def code_block(self, caption: str, code_text: str) -> None:
        if caption:
            pc = self.doc.add_paragraph()
            pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pc.paragraph_format.space_before = Pt(4)
            pc.paragraph_format.space_after = Pt(3)
            pc.paragraph_format.keep_with_next = True
            rc = pc.add_run(caption)
            set_run_font(rc, "Times New Roman", 12.0, True, True, C_BLACK)
        tbl = self.doc.add_table(rows=1, cols=1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        set_table_grid_cm(tbl, [16.0])
        cell = tbl.rows[0].cells[0]
        set_cell_margins(cell, 80, 80, 120, 120)
        set_table_borders(tbl, HEX_GRID, "4", all_grid=False)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.line_spacing = 1.12
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(code_text.rstrip())
        set_run_font(r, "Consolas", 9.0, False, False, C_BLACK)
        self.p("", space_after=4.0, indent=False)

    def front_heading(self, title: str, page_break: bool = True) -> None:
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.page_break_before = page_break
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(10)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(title)
        set_run_font(r, "Times New Roman", 15.0, True, False, C_BLACK)

    def chapter(self, ch_num: int, title: str, first_after_section_break: bool = False) -> None:
        self.chap = ch_num
        self.fig_no = 0
        self.tbl_no = 0
        p = self.doc.add_paragraph(style="Heading 1")
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.page_break_before = (ch_num > 1 and not first_after_section_break)
        r = p.add_run(f"CHƯƠNG {ch_num}. {title.upper()}")
        set_run_font(r, "Times New Roman", 15.5, True, False, C_BLACK)

    def unnumbered_chapter(self, title: str) -> None:
        p = self.doc.add_paragraph(style="Heading 1")
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.page_break_before = True
        r = p.add_run(title.upper())
        set_run_font(r, "Times New Roman", 15.5, True, False, C_BLACK)

    def h2(self, text: str) -> None:
        p = self.doc.add_paragraph(style="Heading 2")
        r = p.add_run(text)
        set_run_font(r, "Times New Roman", 13.5, True, False, C_BLACK)

    def h3(self, text: str) -> None:
        p = self.doc.add_paragraph(style="Heading 3")
        r = p.add_run(text)
        set_run_font(r, "Times New Roman", 13.0, True, False, C_BLACK)

    def add_figure(self, img_name: str, caption: str, width_cm: float = 15.6) -> str:
        self.fig_no += 1
        label = f"Hình {self.chap}.{self.fig_no}"
        p_img = self.doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(6)
        p_img.paragraph_format.space_after = Pt(3)
        p_img.paragraph_format.keep_with_next = True
        p_img.add_run().add_picture(str(FIGS / img_name), width=Cm(width_cm))

        p_cap = self.doc.add_paragraph(style="CaptionFig")
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_before = Pt(0)
        p_cap.paragraph_format.space_after = Pt(8)
        r1 = p_cap.add_run(f"{label}: ")
        set_run_font(r1, "Times New Roman", 11.5, True, True, C_BLACK)
        r2 = p_cap.add_run(caption)
        set_run_font(r2, "Times New Roman", 11.5, False, True, C_BLACK)
        return label

    def add_table(self, caption: Optional[str], headers: Sequence[str], rows: Sequence[Sequence[str]], widths_cm: Sequence[float], align_cols: Optional[Sequence[int]] = None, font_pt: float = 11.0, ch_prefix: Optional[int] = None) -> str:
        label = ""
        if caption is not None:
            self.tbl_no += 1
            ch = self.chap if ch_prefix is None else ch_prefix
            label = f"Bảng {ch}.{self.tbl_no}"

            p_cap = self.doc.add_paragraph(style="CaptionTbl")
            p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_cap.paragraph_format.space_before = Pt(6)
            p_cap.paragraph_format.space_after = Pt(3)
            p_cap.paragraph_format.keep_with_next = True
            r1 = p_cap.add_run(f"{label}: ")
            set_run_font(r1, "Times New Roman", 11.5, True, True, C_BLACK)
            r2 = p_cap.add_run(caption)
            set_run_font(r2, "Times New Roman", 11.5, False, True, C_BLACK)

        tbl = self.doc.add_table(rows=1 + len(rows), cols=len(headers))
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        set_table_borders(tbl, HEX_GRID, "4", all_grid=True)
        set_table_grid_cm(tbl, widths_cm)

        # Header row (no background fill, pure black bold text, keep_with_next)
        hdr_row = tbl.rows[0]
        set_row_header(hdr_row)
        set_row_cant_split(hdr_row)
        for ci, htxt in enumerate(headers):
            c = hdr_row.cells[ci]
            set_cell_margins(c, 75, 75, 85, 85)
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            cp = c.paragraphs[0]
            cp.alignment = align_cols[ci] if align_cols else WD_ALIGN_PARAGRAPH.CENTER
            cp.paragraph_format.space_before = Pt(0)
            cp.paragraph_format.space_after = Pt(0)
            cp.paragraph_format.line_spacing = 1.15
            cp.paragraph_format.keep_with_next = True
            rh = cp.add_run(htxt)
            set_run_font(rh, "Times New Roman", font_pt, True, False, C_BLACK)

        # Body rows (no background fill, pure black text)
        for ri, row_data in enumerate(rows):
            r = tbl.rows[ri + 1]
            set_row_cant_split(r)
            for ci, val in enumerate(row_data):
                c = r.cells[ci]
                set_cell_margins(c, 60, 60, 85, 85)
                c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                cp = c.paragraphs[0]
                cp.alignment = align_cols[ci] if align_cols else WD_ALIGN_PARAGRAPH.LEFT
                cp.paragraph_format.space_before = Pt(0)
                cp.paragraph_format.space_after = Pt(0)
                cp.paragraph_format.line_spacing = 1.15
                rv = cp.add_run(str(val))
                set_run_font(rv, "Times New Roman", font_pt, False, False, C_BLACK)

        self.p("", space_after=4.0, indent=False)
        return label


# ---------------- Section Writers ----------------
def build_front_matter(rb: ReportBuilder) -> None:
    doc = rb.doc
    sec0 = doc.sections[0]
    rb.configure_section(sec0, add_hf=False)

    # ---- PAGE 1: COVER PAGE ----
    def center_line(txt: str, size_pt: float, bold: bool = False, italic: bool = False, space_after: float = 4.0, color: RGBColor = C_INK):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = 1.18
        r = p.add_run(txt)
        set_run_font(r, "Times New Roman", size_pt, bold, italic, color)
        return p

    center_line("BỘ CÔNG THƯƠNG", 14.0, False, False, 2.0)
    center_line("TRƯỜNG ĐẠI HỌC ĐIỆN LỰC", 16.0, True, False, 2.0, C_NAVY)
    center_line("KHOA ĐIỆN TOÁN VÀ CÔNG NGHỆ SỐ NĂNG LƯỢNG", 14.0, True, False, 14.0, C_TEAL)

    if LOGO_PATH.exists():
        p_logo = doc.add_paragraph()
        p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_logo.paragraph_format.space_after = Pt(14)
        p_logo.add_run().add_picture(str(LOGO_PATH), width=Cm(3.6))

    center_line("BÁO CÁO KẾT THÚC HỌC PHẦN", 18.0, True, False, 4.0, C_NAVY)
    center_line("HỆ THỐNG THÔNG TIN KHÔNG GIAN", 18.0, True, False, 14.0, C_NAVY)
    center_line("ĐỀ TÀI: XÂY DỰNG HỆ THỐNG TÌM ĐƯỜNG TRÊN DỮ LIỆU OPENSTREETMAP", 14.5, True, False, 4.0, C_TEAL)
    center_line("(Thực nghiệm và kiểm chứng BFS, Dijkstra, A* trên mạng đường khu vực Trường Đại học Điện lực)", 12.5, False, True, 22.0, C_SLATE)

    # Clean 2-column borderless metadata table for perfect alignment
    meta_tbl = doc.add_table(rows=7, cols=2)
    meta_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders_none(meta_tbl)
    set_table_grid_cm(meta_tbl, [5.6, 9.6])
    meta_rows = [
        ("Giảng viên hướng dẫn:", "TS. Đào Nam Anh"),
        ("Sinh viên thực hiện:", "Phạm Văn Xuân – 23810310450"),
        ("", "Trần Lợi Nhân – 23810310318"),
        ("", "Lê Trung Sơn – 23810310352"),
        ("Chuyên ngành:", "Công nghệ phần mềm"),
        ("Lớp:", "D18CNPM5"),
        ("Khóa:", "2023 – 2027"),
    ]
    for ri, (k, v) in enumerate(meta_rows):
        row = meta_tbl.rows[ri]
        set_row_cant_split(row)
        c0, c1 = row.cells[0], row.cells[1]
        set_cell_margins(c0, 35, 35, 40, 40)
        set_cell_margins(c1, 35, 35, 40, 40)
        p0 = c0.paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p0.paragraph_format.space_after = Pt(0)
        rk = p0.add_run(k)
        set_run_font(rk, "Times New Roman", 13.5, True, False, C_INK)

        p1 = c1.paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p1.paragraph_format.space_after = Pt(0)
        rv = p1.add_run(v)
        set_run_font(rv, "Times New Roman", 13.5, ri == 0, False, C_INK)

    for _ in range(3):
        center_line("", 13.0, space_after=8.0)
    center_line("Hà Nội, ngày 24 tháng 12 năm 2026", 13.5, False, True, 0.0, C_INK)

    # ---- SECTION 2: FRONT MATTER (Roman numerals starting at i) ----
    sec1 = doc.add_section(WD_SECTION.NEW_PAGE)
    rb.configure_section(
        sec1,
        add_hf=True,
        header_text="Học phần Hệ thống thông tin không gian  ·  Phần mở đầu",
        page_fmt="lowerRoman",
        page_start=1,
    )

    # 1. PHIẾU CHẤM ĐIỂM & NHẬN XÉT CỦA GIẢNG VIÊN
    rb.front_heading("PHIẾU CHẤM ĐIỂM VÀ NHẬN XÉT CỦA GIẢNG VIÊN", page_break=False)
    rb.p("Học phần: Hệ thống thông tin không gian  |  Lớp: D18CNPM5  |  GVHD: TS. Đào Nam Anh", align=WD_ALIGN_PARAGRAPH.CENTER, size_pt=12.0, italic=True, space_after=8.0, indent=False)

    # Table 1: Students & Task assignment
    t_sv = doc.add_table(rows=4, cols=5)
    t_sv.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t_sv, HEX_GRID, "4", all_grid=True)
    set_table_grid_cm(t_sv, [1.2, 4.6, 5.8, 2.0, 2.4])
    hdr_sv = ["STT", "Họ và tên sinh viên / MSV", "Nội dung thực hiện", "Điểm", "Chữ ký"]
    set_row_header(t_sv.rows[0])
    set_row_cant_split(t_sv.rows[0])
    for ci, htxt in enumerate(hdr_sv):
        c = t_sv.rows[0].cells[ci]
        set_cell_margins(c, 70, 70, 60, 60)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(htxt)
        set_run_font(r, "Times New Roman", 11.5, True, False, C_BLACK)

    sv_rows = [
        ("1", "Phạm Văn Xuân\nMSV: 23810310450", "Chương 1–2 (cơ sở không gian, hệ quy chiếu, mô hình dữ liệu), phân tích slide 01A–04B, điều phối thực nghiệm.", "", ""),
        ("2", "Trần Lợi Nhân\nMSV: 23810310318", "Chương 3 & lõi thuật toán Python (BFS, Dijkstra, A*, Haversine, ví dụ 6 nút, kiểm chứng NetworkX 500 cặp).", "", ""),
        ("3", "Lê Trung Sơn\nMSV: 23810310352", "Chương 4 (tiền xử lý OSM, CSDL SQLite 3NF, giao diện Web bản đồ, snap điểm bấm, kịch bản kiểm thử Playwright).", "", ""),
    ]
    for ri, rd in enumerate(sv_rows, start=1):
        row = t_sv.rows[ri]
        set_row_cant_split(row)
        for ci, val in enumerate(rd):
            c = row.cells[ci]
            set_cell_margins(c, 80, 80, 75, 75)
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = c.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if ci in (0, 3, 4) else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            r = p.add_run(val)
            set_run_font(r, "Times New Roman", 11.0, ci == 1, False, C_BLACK)

    rb.p("", space_after=8.0, indent=False)

    # Table 2: Lecturer grading & comments
    t_gv = doc.add_table(rows=4, cols=3)
    t_gv.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(t_gv, HEX_GRID, "4", all_grid=True)
    set_table_grid_cm(t_gv, [5.5, 4.0, 6.5])
    hdr_gv = ["Họ và tên giảng viên chấm", "Chữ ký", "Nhận xét chi tiết"]
    set_row_header(t_gv.rows[0])
    for ci, htxt in enumerate(hdr_gv):
        c = t_gv.rows[0].cells[ci]
        set_cell_margins(c, 70, 70, 70, 70)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(htxt)
        set_run_font(r, "Times New Roman", 11.5, True, False, C_BLACK)
    for ri, label in enumerate(["Giảng viên chấm 1:", "Giảng viên chấm 2:"], start=1):
        row = t_gv.rows[ri]
        c0 = row.cells[0]
        set_cell_margins(c0, 140, 140, 80, 80)
        p = c0.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(label)
        set_run_font(r, "Times New Roman", 11.5, True, False, C_BLACK)
        for ci in (1, 2):
            set_cell_margins(row.cells[ci], 140, 140, 80, 80)
    # Row 3 merged for general comments
    c_m = t_gv.rows[3].cells[0].merge(t_gv.rows[3].cells[2])
    set_cell_margins(c_m, 100, 180, 90, 90)
    pm = c_m.paragraphs[0]
    pm.paragraph_format.space_after = Pt(0)
    rm = pm.add_run("Nhận xét chung của giảng viên hướng dẫn:\n\n\n")
    set_run_font(rm, "Times New Roman", 11.5, True, False, C_BLACK)

    # 2. MỤC LỤC, DANH MỤC HÌNH, DANH MỤC BẢNG
    rb.front_heading("MỤC LỤC", page_break=True)
    p_toc = doc.add_paragraph()
    p_toc.paragraph_format.space_after = Pt(6)
    add_field(p_toc, 'TOC \\o "1-3" \\h \\z \\u', "[Nhấn chuột phải → Update Field để cập nhật Mục lục]", "Times New Roman", 12.0, C_BLACK, False)

    rb.front_heading("DANH MỤC HÌNH ẢNH", page_break=True)
    p_lof = doc.add_paragraph()
    p_lof.paragraph_format.space_after = Pt(6)
    add_field(p_lof, 'TOC \\h \\z \\t "CaptionFig,1"', "[Danh mục hình ảnh tự động — cập nhật cùng Mục lục]", "Times New Roman", 12.0, C_BLACK, False)

    rb.front_heading("DANH MỤC BẢNG BIỂU", page_break=True)
    p_lot = doc.add_paragraph()
    p_lot.paragraph_format.space_after = Pt(6)
    add_field(p_lot, 'TOC \\h \\z \\t "CaptionTbl,1"', "[Danh mục bảng biểu tự động — cập nhật cùng Mục lục]", "Times New Roman", 11.0, C_BLACK, False)

    # 3. DANH MỤC TỪ VIẾT TẮT (không đặt tên bảng 0.3)
    rb.front_heading("DANH MỤC TỪ VIẾT TẮT VÀ KÝ HIỆU", page_break=True)
    rb.add_table(
        None,
        ["Ký hiệu / Viết tắt", "Tên đầy đủ", "Ý nghĩa trong đề tài"],
        [
            ["3NF / BCNF", "Third / Boyce–Codd Normal Form", "Các dạng chuẩn hóa cơ sở dữ liệu quan hệ (loại bỏ phụ thuộc bắc cầu)"],
            ["A*", "A-Star Search Algorithm", "Thuật toán tìm đường có thông tin dùng hàm f(n) = g(n) + h(n)"],
            ["BFS", "Breadth-First Search", "Tìm kiếm theo chiều rộng (tối ưu số cung, dùng làm đối chứng)"],
            ["CSDL", "Cơ sở dữ liệu", "Hệ thống bảng lưu trữ không gian và thuộc tính (SQLite)"],
            ["ECEF", "Earth-Centered, Earth-Fixed", "Hệ tọa độ Descartes địa tâm 3 chiều (O, X, Y, Z) chuẩn bàn tay phải"],
            ["GIS / HTTTKG", "Geographic Information System", "Hệ thống thông tin địa lý / Hệ thống thông tin không gian"],
            ["Haversine", "Haversine Formula", "Công thức tính khoảng cách cung tròn lớn trên mặt cầu (R = 6.371.000 m)"],
            ["MSL", "Mean Sea Level", "Mực nước biển trung bình yên tĩnh xác định mặt Geoid"],
            ["ODbL 1.0", "Open Database License 1.0", "Giấy phép dữ liệu mở của cộng đồng OpenStreetMap"],
            ["OSM", "OpenStreetMap", "Cơ sở dữ liệu bản đồ đường phố mở toàn cầu định dạng XML (Node, Way, Relation)"],
            ["SCC / WCC", "Strongly / Weakly Connected Component", "Thành phần liên thông mạnh / Thành phần liên thông yếu trên đồ thị"],
            ["UTM", "Universal Transverse Mercator", "Hệ lưới chiếu hình trụ ngang cắt đồng góc (Hà Nội thuộc múi 48N)"],
            ["VN-2000", "Hệ quy chiếu Quốc gia Việt Nam", "Hệ quy chiếu dùng Ellipsoid WGS-84, lưới chiếu UTM múi 3° (k₀ = 0,9999) và 6°"],
            ["WGS-84", "World Geodetic System 1984", "Hệ trắc địa thế giới chuẩn GPS và OSM (a = 6.378.137 m, 1/f = 298,257223563)"],
        ],
        [3.2, 5.2, 7.6],
        align_cols=[WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        font_pt=10.5,
        ch_prefix=0,
    )


def build_chapter_1(rb: ReportBuilder) -> None:
    sec2 = rb.doc.add_section(WD_SECTION.NEW_PAGE)
    rb.configure_section(
        sec2,
        add_hf=True,
        header_text="Học phần Hệ thống thông tin không gian  ·  Trường Đại học Điện lực",
        page_fmt="decimal",
        page_start=1,
    )
    rb.chapter(1, "Tổng quan đề tài", first_after_section_break=True)

    # 1.1
    rb.h2("1.1. Đặt vấn đề: Khoảng cách chim bay và đường đi thực tế")
    rb.p(
        "Trong đời sống đô thị hàng ngày, người tham gia giao thông thường ước lượng độ gần xa giữa hai địa điểm theo đường thẳng nhìn thấy trên bản đồ — "
        "tức khoảng cách chim bay (trắc địa nối trực tiếp hai điểm). Tuy nhiên, khi di chuyển thực tế bằng phương tiện đường bộ, khoảng cách thực đi "
        "thường lớn hơn rất nhiều so với đường chim bay do bốn nguyên nhân mang bản chất không gian và giao thông: "
        "(i) phương tiện chỉ được phép di chuyển dọc theo mạng lưới đường bộ hiện hữu chứ không thể đi xuyên qua khối công trình, hồ nước hay khuôn viên khép kín; "
        "(ii) hệ thống đường một chiều và dải phân cách cứng tại các đại lộ lớn buộc xe phải đi hết đoạn mới được quay đầu; "
        "(iii) các ngõ cụt hoặc ranh giới vùng trích xuất làm đứt đoạn kết nối ở một hướng lưu thông; và "
        "(iv) đường phố thực tế có hình dạng cong hoặc gấp khúc với nhiều nút giao khác cấp."
    )
    rb.p(
        "Khảo sát trực tiếp trên mạng đường thực khu vực xung quanh Trường Đại học Điện lực (235 Hoàng Quốc Việt, quận Cầu Giấy, Hà Nội) minh họa rõ hiện tượng này. "
        "Từ cổng Trường Đại học Điện lực tới Trường Cao đẳng Du lịch Hà Nội ở phía Tây trên cùng trục đường Hoàng Quốc Việt, khoảng cách chim bay chỉ là 138,3 m (3 đoạn cung). "
        "Ở chiều thuận (Đông → Tây trên làn phía Bắc), lộ trình đúng bằng 138,3 m. Nhưng khi đảo ngược chiều về từ Cao đẳng Du lịch quay lại Đại học Điện lực, dải phân cách giữa đường Hoàng Quốc Việt "
        "cùng quy định một chiều từng làn khiến phương tiện không thể băng ngang sang làn đối diện mà buộc phải chạy tiếp về nút giao Phạm Văn Đồng để quay đầu, tạo thành lộ trình dài 996,1 m (19 đoạn cung) — gấp 7,20 lần đường chim bay. "
        "Tương tự, từ Đại học Điện lực tới Chợ Nghĩa Tân có khoảng cách chim bay 897,6 m, nhưng tuyến đường bộ ngắn nhất theo mét là 1.863,3 m (30 đoạn), còn tuyến ít giao lộ nhất theo thuật toán BFS không trọng số lại lên tới 2.330,8 m (25 đoạn), dài hơn tối ưu +467,5 m (Hình 1.1)."
    )
    rb.p(
        "Từ thực tiễn đó, việc xây dựng một hệ thống tìm đường trên dữ liệu bản đồ số thực OpenStreetMap (OSM) đòi hỏi phải xử lý đồng thời cả hai phương diện: "
        "mô hình hóa chính xác hình học không gian – tô pô mạng lưới giao thông (cung có hướng, giao lộ, tọa độ trắc địa) và triển khai đúng đắn các thuật toán tìm đường tối ưu trên đồ thị có hướng."
    )
    rb.add_figure(
        "fig_1_1_problem_and_gis_cycle.png",
        "Đặt vấn đề trên dữ liệu thực khu vực Trường ĐH Điện lực (a) và ánh xạ 4 chức năng GIS của Stan Aronoff vào hệ thống tìm đường (b).",
    )

    # 1.2
    rb.h2("1.2. Mục tiêu, đối tượng, phạm vi khu vực và phương tiện")
    rb.p("Để giải quyết bài toán đặt ra một cách có hệ thống và bám sát chuẩn kiến thức học phần Hệ thống thông tin không gian, đề tài xác định các mục tiêu, đối tượng và phạm vi cụ thể như sau (tổng hợp tại Bảng 1.1):")
    rb.bullet("Mục tiêu về lý thuyết GIS: ", "Hệ thống hóa đầy đủ nền tảng không gian gồm mô hình Trái Đất (Geoid, Ellipsoid, WGS-84), phép chiếu UTM / hệ quy chiếu VN-2000, công thức đo khoảng cách Haversine, đối chiếu Vector – Raster, cấu trúc Topology cung–nút và chuẩn hóa CSDL quan hệ theo bộ bài giảng HTTTKG chương 1–4.")
    rb.bullet("Mục tiêu về thuật toán và kỹ thuật phần mềm: ", "Tự cài đặt sạch sẽ bằng Python bộ tiền xử lý OSM XML, lưu trữ SQLite 3NF (Way, Node, Edge), thuật toán gắn điểm bấm chuột vào nút gần nhất (snap-to-node) và ba thuật toán tìm đường BFS, Dijkstra, A* (heuristic Haversine), kết hợp giao diện bản đồ Web tương tác trực quan.")
    rb.bullet("Mục tiêu thực nghiệm và kiểm chứng: ", "Tự chạy toàn bộ kịch bản kiểm thử đại diện và kiểm chứng chéo 500 cặp điểm ngẫu nhiên với thư viện chuẩn NetworkX để bảo đảm sai số thuật toán bằng 0 và cung cấp số liệu đo định lượng tin cậy.")

    rb.add_table(
        "Xác định đối tượng, phạm vi không gian và phạm vi phương tiện của hệ thống",
        ["Hạng mục", "Mô tả phạm vi áp dụng trong đề tài"],
        [
            ["Đối tượng nghiên cứu", "Mạng lưới giao thông đường bộ trích xuất từ dữ liệu OpenStreetMap (XML API v0.6), chuẩn hóa thành đồ thị có hướng có trọng số G = (V, E, w) và CSDL quan hệ 3NF."],
            ["Phạm vi khu vực địa lý", "Khu vực Trường Đại học Điện lực – Hoàng Quốc Việt – Nghĩa Đô – Nghĩa Tân (quận Cầu Giấy, Hà Nội), giới hạn tọa độ WGS-84: vĩ độ 21,041°B – 21,051°B; kinh độ 105,781°Đ – 105,794°Đ (diện tích 1,5001 km², tải ngày 24/12/2026)."],
            ["Phạm vi phương tiện", "Phương tiện cơ giới đường bộ thông thường trên mạng đường đô thị (chủ yếu ô tô / xe máy tuân thủ biển oneway chuẩn): giữ 9 cấp đường (primary, secondary, tertiary, residential, unclassified, living_street, các nhánh *_link) và ngõ service có tên; loại cao tốc trên cao Vành đai 3 (motorway), lối đi bộ (footway/steps), bãi đỗ và đường nội bộ access=private/no."],
            ["Giới hạn bài toán", "Sử dụng dữ liệu tĩnh theo trạng thái OSM tại thời điểm trích xuất; chưa mô phỏng ùn tắc giao thông thời gian thực, chu kỳ đèn tín hiệu và các quan hệ cấm rẽ theo khung giờ."],
        ],
        [4.2, 11.8],
        align_cols=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        font_pt=11.0,
    )

    # 1.3
    rb.h2("1.3. Câu hỏi nghiên cứu")
    rb.p("Nhằm định hướng rõ cho toàn bộ quá trình thiết kế thực nghiệm ở Chương 4 và phần Kết luận, đề tài đặt ra ba câu hỏi nghiên cứu trọng tâm (Q1–Q3) được trình bày trong Bảng 1.2 để làm thước đo kiểm chứng định lượng:")
    rb.add_table(
        "Ba câu hỏi nghiên cứu và tiêu chí đo lường kiểm chứng tại Chương 4",
        ["Mã", "Câu hỏi nghiên cứu", "Phương pháp & chỉ số kiểm chứng ở Chương 4"],
        [
            ["Q1", "Thuật toán A* (dùng heuristic Haversine) có cho cùng độ dài đường đi ngắn nhất với Dijkstra và xét ít nút hơn không?", "Kiểm chứng điều kiện nhất quán của Haversine (57.750 phép thử); đối chiếu sai số độ dài tối đa với NetworkX (500 cặp ngẫu nhiên); so sánh số nút đã xét trung bình và thời gian chạy giữa A* và Dijkstra."],
            ["Q2", "Đường đi có ít đoạn cung nhất (tìm bằng BFS không trọng số) có phải là đường đi ngắn nhất theo chiều dài mét không?", "Chạy đối chứng BFS với Dijkstra/A* trên 500 cặp ngẫu nhiên và các kịch bản thực tế (như S3, S6, S7); thống kê tỷ lệ % cặp mà BFS đi dài hơn tối ưu, độ lệch trung bình và độ lệch cực đại (m)."],
            ["Q3", "Đường một chiều làm lộ trình tìm đường thay đổi như thế nào trên mạng giao thông thực tế?", "Thử nghiệm hoán đổi chiều đi A ↔ B trên tuyến phân tách làn một chiều (ĐH Điện lực ↔ CĐ Du lịch trên Hoàng Quốc Việt) và phân tích thành phần liên thông mạnh SCC để chỉ ra hiện tượng đi vòng hoặc không có đường đi."],
        ],
        [1.2, 6.8, 8.0],
        align_cols=[WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        font_pt=11.0,
    )

    # 1.4
    rb.h2("1.4. Khái niệm GIS, thông tin địa lý và các chức năng cốt lõi")
    rb.p(
        "Theo giáo trình Hệ thống thông tin không gian [1] (HTTTKG-01A, tr. 11), thông tin địa lý (Geographic Information) là những thông tin về các thực thể tồn tại tại một vị trí xác định trên bề mặt Trái Đất vào một thời điểm cụ thể. "
        "Thông tin địa lý luôn gồm ba thành phần gắn kết: (1) dữ liệu không gian mô tả vị trí tọa độ, hình dạng và quan hệ kết nối; (2) dữ liệu thuộc tính mô tả đặc trưng chuyên đề như tên phố, cấp đường, quy định một chiều; và (3) dữ liệu thời gian phản ánh thời điểm thu thập hoặc trạng thái hiệu lực. "
        "Điểm mấu chốt cần phân biệt theo [1] (HTTTKG-01A, tr. 12) là bản đồ chỉ là một hình thức biểu diễn trực quan của thông tin địa lý chứ bản thân nó không phải là dữ liệu: trong hệ thống tìm đường, các thuật toán làm việc trực tiếp trên cơ sở dữ liệu số (bảng nút và cung có hướng), còn bản đồ nền trên trình duyệt chỉ đảm nhiệm phần hiển thị."
    )
    rb.p(
        "Khái niệm Hệ thống thông tin địa lý (GIS) được tiếp cận từ nhiều góc độ bổ trợ nhau ([1], HTTTKG-01A, tr. 14–20). Theo Star và Estes (1990, trích lại trong [1] tr. 18), GIS là một hệ thống gồm hệ cơ sở dữ liệu chứa các dữ liệu có tham chiếu không gian cùng một tập các thuật toán để thao tác trên dữ liệu đó — định nghĩa này phản ánh trực tiếp bản chất đồ án gồm CSDL tọa độ đường bộ kết hợp tập thuật toán tìm đường. "
        "Bổ sung cho góc nhìn đó, Dueker (1979, trích lại trong [1] tr. 19) nhấn mạnh cách máy tính biểu diễn thực thể thế giới thực dưới dạng điểm, đường, vùng; còn Burrough (1986, trích lại trong [1] tr. 15) và Goodchild (1992, trích lại trong [1] tr. 21–24) đặt GIS trong mối giao thoa liên ngành giữa Khoa học địa lý, Khoa học máy tính và Toán học (GIScience)."
    )
    rb.p(
        "Về mặt vận hành, Stan Aronoff (1993) [5] (HTTTKG-01A, tr. 17) khái quát hệ thống GIS thành bốn nhóm chức năng cốt lõi liên hoàn, đồng thời chịu chi phối bởi chu trình tuần hoàn dữ liệu và hai tiêu chuẩn đánh giá chất lượng là độ chính xác và tính thời gian thực ([1], HTTTKG-01A, tr. 25–28). Bảng 1.3 tổng hợp ánh xạ bốn chức năng này vào hệ thống tìm đường của đề tài."
    )
    rb.add_table(
        "Ánh xạ bốn chức năng cốt lõi của GIS (Stan Aronoff, 1993; Slide HTTTKG-01A tr. 17) vào hệ thống",
        ["Nhóm chức năng GIS", "Vai trò lý thuyết (HTTTKG-01A tr. 17, 25–28)", "Hiện thực hóa trong hệ thống tìm đường OSM"],
        [
            ["1. Nhập dữ liệu\n(Data Input)", "Thu thập, số hóa thực thể địa lý thành dữ liệu không gian – thuộc tính; kiểm soát độ chính xác và mốc thời gian.", "Đọc tệp XML epu_area.osm (18.528 node, 1.046 highway ways, ngày 24/12/2026); lọc cấp đường hợp lệ và nhận tọa độ người dùng bấm."],
            ["2. Lưu trữ & Quản lý\n(Data Management)", "Tổ chức dữ liệu vào CSDL có cấu trúc khoa học phục vụ truy xuất nhanh, tránh dư thừa và dị thường cập nhật.", "Chuẩn hóa CSDL SQLite 3NF/BCNF gồm 3 bảng Way, Node, Edge kèm khóa ngoại và chỉ mục lat/lon; xuất CSV và JSON."],
            ["3. Gia công & Phân tích\n(Analysis)", "Xây dựng quan hệ không gian, chuyển đổi hệ quy chiếu, tính đo lường hình học và chạy giải thuật chuyên sâu.", "Tách way tại giao lộ, lập đồ thị có hướng 487 nút / 1.155 cung, tính trọng số Haversine, snap điểm–điểm và chạy BFS, Dijkstra, A*."],
            ["4. Xuất & Hiển thị\n(Output & Display)", "Trình bày kết quả phân tích dưới dạng bản đồ chuyên đề, bảng số liệu và báo cáo hỗ trợ ra quyết định.", "Hiển thị bản đồ Web Canvas với lớp đường, mũi tên một chiều, tuyến tối ưu, nút đã xét và bảng so sánh thông số theo thời gian thực."],
        ],
        [3.6, 5.8, 6.6],
        align_cols=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        font_pt=10.5,
    )


def build_chapter_2(rb: ReportBuilder) -> None:
    rb.chapter(2, "Cơ sở không gian và mô hình dữ liệu")

    # 2.1
    rb.h2("2.1. Geoid, Ellipsoid, WGS-84, kinh độ và vĩ độ")
    rb.p(
        "Để gán tọa độ số học cho các giao lộ và tuyến đường trên Trái Đất, bước đầu tiên trong GIS là lựa chọn mô hình hình học xấp xỉ bề mặt Trái Đất và xác lập hệ tọa độ trên mô hình đó (HTTTKG-02A, tr. 6). "
        "Do địa hình tự nhiên lồi lõm phức tạp, trắc địa học định nghĩa mặt Geoid là mặt đẳng thế trọng lực trùng với mặt nước biển trung bình yên tĩnh (MSL) kéo dài tưởng tượng xuyên qua các lục địa, sao cho pháp tuyến tại mọi điểm luôn trùng phương dây dọi (HTTTKG-02A, tr. 7). "
        "Tuy phản ánh sát hình dạng vật lý Trái Đất nhất, Geoid lại là mặt bất quy tắc do phân bố khối lượng trong lòng Trái Đất không đồng đều nên không thể biểu diễn bằng công thức giải tích đơn giản (HTTTKG-02A, tr. 8, 17)."
    )
    rb.p(
        "Vì vậy, tính toán bản đồ sử dụng mặt Ellipsoid tròn xoay tạo thành khi quay một hình ellipse quanh trục cực (trục quay Trái Đất). Theo HTTTKG-02A (tr. 10), mô hình hình cầu chỉ chấp nhận được cho bản đồ tỷ lệ nhỏ hơn 1 : 5.000.000; còn với bản đồ tỷ lệ lớn hơn 1 : 1.000.000 như bản đồ giao thông đô thị, cần phải xét tới mô hình Ellipsoid quy chiếu. "
        "Một Ellipsoid được đặc trưng bởi bán trục lớn (nằm trên mặt phẳng xích đạo) ký hiệu là a, bán trục nhỏ (trùng trục quay hai cực) ký hiệu là b, độ dẹt f và tâm sai thứ nhất bình phương e² (HTTTKG-02A, tr. 11–13; HTTTKG-02B, tr. 6):"
    )
    # Eq 2.1: f and e^2
    eq_21 = (
        mr("f = ") + mfrac(mr("a − b", True), mr("a", True))
        + mr(" ,    ")
        + msup(mr("e", True), mr("2")) + mr(" = ")
        + mfrac(msup(mr("a", True), mr("2")) + mr(" − ") + msup(mr("b", True), mr("2")), msup(mr("a", True), mr("2")))
        + mr(" = 2f − ") + msup(mr("f", True), mr("2"))
    )
    add_omath(rb.doc, eq_21, "2.1")

    rb.callout(
        "Lưu ý hiệu đính học thuật (Slide HTTTKG-02A tr. 14):",
        "Trên hình minh họa tại Slide HTTTKG-02A trang 14, chú thích bị ghi ngược nhãn thành “Trục cực (Bán trục chính)” và “Trục xích đạo (Bán trục phụ)”, mâu thuẫn với định nghĩa ở trang 11 và công thức ở trang 13 của chính bài giảng. "
        "Báo cáo này khẳng định chuẩn xác theo trắc địa: bán trục xích đạo mới là bán trục lớn (bán trục chính a), còn bán trục cực mới là bán trục nhỏ (bán trục phụ b < a). "
        "Ngoài ra, quy ước độ cao tại trang 9 viết H = h + N, trong đó H là độ cao trên Ellipsoid, h là độ cao trên Geoid và N là độ phân cách Geoid–Ellipsoid (một số tài liệu quốc tế ký hiệu ngược lại h và H).",
        warn=True,
    )

    rb.p(
        "Hiện nay, hệ thống định vị GPS và cơ sở dữ liệu OpenStreetMap [7] sử dụng chuẩn địa tâm toàn cầu WGS-84 (World Geodetic System 1984, mã EPSG:4326) theo chuẩn kỹ thuật NGA TR8350.2 [9] có tâm trùng trọng tâm khối lượng Trái Đất và ba điều kiện khớp tối ưu với Geoid ([1], HTTTKG-02A, tr. 15, 18, 22–23). "
        "Các tham số cơ bản của Ellipsoid WGS-84 gồm bán trục lớn (xích đạo) a = 6.378.137,0 m và nghịch đảo độ dẹt 1/f = 298,257223563, suy ra bán trục nhỏ (cực) b = a(1 − f) ≈ 6.356.752,314 m và e² ≈ 0,00669438."
    )
    rb.p(
        "Trên bề mặt Ellipsoid quy chiếu, vị trí một nút giao thông được xác định bằng cặp tọa độ địa lý gồm kinh độ (λ) và vĩ độ (φ) (HTTTKG-02A, tr. 24–27): "
        "kinh độ λ là góc nhị diện hợp bởi mặt phẳng kinh tuyến gốc đi qua đài thiên văn Greenwich và mặt phẳng kinh tuyến qua điểm xét (0° đến 180° Đông/Tây); "
        "vĩ độ trắc địa φ là góc hợp bởi pháp tuyến của Ellipsoid tại điểm xét với mặt phẳng xích đạo (0° đến 90° Bắc/Nam). "
        "Cần nhấn mạnh rằng λ và φ là tọa độ góc nên tuyệt đối không được tính khoảng cách mét theo công thức Euclid thô trên độ. "
        "Cụ thể tại khu vực Trường Đại học Điện lực (φ ≈ 21,046°B), 1° chênh lệch vĩ độ tương ứng 111,195 km, trong khi 1° kinh độ co lại theo hệ số cos(21,046°) ≈ 0,9333 chỉ còn 103,777 km (chênh lệch tới 7,1%)."
    )
    rb.p(
        "Khi cần biểu diễn vị trí trong không gian 3 chiều địa tâm cố định theo Trái Đất (hệ ECEF, HTTTKG-02A, tr. 28–29; HTTTKG-02B, tr. 5, 7), "
        "hệ trục chuẩn WGS-84 tuân theo quy tắc bàn tay phải: gốc O tại tâm Trái Đất, trục +Z trùng trục cực hướng Bắc, trục +X nằm trên mặt xích đạo hướng qua kinh tuyến gốc Greenwich (λ = 0°) "
        "và trục +Y hướng qua kinh tuyến 90° Đông (λ = +90°) sao cho e_X × e_Y = e_Z (nhất quán với công thức chuyển đổi Y = (N + H)cosφ·sinλ ở HTTTKG-02B tr. 7, khắc phục chỗ văn bản slide 02A tr. 28 ghi nhầm theo quy tắc bàn tay trái). Hình 2.1 minh họa đồng thời hai chuẩn hình học này."
    )
    rb.add_figure(
        "fig_2_1_geoid_ellipsoid_ecef.png",
        "Mối quan hệ Địa hình – Geoid – Ellipsoid với hai bán trục chuẩn a > b (a) và hệ tọa độ địa tâm 3D ECEF theo quy tắc bàn tay phải (b).",
    )

    # 2.2
    rb.h2("2.2. VN-2000, UTM, phép chiếu và công thức Haversine")
    rb.p(
        "Để đưa bề mặt cong 3D của Trái Đất lên bản đồ phẳng 2D (x, y), GIS sử dụng phép chiếu bản đồ thông qua hai hàm biến đổi x = f₁(φ, λ), y = f₂(φ, λ) (HTTTKG-02B, tr. 21–22). "
        "Theo hình dạng ellipse biến dạng Tissot (HTTTKG-02B, tr. 47–49), mọi phép chiếu phẳng đều phát sinh biến dạng và không thể bảo toàn đồng thời cả góc, diện tích và khoảng cách. "
        "Do đó, phép chiếu được phân loại theo mặt chiếu (phẳng, nón, trụ), hướng trục (bình thường, ngang, nghiêng) và đặc tính bảo toàn (đồng góc, đồng diện tích, đồng khoảng cách — tr. 25–30)."
    )
    rb.p(
        "Phép chiếu phổ biến nhất cho bản đồ địa hình và GIS kỹ thuật là lưới chiếu UTM (Universal Transverse Mercator) — phép chiếu hình trụ ngang cắt, bảo toàn góc, chia bề mặt Trái Đất thành 60 múi rộng 6° kinh tuyến (HTTTKG-02B, tr. 32, 42). "
        "Hình trụ cắt Ellipsoid theo hai cát tuyến cách kinh tuyến trục 180 km về hai phía (tại đó hệ số tỷ lệ bằng 1), giúp giảm hệ số co tại kinh tuyến trục xuống k₀ = 0,9996 và khống chế biến dạng toàn múi. "
        "Để tránh tọa độ âm, trục hướng Đông (ký hiệu E hoặc Y theo quy ước trắc địa Việt Nam) được cộng dịch gốc +500.000 m tại kinh tuyến trục (tr. 37, 43). "
        "Lãnh thổ Việt Nam trải qua 4 múi UTM số 47, 48, 49, 50 tương ứng kinh tuyến trục 99°, 105°, 111°, 117°Đ (lưu ý slide 02B tr. 41, 50–52 bị lỗi font mất ký hiệu độ ° thành số 0); trong đó Thủ đô Hà Nội (λ ≈ 105,785°Đ) nằm trong múi UTM 48N (kinh tuyến trục λ₀ = 105°Đ, mã EPSG:32648)."
    )
    rb.p(
        "Tại Việt Nam, hệ quy chiếu quốc gia VN-2000 (ban hành năm 2000) sử dụng Ellipsoid WGS-84, kết hợp lưới chiếu UTM múi 3° (hệ số biến dạng chiều dài k₀ = 0,9999) cho bản đồ địa chính tỷ lệ lớn hoặc múi 6° (k₀ = 0,9996) cho tỷ lệ trung bình/nhỏ, thay thế các hệ cũ INDIAN54 và HN-72 được tổng hợp trong Bảng 2.1 ([1], HTTTKG-02B, tr. 50–52). "
        "Cần phân biệt rạch ròi: dữ liệu thô OpenStreetMap [7] lưu bằng tọa độ góc địa lý WGS-84 (độ thập phân), hoàn toàn khác với tọa độ phẳng mét trên lưới chiếu VN-2000 hoặc UTM 48N. Trong mô-đun geo.py, khi quy đổi từ WGS-84 sang VN-2000 múi 3° Hà Nội (kinh tuyến trục 105°Đ, k₀ = 0,9999), hệ thống thực hiện trước bước chuyển đổi datum bằng phép biến đổi Helmert 7 tham số chuẩn Việt Nam (mã EPSG:1076) qua tọa độ 3D địa tâm ECEF [1, 9]."
    )
    rb.add_table(
        "So sánh ba hệ quy chiếu tại Việt Nam theo Slide HTTTKG-02B (tr. 50–52)",
        ["Hệ quy chiếu", "Ellipsoid quy chiếu", "Bán trục lớn a (m)", "Nghịch đảo độ dẹt 1/f", "Phép chiếu & múi", "Hệ số k₀"],
        [
            ["INDIAN54", "Everest 1830", "6.377.276,345", "300,801725402", "UTM múi 6°", "0,9996"],
            ["HN-72", "Krasovsky 1940", "6.378.245,000", "298,300003166", "Gauss–Kruger múi 3°", "1,0000"],
            ["VN-2000", "WGS-84", "6.378.137,000", "298,257222933*", "UTM múi 3° (và 6°)", "0,9999 (3°)"],
        ],
        [2.6, 3.0, 2.8, 3.0, 2.6, 2.0],
        align_cols=[WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER],
        font_pt=10.5,
    )
    rb.p("*Ghi chú: Slide 02B tr. 52 ghi 1/f của VN-2000 lệch ở chữ số thập phân thứ 7 so với 298,257223563 của WGS-84 (tr. 15 slide 02A); trên phạm vi đô thị chênh lệch này nhỏ hơn 10⁻⁶ m.", italic=True, size_pt=11.5, space_after=6.0)

    rb.p(
        "Do bộ bài giảng HTTTKG chưa trình bày công thức tính khoảng cách trực tiếp từ cặp tọa độ cầu (φ, λ), đề tài tham khảo tài liệu chuẩn ngoài slide của R. W. Sinnott (1984) [2], "
        "“Virtues of the Haversine” (Sky & Telescope, Vol. 68, No. 2, pp. 158–159) để cài đặt công thức Haversine trên mặt cầu bán kính trung bình Trái Đất R = 6.371.000 m. "
        "Với hai điểm P₁(φ₁, λ₁) và P₂(φ₂, λ₂) tính theo radian, đặt Δφ = φ₂ − φ₁ và Δλ = λ₂ − λ₁, hàm haversine hav(θ) = sin²(θ/2) cho phép tính góc tâm c và khoảng cách d_Hav như sau:"
    )
    eq_22 = (
        mr("a = ") + msup(mr("sin"), mr("2")) + mr("(") + mfrac(mr("Δφ", True), mr("2")) + mr(") + cos(") + msub(mr("φ", True), mr("1")) + mr(")cos(")
        + msub(mr("φ", True), mr("2")) + mr(")") + msup(mr("sin"), mr("2")) + mr("(") + mfrac(mr("Δλ", True), mr("2")) + mr(")")
    )
    add_omath(rb.doc, eq_22, "2.2")
    eq_23 = (
        msub(mr("d", True), mr("Hav")) + mr("(") + msub(mr("P", True), mr("1")) + mr(", ") + msub(mr("P", True), mr("2"))
        + mr(") = 2R · arcsin(min(1, ") + msqrt(mr("a", True)) + mr("))")
    )
    add_omath(rb.doc, eq_23, "2.3")
    rb.p(
        "Ưu điểm lớn nhất của Haversine so với Luật Cosin cầu (cos c = sinφ₁sinφ₂ + cosφ₁cosφ₂cosΔλ) là giữ ổn định chữ số có nghĩa khi hai điểm rất gần nhau trong đô thị (vài mét đến vài chục mét, nơi cos c ≈ 1 dễ gây mất chính xác dấu phẩy động). "
        "Phép kẹp min(1, √a) ngăn lỗi miền xác định của arcsin khi làm tròn số học. "
        "Để đánh giá độ tin cậy của Haversine trước khi đưa vào đồ thị tìm đường, hệ thống tự tính và đối chiếu đồng thời 4 mô hình đo khoảng cách (Haversine mặt cầu, Vincenty trên Ellipsoid WGS-84, khoảng cách phẳng UTM múi 48N và khoảng cách phẳng VN-2000 múi 3° Hà Nội) trên toàn bộ 1.155 cung của mạng đường khu vực ĐH Điện lực (Bảng 2.2 và Hình 2.2)."
    )

    gt = EXP["dataset_statistics"]["geodesy_totals"]
    geo_rows = []
    for g in EXP["geodesy_sample_segments"][:5]:
        geo_rows.append([
            f"#{g['edge_id']} ({g['street_name']})",
            vf(g["haversine_m"], 2),
            vf(g["vincenty_m"], 2),
            vf(g["utm48n_m"], 2),
            vf(g["vn2000_m"], 2),
            f"{'+' if g['diff_hav_vincenty_m']>=0 else '−'}{vf(abs(g['diff_hav_vincenty_m']), 2)}",
        ])
    geo_rows.append([
        "Tổng cả 1.155 cung mạng WCC-0",
        vf(gt["total_haversine_m"], 2),
        vf(gt["total_vincenty_m"], 2),
        vf(gt["total_utm48n_m"], 2),
        vf(gt["total_vn2000_m"], 2),
        f"+{vf(gt['total_haversine_m'] - gt['total_vincenty_m'], 2)} (+{vf(gt['mean_rel_diff_hav_vs_vincenty_pct'], 4)}%)",
    ])
    rb.add_table(
        "Đối chiếu 4 mô hình đo khoảng cách trên 5 cung tiêu biểu và tổng mạng 1.155 cung (khu vực ĐH Điện lực)",
        ["Đoạn cung (Edge ID · Tên phố)", "Haversine (m)", "Vincenty WGS-84 (m)", "UTM 48N (m)", "VN-2000 3° (m)", "Lệch Hav–Vin (m)"],
        geo_rows,
        [5.2, 2.1, 2.3, 2.1, 2.1, 2.2],
        align_cols=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT],
        font_pt=10.0,
    )
    rb.add_figure(
        "fig_2_2_utm_vn2000_geodesy.png",
        "Nguyên lý phép chiếu UTM múi 48N / VN-2000 tại Hà Nội (a) và sai lệch đo độ dài trên 1.155 cung so với chuẩn Vincenty WGS-84 (b).",
    )

    # 2.3
    rb.h2("2.3. Đối tượng điểm, đường, vùng; so sánh Raster và Vector")
    rb.p(
        "Theo HTTTKG-03A (tr. 7–12), quá trình biểu diễn thực thể không gian đi qua ba mức trừu tượng hóa: thực thể thế giới thực → mô hình không gian (tập đối tượng không gian) → mô hình dữ liệu và cấu trúc lưu trữ trong máy tính. "
        "Dựa vào số chiều hình học, đối tượng không gian được chia thành: Điểm (0-D — giao lộ, ngã rẽ), Đường (1-D — đoạn phố, tim đường), Vùng (2-D — tòa nhà, công viên), Bề mặt (2.5-D — địa hình DEM), Hình khối (3-D — cầu vượt, hầm chui) và đối tượng Mạng đường chuyên biệt (HTTTKG-03A, tr. 14–18)."
    )
    rb.p(
        "Một tính chất quan trọng của đối tượng đường là tính gián đoạn fractal ([1], HTTTKG-03A, tr. 19): chiều dài đo được phụ thuộc độ dài thước đo d theo quy luật log L(d) = a + (1 − D)log d (với D ≈ 1,25 cho đường tự nhiên). "
        "Trong mô hình Vector, một đường cong được tuyến tính hóa bằng chuỗi các đoạn thẳng nối các đỉnh trung gian (vertex); mật độ đỉnh càng dày thì độ chính xác hình học càng cao ([1], HTTTKG-03B, tr. 18). "
        "Do đó, khi tính trọng số mỗi cung giữa hai giao lộ trong bài toán này, hệ thống bắt buộc cộng dồn khoảng cách qua toàn bộ chuỗi vertex trung gian thay vì nối thẳng hai đầu mút. Bảng 2.3 tổng hợp sự khác biệt giữa hai mô hình dữ liệu Raster và Vector."
    )
    rb.add_table(
        "So sánh mô hình dữ liệu Raster và Vector trong GIS (HTTTKG-03B tr. 7–20; 04A tr. 10–14)",
        ["Tiêu chí đánh giá", "Mô hình Raster", "Mô hình Vector"],
        [
            ["Đơn vị cấu thành", "Ma trận ô lưới vuông đều (pixel) có hàng, cột và một giá trị thuộc tính đồng nhất.", "Thực thể rời rạc Điểm (0-D), Đường (1-D), Vùng (2-D) xác định bằng cặp tọa độ (x, y) / (φ, λ)."],
            ["Biểu diễn tuyến đường", "Chuỗi pixel nối tiếp bị răng cưa zic-zac; dễ gộp nhầm hai làn sát nhau vào cùng một ô.", "Chuỗi đoạn thẳng nối chính xác các vertex theo tim đường; giữ đúng hình học cong và hai làn tách biệt."],
            ["Dung lượng bộ nhớ", "Tăng theo bình phương khi tăng độ phân giải (ví dụ 100 km²: ô 100 m dùng 10⁶ pixel, ô 10 m cần 10⁸ pixel = 100 MB, 03B tr. 14).", "Gọn nhẹ cho mạng lưới thưa vì chỉ lưu tọa độ đỉnh và thuộc tính đoạn."],
            ["Biểu diễn hướng & Topology", "Hạn chế ở láng giềng 4/8 hướng (Freeman), khó biểu diễn đường một chiều, cầu vượt khác cao độ.", "Hỗ trợ tự nhiên cấu trúc cung có hướng, điểm giao cắt thật so với cầu vượt 3-D và các quan hệ Topology."],
        ],
        [3.6, 6.2, 6.2],
        align_cols=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        font_pt=10.5,
    )
    rb.p(
        "Lý do chọn mô hình Vector: Đối với hệ thống tìm đường đô thị, mô hình Vector là lựa chọn tất yếu vì ba nguyên nhân: "
        "(1) giữ nguyên độ chính xác tọa độ giao lộ và chiều dài đoạn đường cong; "
        "(2) biểu diễn tường minh cấu trúc cung có hướng (một chiều/hai chiều) và phân biệt được giao lộ đồng mức với cầu vượt; "
        "(3) dung lượng lưu trữ gọn giúp thuật toán tìm đường duyệt đồ thị thưa nhanh hơn hàng trăm lần so với quét lưới pixel. Hình 2.3 đối chứng trực tiếp hai mô hình ngay trên khu vực nút giao Hoàng Quốc Việt – ĐH Điện lực."
    )
    rb.add_figure(
        "fig_2_3_vector_vs_raster.png",
        "Đối chứng thực nghiệm trên cùng vùng nút giao ĐH Điện lực – Hoàng Quốc Việt: (a) Vector Topology và (b) Raster lưới ô vuông.",
    )

    # 2.4
    rb.h2("2.4. Spaghetti và Topology cung–nút, đồ thị mạng đường")
    rb.p(
        "Trong lịch sử lưu trữ Vector, cấu trúc đơn giản nhất là cấu trúc Spaghetti (“sợi bún”) (HTTTKG-03B, tr. 21–23; HTTTKG-04B, tr. 9–11): mỗi điểm, đường hay vùng được lưu thành một danh sách tọa độ độc lập không có liên kết lẫn nhau. "
        "Slide HTTTKG-04B (tr. 10) nhấn mạnh: cấu trúc Spaghetti rất tốt để vẽ bản đồ số hiển thị, nhưng hoàn toàn không phù hợp cho các bài toán phân tích GIS như tìm đường vì máy tính không biết hai con đường có nối thông với nhau tại giao lộ hay không."
    )
    rb.p(
        "Để khắc phục, GIS sử dụng cấu trúc Topology (tô pô học) nhằm mô tả bằng toán học các quan hệ không gian bất biến dưới phép dịch chuyển, quay hay co giãn gồm: tiếp giáp (contiguity), chứa đựng (containment) và liên kết (connectivity) (HTTTKG-03B, tr. 25; HTTTKG-04B, tr. 12, 19). "
        "Riêng đối với bài toán phân tích mạng đường, HTTTKG-04B (tr. 23) chuẩn hóa mô hình Topology cung–nút tối thiểu gồm hai bảng liên kết nhau: "
        "(i) Bảng Chuỗi (Chain) lưu ID chuỗi, nút bắt đầu, nút kết thúc và thuộc tính (chiều dài, tên phố, hướng một chiều); "
        "(ii) Bảng Nút (Node) lưu ID nút, tọa độ và danh sách ID các chuỗi kề với quy ước dấu rất chặt chẽ: dấu dương (+) nếu chuỗi đi vào nút, dấu âm (−) nếu chuỗi đi ra khỏi nút (Hình 2.4a)."
    )
    rb.p(
        "Ngoài ra, khi dựng đồ thị G = (V, E, w) từ dữ liệu OSM, cần tuân thủ nguyên tắc Topology đường–đường tại HTTTKG-04B (tr. 37): chỉ các đường có quan hệ intersects (cùng chung một ID nút trên mặt đường đồng mức) mới được phép nối thông trong đồ thị; "
        "ngược lại, hai đường có quan hệ crosses trên mặt phẳng chiếu nhưng khác cao độ (như đường cao tốc Vành đai 3 trên cao với đường Hoàng Quốc Việt bên dưới, đối tượng 3-D ở 03A tr. 17) tuyệt đối không tự động cắt nhau tạo nút giả."
    )

    # 2.5
    rb.h2("2.5. Cấu trúc Raster — giới thiệu ngắn để đối chiếu")
    rb.p(
        "Theo HTTTKG-04A (tr. 6–38), cấu trúc dữ liệu là cầu nối giữa mô hình dữ liệu trừu tượng và tệp lưu trữ trên máy tính. Trong cấu trúc Raster, mặt phẳng được chia thành lưới ô đều gán chỉ số hàng, cột (x, y). "
        "Để mô tả hướng đi và mạng dòng chảy trên Raster, hệ thống dùng mã xích Freeman 4 hướng (Rook's move) hoặc 8 hướng (Queen's move) (tr. 19–20), nhận diện biên vùng bằng cửa sổ 2×2 chứa 2 lớp và nhận diện nút bằng cửa sổ 2×2 chứa ít nhất 3 lớp (tr. 21–22). "
        "Nhằm giảm dung lượng bùng nổ của ma trận pixel, giáo trình giới thiệu các kỹ thuật nén Run-Length (mã hóa chuỗi giá trị lặp liên tiếp, tr. 23–26), cây tứ phân Quadtree (chia đệ quy 4 góc phần tư, tr. 27–29) và ba cách sắp xếp dải phổ Full Raster gồm BSQ, BIL, BIP (tr. 30–38). "
        "Dù hiệu quả với ảnh viễn thám và bề mặt liên tục, Raster không phù hợp với bài toán tìm đường đô thị vì hướng rẽ bị lượng tử hóa theo góc 45°/90°, chiều dài đoạn đường bị sai lệch bậc thang và không tách được hai làn đường một chiều kề nhau."
    )

    # 2.6
    rb.h2("2.6. Dữ liệu thuộc tính, mô hình quan hệ và chuẩn hóa")
    rb.p(
        "Theo HTTTKG-03B (tr. 40–44) [1], dữ liệu thuộc tính đi kèm đối tượng không gian gồm thuộc tính không gian (tọa độ, chiều dài, topology), thuộc tính thời gian (mốc trích xuất dữ liệu) và thuộc tính chuyên đề (tên phố, cấp đường highway, oneway, tốc độ tối đa maxspeed). "
        "Mô hình cơ sở dữ liệu quan hệ do E. F. Codd (1970) đề xuất [6] ([1], HTTTKG-03B, tr. 45–50) tổ chức dữ liệu dưới dạng bảng hai chiều với ba đặc trưng cốt lõi: mọi dữ liệu biểu diễn bằng bảng, mọi ô dữ liệu phải ở dạng nguyên tử (mỗi ô chỉ một giá trị đơn), và thứ tự các hàng (tuple) có thể thay đổi không làm mất bản chất quan hệ."
    )
    rb.p(
        "Để tránh dư thừa dữ liệu và dị thường cập nhật, thiết kế bảng phải tuân theo quy trình chuẩn hóa ([1], HTTTKG-03B, tr. 51–54): "
        "Dạng chuẩn 1 (1NF) yêu cầu loại bỏ thuộc tính đa trị; Dạng chuẩn 2 (2NF) yêu cầu mọi thuộc tính không khóa phụ thuộc hàm đầy đủ vào toàn bộ khóa chính; "
        "Dạng chuẩn 3 (3NF) loại bỏ phụ thuộc hàm bắc cầu giữa các thuộc tính không khóa; và Dạng chuẩn Boyce–Codd (BCNF) đòi hỏi mọi định thuộc (determinant) đều phải là khóa dự tuyển. "
        "Vận dụng trực tiếp lý thuyết này, đề tài tách CSDL tìm đường epu_routing.db thành ba bảng quan hệ chuẩn hóa 3NF/BCNF là Way, Node và Edge (Hình 2.4b): các thuộc tính tuyến phố (name, highway, oneway, maxspeed) phụ thuộc hoàn toàn vào way_id trong bảng Way thay vì lặp lại bắc cầu trên từng đoạn Edge, còn tọa độ địa lý và tọa độ chiếu của nút được lưu duy nhất một lần trong bảng Node. "
        "Riêng cột geometry_json trong bảng Edge lưu chuỗi tọa độ polyline dưới dạng phi chuẩn hóa có chủ đích tại lớp lưu trữ hình học để trình duyệt dựng bản đồ nhanh qua một truy vấn duy nhất mà không cần kết nối (JOIN) thêm bảng phụ các đỉnh trung gian."
    )
    rb.add_figure(
        "fig_2_4_topology_er_3nf.png",
        "Cấu trúc Topology bảng Chuỗi – bảng Nút quy ước dấu ±ID theo HTTTKG-04B tr. 23 (a) và lược đồ CSDL quan hệ chuẩn hóa 3NF/BCNF (b).",
    )


def build_chapter_3(rb: ReportBuilder) -> None:
    rb.chapter(3, "Thuật toán tìm đường")

    # 3.1
    rb.h2("3.1. Bài toán đường đi ngắn nhất trên đồ thị có hướng, trọng số không âm")
    rb.p(
        "Từ mô hình Vector Topology ở Chương 2, mạng giao thông đường bộ được hình thức hóa thành một đồ thị có hướng có trọng số G = (V, E, w), trong đó: "
        "tập đỉnh V là tập các nút giao lộ và nút đầu mút đoạn đường; tập cung E ⊆ V × V chứa các cung có hướng (u → v) được phép lưu thông; "
        "và hàm trọng số w: E → ℝ≥0 gán cho mỗi cung (u → v) một chi phí không âm bằng tổng chiều dài Haversine dọc theo các đỉnh trung gian của đoạn đường đó (tính bằng mét). "
        "Với một cặp đỉnh xuất phát s ∈ V và đỉnh đích t ∈ V, một lộ trình hợp lệ P = (v₀, v₁, ..., v_k) với v₀ = s, v_k = t và (v_{i−1} → v_i) ∈ E có số cung là k và tổng độ dài là L(P) = Σ_{i=1}^k w(v_{i−1}, v_i). "
        "Bài toán đường đi ngắn nhất yêu cầu tìm lộ trình P* sao cho L(P*) đạt giá trị nhỏ nhất trong mọi lộ trình hợp lệ từ s tới t (hoặc kết luận không tồn tại đường đi)."
    )

    # 3.2
    rb.h2("3.2. Thuật toán BFS: tối ưu số cung, chưa chắc ngắn nhất theo mét")
    rb.p(
        "Tìm kiếm theo chiều rộng (Breadth-First Search — BFS) là chiến lược tìm kiếm mù (uninformed search) duyệt đồ thị theo từng lớp khoảng cách tính theo số bước nhảy. "
        "BFS sử dụng cấu trúc hàng đợi vào trước – ra trước (FIFO queue): bắt đầu từ đỉnh s (0 cung), thuật toán lần lượt thăm toàn bộ các đỉnh cách s đúng 1 cung, rồi 2 cung, 3 cung... cho tới khi gặp đỉnh đích t. "
        "Với tập đánh dấu discovered ghi nhận mọi đỉnh đã đưa vào hàng đợi, mỗi đỉnh và mỗi cung chỉ được duyệt tối đa một lần, cho độ phức tạp thời gian O(|V| + |E|) và bộ nhớ O(|V|)."
    )
    rb.p(
        "Vì bỏ qua hoàn toàn trọng số mét w(u, v), BFS chỉ bảo đảm tìm được lộ trình có ít đoạn cung nhất (minimum hop count), hoàn toàn không bảo đảm ngắn nhất theo mét trên mạng đô thị thực tế. "
        "Trong mạng đường bộ, các trục đường lớn thường có ít ngã rẽ nên một tuyến đi vòng ra đại lộ xa hơn vài trăm mét lại có ít đoạn cung hơn tuyến đi thẳng qua nhiều ngõ nhỏ. "
        "Do đó trong đề tài, BFS đóng vai trò thuật toán đối chứng thực nghiệm để kiểm chứng Câu hỏi nghiên cứu Q2."
    )

    # 3.3
    rb.h2("3.3. Thuật toán Dijkstra: nguyên lý, mã giả và độ phức tạp")
    rb.p(
        "Thuật toán Dijkstra (E. W. Dijkstra, 1959) [3] giải quyết chính xác bài toán đường đi ngắn nhất từ một nguồn trên đồ thị có trọng số không âm w(u, v) ≥ 0. "
        "Thuật toán duy trì nhãn g(v) lưu độ dài đường đi tốt nhất tạm thời từ s tới v (khởi tạo g(s) = 0 và g(v) = +∞ với v ≠ s), cùng một hàng đợi ưu tiên cực tiểu (min-heap) lưu các cặp (g(v), v)."
    )
    rb.p(
        "Tại mỗi bước lặp, thuật toán rút ra đỉnh u chưa chốt có giá trị g(u) nhỏ nhất từ heap. Do mọi trọng số cung đều không âm, tại thời điểm u được rút ra khỏi hàng đợi ưu tiên lần đầu tiên, giá trị g(u) chắc chắn đã đạt cực tiểu toàn cục g*(u) — ta đánh dấu u vào tập closed (chốt đỉnh). "
        "Cần lưu ý sai lầm lập trình phổ biến là dừng ngay khi mới phát hiện t lúc đang nới lỏng cung từ u sang t: việc dừng sớm này có thể bỏ sót đường đi qua nhiều cung hơn nhưng ngắn hơn về mét (như sẽ minh họa ở ví dụ 6 nút mục 3.5). Thuật toán chỉ được phép dừng khi chính đỉnh đích t được rút ra khỏi heap và chốt."
    )
    rb.code_block(
        "Mã giả 3.1: Thuật toán Dijkstra sử dụng min-heap và cơ chế chốt đỉnh (lazy deletion)",
        "Hàm Dijkstra(G=(V, E, w), s, t):\n"
        "  g[v] <- +vo_cung voi moi v in V;  g[s] <- 0;  parent <- {}\n"
        "  closed <- rong;  heap <- [(0, s)]\n"
        "  Trong khi heap khac rong:\n"
        "    (g_u, u) <- pop_min(heap)\n"
        "    Neu u in closed: tiep tuc        // bo qua ban ghi cu trong heap\n"
        "    them u vao closed\n"
        "    Neu u == t: tra ve truy_vet(parent, s, t), g[t]\n"
        "    Voi moi cung (u -> v) co trong so w_uv:\n"
        "      Neu v in closed: tiep tuc\n"
        "      Neu g_u + w_uv < g[v]:\n"
        "        g[v] <- g_u + w_uv;  parent[v] <- u\n"
        "        push(heap, (g[v], v))\n"
        "  Tra ve KHONG_CO_DUONG_DI"
    )
    rb.p(
        "Khi cài đặt bằng đống nhị phân (binary heap — heapq trong Python), mỗi cung được nới lỏng tối đa 1 lần kéo theo tối đa |E| lần đẩy phần tử vào heap, mỗi thao tác heap tốn O(log|V|), nên độ phức tạp tổng thời gian là O((|V| + |E|) log|V|). "
        "Nhược điểm của Dijkstra là “mù hướng đích”: thuật toán lan tỏa đồng đều theo các vòng tròn đẳng khoảng cách g(u) ra mọi phía xung quanh điểm xuất phát s."
    )

    # 3.4
    rb.h2("3.4. Thuật toán A*: hàm f(n) = g(n) + h(n) và điều kiện không ước lượng quá")
    rb.p(
        "Thuật toán A* (Hart, Nilsson & Raphael, 1968) [4] khắc phục tính lan tỏa vô hướng của Dijkstra bằng cách kết hợp chi phí thực đã đi g(n) với một hàm ước lượng heuristic h(n) hướng tới đích t thông qua hàm đánh giá tổng:"
    )
    eq_31 = mr("f(n) = g(n) + h(n),    với  h(n) = ") + msub(mr("d", True), mr("Hav")) + mr("(n, t)")
    add_omath(rb.doc, eq_31, "3.1")
    rb.p(
        "Trong hệ thống tìm đường trên dữ liệu OSM, hàm h(n) sử dụng chính khoảng cách đường tròn lớn Haversine từ nút n tới đích t trên cùng mặt cầu R = 6.371.000 m. "
        "Để thuật toán A* bảo đảm tìm ra đường đi tối ưu toàn cục tương đương Dijkstra mà không bỏ sót tuyến ngắn hơn, hàm heuristic h(n) phải thỏa mãn hai điều kiện toán học:"
    )
    rb.bullet("1. Điều kiện chấp nhận được (Admissible): ", "Với mọi đỉnh n ∈ V, 0 ≤ h(n) ≤ h*(n) và h(t) = 0, trong đó h*(n) là độ dài đường đi ngắn nhất thực tế từ n đến t (tức h không bao giờ được phép ước lượng quá chi phí thực).")
    rb.bullet("2. Điều kiện nhất quán / đơn điệu (Consistent): ", "Với mọi cung (u → v) ∈ E có trọng số w(u, v) ≥ 0, bất đẳng thức tam giác mở rộng phải thỏa mãn: h(u) ≤ w(u, v) + h(v) (và h(t) = 0).")
    eq_32 = mr("h(u) = ") + msub(mr("d", True), mr("Hav")) + mr("(u, t) ≤ ") + msub(mr("d", True), mr("Hav")) + mr("(u, v) + ") + msub(mr("d", True), mr("Hav")) + mr("(v, t) ≤ w(u, v) + h(v)")
    add_omath(rb.doc, eq_32, "3.2")

    rb.p(
        "Chứng minh tính nhất quán cho Haversine: Trên mặt cầu bán kính R = 6.371.000 m, khoảng cách cung tròn lớn d_Hav là một metric toán học chuẩn xác thỏa bất đẳng thức tam giác cầu d_Hav(u, t) ≤ d_Hav(u, v) + d_Hav(v, t). "
        "Mặt khác, trọng số thực tế w(u, v) của mỗi cung (u → v) là tổng chiều dài Haversine qua các đỉnh trung gian p₀ = u, p₁, ..., p_m = v nên luôn thỏa w(u, v) = Σ d_Hav(p_{k}, p_{k+1}) ≥ d_Hav(u, v). "
        "Suy ra bất đẳng thức (3.2) luôn đúng tuyệt đối trên toàn bộ đồ thị khi trọng số cung w và heuristic h cùng dùng chung công thức Haversine (R = 6.371.000 m). "
        "Nhờ tính nhất quán, giá trị f(n) dọc theo bất kỳ đường đi nào là không giảm, do đó đỉnh đích t được rút ra khỏi heap lần đầu tiên chắc chắn đạt độ dài ngắn nhất g*(t)."
    )

    rb.callout(
        "Phân tích chuyên sâu: Sai lầm dùng Manhattan trong báo cáo Studocu và lưu ý hệ đo Ellipsoid:",
        "(1) Báo cáo tham khảo trên Studocu cài đặt khoảng cách Manhattan L₁ = |Δx| + |Δy| làm heuristic cho A* rồi kết luận thuật toán vẫn bảo đảm ngắn nhất. "
        "Đây là nhận định sai về mặt toán học: trên mọi đoạn đường chéo hoặc cong, bất đẳng thức |Δx| + |Δy| > √(Δx² + Δy²) làm h_Man(n) có thể vượt quá độ dài đường đi thật h*(n) (vi phạm điều kiện admissible), khiến A* có nguy cơ dừng sớm ở một lộ trình dài hơn tối ưu. "
        "Ngoài ra, nếu lấy |Δφ| + |Δλ| trên độ kinh/vĩ thì sai luôn bản chất tọa độ góc. "
        "(2) Lưu ý khi đo cạnh bằng Ellipsoid WGS-84: tại vĩ độ Hà Nội (21,046°B), bán kính cong kinh tuyến M(φ) ≈ 6.343.653 m nhỏ hơn bán kính cầu Haversine 6.371.000 m khoảng 0,43%. Do vậy nếu trộn cạnh đo bằng Vincenty WGS-84 với Haversine R = 6.371 km có thể làm h vượt nhẹ w trên đoạn thẳng Bắc–Nam; giải pháp sạch nhất của đồ án là đồng nhất cả w và h bằng Haversine R = 6.371.000 m.",
        warn=True,
    )

    # 3.5
    rb.h2("3.5. Ví dụ tính tay trên đồ thị 6 nút và phản ví dụ Manhattan")
    rb.p(
        "Để minh họa trực quan cơ chế làm việc và sự khác biệt giữa BFS, Dijkstra [3], A* (Haversine) [2, 4], mở rộng Greedy Best-First và lỗi heuristic Manhattan trên cùng một mạng có hướng, "
        "nhóm thiết kế một đồ thị thực nghiệm 6 nút ký hiệu A, B, C, D, E, F đặt theo tọa độ WGS-84 thực tế tại khu vực Trường Đại học Điện lực (khoảng φ ≈ 21,046°B, λ ≈ 105,784°–105,789°Đ). "
        "Bài toán đặt ra là tìm đường đi từ nút xuất phát A tới nút đích F; thông số các nút và tập cung có hướng được thống kê trong Bảng 3.1 và Bảng 3.2."
    )

    hn = TOY["nodes"]
    node_rows = []
    roles = {
        "A": "Điểm xuất phát (Start)",
        "B": "Nhánh lệch Tây–Bắc",
        "C": "Trung gian tuyến ít cung (2 cung)",
        "D": "Chuyển hướng tuyến tối ưu",
        "E": "Cận đích tuyến tối ưu",
        "F": "Điểm đích (Goal)",
    }
    for lbl in ["A", "B", "C", "D", "E", "F"]:
        nd = hn[lbl]
        node_rows.append([lbl, vf(nd["lat"], 7), vf(nd["lon"], 7), vf(nd["h_hav_to_F"], 2), vf(nd["h_man_to_F"], 2), roles[lbl]])
    rb.add_table(
        "Tọa độ WGS-84 và giá trị heuristic Haversine / Manhattan tới đích F của đồ thị 6 nút",
        ["Nút", "Vĩ độ φ (°B)", "Kinh độ λ (°Đ)", "h_Hav(n, F) (m)", "h_Man(n, F) (m)", "Vai trò trên đồ thị"],
        node_rows,
        [1.2, 2.7, 2.7, 2.6, 2.6, 4.2],
        align_cols=[WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT],
        font_pt=10.5,
    )

    rb.add_table(
        "Tập cung có hướng và kiểm chứng bất đẳng thức nhất quán h_Hav(u) ≤ w(u,v) + h_Hav(v)",
        ["Chuỗi", "Cung", "Chiều lưu thông", "Trọng số w (m)", "Kiểm tra nhất quán h_Hav(u) ≤ w + h_Hav(v)"],
        [
            ["c1", "A ↔ B", "Hai chiều", "110", "500,0 ≤ 110 + 583,1 (Đạt) · 583,1 ≤ 110 + 500,0 (Đạt)"],
            ["c2", "A → C", "Một chiều", "260", "500,0 ≤ 260 + 380,0 = 640,0 (Đạt)"],
            ["c3", "C ↔ F", "Hai chiều", "410", "380,0 ≤ 410 + 0 (Đạt) · 0 ≤ 410 + 380,0 (Đạt)"],
            ["c4", "C → B", "Một chiều", "240", "380,0 ≤ 240 + 583,1 = 823,1 (Đạt)"],
            ["c5", "B → D", "Một chiều", "380", "583,1 ≤ 380 + 300,0 = 680,0 (Đạt)"],
            ["c6", "A → D", "Một chiều", "320", "500,0 ≤ 320 + 300,0 = 620,0 (Đạt)"],
            ["c7", "D → E", "Một chiều", "155", "300,0 ≤ 155 + 150,0 = 305,0 (Đạt)"],
            ["c8", "E → F", "Một chiều", "155", "150,0 ≤ 155 + 0 = 155,0 (Đạt)"],
        ],
        [1.3, 1.8, 2.5, 2.4, 8.0],
        align_cols=[WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT],
        font_pt=10.5,
    )

    rb.p("Theo quy ước bảng Nút của HTTTKG-04B (tr. 23, dấu + vào, dấu − ra) [1], danh sách chuỗi kề của 6 nút là: A: {+c1, −c1, −c2, −c6}; B: {+c1, −c1, +c4, −c5}; C: {+c2, +c3, −c3, −c4}; D: {+c5, +c6, −c7}; E: {+c7, −c8}; F: {+c3, −c3, +c8}. Bảng 3.3 trình bày diễn biến từng bước khi tìm đường từ A đến F:")

    rb.add_table(
        "Theo dõi từng bước thực thi Dijkstra và A* (Haversine) trên đồ thị 6 nút A–B–C–D–E–F",
        ["Bước", "Dijkstra (chốt u, g(u))", "Trạng thái nới lỏng Dijkstra", "A* Haversine (chốt u, f=g+h)", "Hàng đợi A* sau bước"],
        [
            ["1", "Chốt A (0)", "Đẩy B(110), C(260), D(320)", "Chốt A (0+500 = 500)", "D(620), C(640), B(693,1)"],
            ["2", "Chốt B (110)", "Thử B→D: 110+380=490 > 320 (bỏ qua)", "Chốt D (320+300 = 620)", "E(625), C(640), B(693,1)"],
            ["3", "Chốt C (260)", "Đẩy F(260+410 = 670); KHÔNG dừng sớm!", "Chốt E (475+150 = 625)", "F(630), C(640), B(693,1)"],
            ["4", "Chốt D (320)", "Mở E(320+155 = 475)", "Chốt F (630+0 = 630) → DỪNG!", "Tuyến: A→D→E→F (630 m, 4 nút xét)"],
            ["5", "Chốt E (475)", "Cập nhật F từ 670 xuống 475+155 = 630", "—", "—"],
            ["6", "Chốt F (630) → DỪNG!", "Tuyến: A→D→E→F (630 m, 6/6 nút xét)", "—", "—"],
        ],
        [1.1, 3.2, 4.7, 3.6, 3.4],
        align_cols=[WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        font_pt=10.0,
    )

    rb.p(
        "Kết quả tổng hợp trên đồ thị 6 nút (đã kiểm chứng khớp 100% bằng Python trong tệp results/toy_graph_6nodes.json, Hình 3.1): "
        "(i) BFS duyệt tuần tự A → B → C → D → F (5 nút) và trả về tuyến ít cung nhất A → C → F chỉ gồm 2 cung nhưng dài 670 m (dài hơn tối ưu +40 m); "
        "(ii) Dijkstra tìm đúng tuyến tối ưu A → D → E → F dài 630 m (3 cung) nhưng phải chốt toàn bộ 6/6 nút; "
        "(iii) A* với heuristic Haversine tìm đúng tuyến 630 m nhưng chỉ chốt 4/6 nút (giảm 33,3% so với Dijkstra, bỏ qua hoàn toàn B và C); "
        "(iv) phần mở rộng Greedy Best-First Search chỉ xét h_Hav nên trên đồ thị này tình cờ đi theo D(300) → E(150) → F(0) cho 630 m, nhưng nếu một nút có h nhỏ dẫn vào nhánh dài (hoặc ngõ cụt), Greedy không có bảo đảm tối ưu; "
        "(v) phản ví dụ A* dùng Manhattan: tại D và E, khoảng cách thực tối ưu đến F là 310 m và 155 m, nhưng Manhattan lại ước lượng quá thành h_Man(D) = 420 m và h_Man(E) = 210 m, khiến f_Man(C) = 260 + 380 = 640 < f_Man(D) = 320 + 420 = 740; A* Manhattan chốt C rồi dừng sớm ở F với tuyến sai A → C → F dài 670 m! "
        "Cuối cùng, ở chiều ngược F → A, do các cung A→D, D→E, E→F đều một chiều nên lộ trình buộc phải đi vòng qua F → C → B → A dài 760 m (+130 m so với chiều đi)."
    )
    rb.add_figure(
        "fig_3_1_toy_6node_comparison.png",
        "Ví dụ đồ thị 6 nút A–B–C–D–E–F (a) và kết quả đối chứng BFS, Dijkstra, A* Haversine, A* Manhattan phản ví dụ cùng chiều ngược F→A (b).",
    )


def build_chapter_4(rb: ReportBuilder) -> None:
    rb.chapter(4, "Thiết kế, cài đặt và thực nghiệm")

    ds = EXP["dataset_statistics"]
    raw = ds["raw_osm"]
    flt = ds["filtering"]
    seg = ds["segmentation_before_wcc"]
    cmp = ds["components"]
    fin = ds["final_graph_wcc0"]
    hc = EXP["heuristic_consistency_check"]
    bm = EXP["benchmark_500_pairs"]
    eff = bm["efficiency_comparison"]

    # 4.1
    rb.h2("4.1. Yêu cầu chức năng của hệ thống")
    rb.p(
        "Hệ thống tìm đường được thiết kế như một ứng dụng Web kết hợp máy chủ Python cục bộ và cơ sở dữ liệu SQLite, đáp ứng đầy đủ năm nhóm yêu cầu chức năng cốt lõi được đặc tả trong Bảng 4.1:"
    )
    rb.add_table(
        "Đặc tả các yêu cầu chức năng của hệ thống tìm đường OSM",
        ["Mã", "Chức năng", "Mô tả chi tiết xử lý và kết quả hiển thị"],
        [
            ["F1", "Chọn điểm đi (A) và điểm đến (B)", "Cho phép chọn từ danh sách các địa danh tiêu biểu quanh ĐH Điện lực, chọn từ bộ kịch bản kiểm thử mẫu, hoặc bấm trực tiếp bất kỳ vị trí nào trên bản đồ Web để tự động gắn (snap) vào nút giao lộ gần nhất; hỗ trợ nút đảo chiều A ↔ B."],
            ["F2", "Chọn thuật toán tìm đường", "Hỗ trợ chạy độc lập từng thuật toán A* (Haversine), Dijkstra hoặc BFS (ít đoạn), đồng thời có chế độ So sánh chạy song song cả ba thuật toán trên cùng cặp điểm A–B."],
            ["F3", "Trực quan hóa tuyến và không gian tìm kiếm", "Vẽ nổi bật tuyến đường tối ưu (xanh lá), tuyến đối chứng BFS khi khác biệt (cam nét đứt), các mũi tên một chiều, đoạn nét đứt snap từ vị trí bấm tới nút, và bật/tắt tập nút đã xét của từng thuật toán."],
            ["F4", "Thống kê định lượng và chỉ dẫn lộ trình", "Hiển thị khoảng cách chim bay, tổng độ dài đường bộ (m), số đoạn cung, số nút đã xét (visited), số nút mở rộng (generated), thời gian chạy (ms) và danh sách chặng phố chi tiết kèm trạng thái một/hai chiều."],
            ["F5", "Xử lý ngoại lệ và cảnh báo giao thông", "Phát hiện chính xác và thông báo rõ trường hợp không có đường đi có hướng do một chiều hoặc khác thành phần liên thông mạnh SCC, cũng như trường hợp A ≡ B (0,0 m)."],
        ],
        [1.2, 4.4, 10.4],
        align_cols=[WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        font_pt=10.5,
    )

    # 4.2
    rb.h2("4.2. Kiến trúc tổng thể hệ thống")
    rb.p(
        "Hệ thống được xây dựng theo kiến trúc năm tầng nối tiếp khép kín (Hình 4.1a): "
        "Tầng 1 tiếp nhận dữ liệu XML OpenStreetMap (epu_area.osm); "
        "Tầng 2 thực hiện tiền xử lý không gian – tô pô (preprocess.py + geo.py); "
        "Tầng 3 lưu trữ dữ liệu đã chuẩn hóa 3NF/BCNF vào SQLite (epu_routing.db) và các tệp trao đổi CSV/JSON; "
        "Tầng 4 cung cấp lõi thuật toán tìm đường, snap nút và API HTTP (/api/bootstrap, /api/snap, /api/route trong algorithms.py và server.py); "
        "Tầng 5 hiển thị bản đồ Web Canvas tương tác (web/index.html, app.js) đồng thời kết nối bộ kiểm chứng độc lập bằng NetworkX và Playwright Chrome (experiments.py, verify_web_playwright.py)."
    )

    # 4.3
    rb.h2("4.3. Tiền xử lý dữ liệu OpenStreetMap")
    rb.p(
        "Quá trình tiền xử lý chuyển đổi tệp XML thô epu_area.osm (18.528 node, 5.318 way, 105 relation) thành đồ thị tìm đường chuẩn trải qua năm bước tuần tự trong preprocess.py:"
    )
    rb.bullet("Bước 1 — Lọc thẻ highway và quyền truy cập: ", f"Trong {vi(raw['highway_ways_total'])} way có thẻ highway, hệ thống giữ lại {flt['kept_ways_before_wcc']} way giao thông đô thị gồm 9 nhóm đường chính (primary 30, secondary 25, tertiary 5, residential 102, unclassified 3, living_street 1, primary_link 5, secondary_link 4) và 149 ngõ service có tên phố rõ ràng. Loại bỏ 722 way không phù hợp gồm lối đi bộ (310), service không tên (228), đường nội bộ access=private/no (127), bãi đỗ/lối ra vào (33), cao tốc trên cao Vành đai 3 motorway/motorway_link (12), đường đang thi công/quy hoạch (8), làn buýt riêng (3) và đường mòn (1).")
    rb.bullet("Bước 2 — Xử lý chiều lưu thông oneway: ", f"Chuẩn hóa các thẻ oneway=yes/1/true, oneway=-1 (đảo ngược thứ tự đỉnh), junction=roundabout (mặc định một chiều) và đường hai chiều. Sau bước lọc còn 58 way một chiều (oneway=yes) và 266 way hai chiều (ghi chú: 1 way có oneway=-1 trong XML thô bị loại ở bước 1 do mang nhãn access=private; logic xử lý oneway=-1 vẫn được kiểm chứng bằng unit test tổng hợp).")
    rb.bullet("Bước 3 — Tách way tại các giao lộ: ", f"Đếm số lần xuất hiện của từng OSM node trên tập way đã lọc. Mọi nút đầu/cuối way hoặc nút xuất hiện từ 2 lần trở lên được xác định là nút đồ thị (493 nút). Mỗi way được cắt tại các nút này thành {seg['raw_segments_split']} đoạn hình học mà vẫn giữ nguyên toàn bộ chuỗi vertex trung gian để bảo toàn chiều dài đường cong.")
    rb.bullet("Bước 4 — Tính trọng số và hợp nhất cung song song: ", f"Mỗi đoạn được tính đồng thời độ dài Haversine (làm trọng số chính), Vincenty WGS-84, UTM 48N và VN-2000 3° bằng cách cộng dồn qua các vertex trung gian; phát sinh 2 cặp song song được giữ cung ngắn hơn, cho {vi(seg['directed_edges_before_wcc'])} cung có hướng.")
    rb.bullet("Bước 5 — Phân tích liên thông và loại phần rời rạc: ", f"Phát hiện 4 thành phần liên thông yếu (WCC) có kích thước [487, 2, 2, 2]. Hệ thống loại bỏ 3 thành phần rời rạc nhỏ bị cắt cụt ở biên hoặc chưa nối thông (Hẻm 208/2/18 phố Trần Cung, Đường B2 Làng Quốc Tế Thăng Long, Hẻm 208/2/24 phố Trần Cung — mỗi phần 2 nút, 2 cung), giữ lại thành phần liên thông yếu lớn nhất WCC-0 gồm {vi(fin['nodes'])} nút và {vi(fin['directed_edges'])} cung có hướng (320 way). Bên trong WCC-0, phân tích thành phần liên thông mạnh (Kosaraju/Tarjan) ghi nhận 17 SCC với SCC-0 lớn nhất gồm 464 nút (95,28%) và 16 SCC nhỏ kích thước 1–4 nút do ảnh hưởng đường một chiều và biên bản đồ. Toàn bộ thống kê phễu xử lý được tổng hợp trong Bảng 4.2 và Hình 4.1b.")

    rb.add_table(
        "Thống kê quá trình tiền xử lý phễu dữ liệu OpenStreetMap (epu_area.osm)",
        ["Giai đoạn xử lý", "Số nút", "Số way / đoạn", "Số cung có hướng", "Ghi chú kỹ thuật"],
        [
            ["Dữ liệu XML thô (24/12/2026)", "18.528", "5.318 way (1.046 highway)", "—", "Bao gồm cả tòa nhà, công viên, lối đi bộ"],
            ["Sau lọc đường đô thị & access", "—", "324 way giữ lại (loại 722)", "—", "58 way 1 chiều + 266 way 2 chiều"],
            ["Sau tách way tại giao lộ", "493", "634 đoạn hình học", "1.161", "Giữ nguyên vertex đường cong; gộp 2 cung song song"],
            ["Sau loại 3 WCC rời rạc (WCC-0)", "487", "320 way", "1.155", "105 cung 1 chiều + 1.050 cung 2 chiều; 427 nút trong bbox"],
        ],
        [4.2, 1.6, 3.6, 2.4, 4.2],
        align_cols=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT],
        font_pt=10.5,
    )
    rb.add_figure(
        "fig_4_1_architecture_pipeline.png",
        "Kiến trúc 5 tầng của hệ thống tìm đường OSM (a) và phễu thống kê tiền xử lý mạng đường khu vực ĐH Điện lực (b).",
    )

    # 4.4
    rb.h2("4.4. Cơ sở dữ liệu quan hệ: bảng Way, Node, Edge")
    rb.p(
        "Tuân theo nguyên tắc chuẩn hóa 3NF/BCNF đã trình bày tại mục 2.6 [1, 6], cơ sở dữ liệu epu_routing.db tổ chức thành ba bảng quan hệ có bật ràng buộc khóa ngoại PRAGMA foreign_keys = ON và 5 chỉ mục tìm kiếm (idx_edge_from, idx_edge_to, idx_edge_way, idx_node_lat_lon, idx_way_highway). "
        "Cột geometry_json trong bảng Edge là phi chuẩn hóa có chủ đích tại lớp lưu trữ hình học nhằm vẽ bản đồ Canvas nhanh chỉ với một truy vấn JOIN giữa Edge và Way. "
        "Bảng 4.3 mô tả cấu trúc chi tiết các cột và ràng buộc, còn Bảng 4.4 trích xuất mẫu bản ghi thực tế từ epu_routing.db."
    )
    rb.add_table(
        "Thiết kế lược đồ ba bảng Way, Node, Edge trong cơ sở dữ liệu SQLite epu_routing.db",
        ["Tên bảng", "Số dòng", "Các trường dữ liệu và ràng buộc toàn vẹn"],
        [
            ["Way", "320", "way_id (INTEGER PK), name (TEXT), highway (TEXT NOT NULL), oneway (TEXT CHECK IN ('yes','-1','no')), lanes, maxspeed, surface."],
            ["Node", "487", "node_id (INTEGER PK), lat, lon (REAL WGS-84), utm_easting, utm_northing, vn2000_x, vn2000_y, in_degree, out_degree, scc_id, in_bbox."],
            ["Edge", "1.155", "edge_id (INTEGER PK AUTOINCREMENT), from_node (FK→Node), to_node (FK→Node), way_id (FK→Way), length_m (>0), vincenty_m, utm_m, vn2000_m, is_oneway (0|1), geometry_json, UNIQUE(from_node, to_node)."],
        ],
        [2.2, 1.8, 12.0],
        align_cols=[WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT],
        font_pt=10.5,
    )

    sample_db_rows = []
    for e in EDGE_SAMPLE[:5]:
        sample_db_rows.append([
            e["edge_id"],
            e["from_node"],
            e["to_node"],
            e["way_id"],
            vf(float(e["length_m"]), 2),
            "1 chiều" if int(e["is_oneway"]) == 1 else "2 chiều",
        ])
    rb.add_table(
        "Trích 5 bản ghi thực tế từ bảng Edge kết xuất sang exports/edges.csv",
        ["edge_id", "from_node (FK)", "to_node (FK)", "way_id (FK)", "length_m (Haversine)", "Chiều"],
        sample_db_rows,
        [1.8, 3.2, 3.2, 2.4, 3.2, 2.2],
        align_cols=[WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.CENTER],
        font_pt=10.5,
    )

    # 4.5
    rb.h2("4.5. Gắn điểm người dùng bấm vào nút gần nhất (Snap-to-node)")
    rb.p(
        "Trong thực tế tương tác trên bản đồ Web, tọa độ con trỏ chuột (lat_click, lon_click) mà người dùng bấm thường nằm bên trong khuôn viên tòa nhà, công viên hoặc vỉa hè chứ ít khi trùng khít với tọa độ nút giao lộ trong bảng Node. "
        "Dựa trên quan hệ topology điểm–điểm trong slide HTTTKG-04B (tr. 36: “Gần nhất với — is nearest to” và “Trong giới hạn — is within”), hàm snap_to_nearest_node(lat, lon) duyệt toàn bộ tập đỉnh hợp lệ của WCC-0, "
        "tính khoảng cách Haversine tới từng nút và trả về nút v* có khoảng cách nhỏ nhất kèm độ lệch snap (m)."
    )
    rb.p(
        "Trên giao diện Web (Hình 4.5), khi người dùng bấm điểm xuất phát trong khuôn viên Trường Đại học Điện lực và điểm đích ở khu dân cư phía Đông đường Nguyễn Phong Sắc, "
        "hệ thống lần lượt gắn điểm A về nút #5698186533 trên trục Hoàng Quốc Việt (độ lệch Snap A = 47,7 m) và điểm B về nút #5701566642 (độ lệch Snap B = 34,5 m), "
        "đồng thời vẽ đường nét đứt nối từ vị trí bấm tới nút giao lộ để người dùng quan sát trực tiếp phần khoảng cách đi bộ tiếp cận mạng đường."
    )

    # 4.6
    rb.h2("4.6. Giao diện và đoạn mã chính")
    rb.p(
        "Giao diện Web của hệ thống (web/index.html, styles.css, app.js) được thiết kế theo phong cách bản đồ kỹ thuật sáng rõ với hai vùng chức năng: "
        "bảng điều khiển bên trái (chọn điểm đi/đến, chọn nhanh 8 kịch bản kiểm thử, chuyển đổi thuật toán So sánh/A*/Dijkstra/BFS, bảng kết quả đối chiếu và chỉ dẫn theo tên phố) "
        "và vùng bản đồ Canvas bên phải (lớp công trình nền, công viên, mũi tên một chiều, thước tỷ lệ mét động, kim chỉ hướng Bắc và bảng chú giải). "
        "Dưới đây là hai đoạn mã lõi trực tiếp đảm nhiệm phép tính khoảng cách, snap nút và tìm kiếm A* trong geo.py và algorithms.py."
    )
    rb.code_block(
        "Đoạn mã 4.1: Hàm Haversine (geo.py) và hàm Snap điểm bấm (algorithms.py)",
        "def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:\n"
        "    if lat1 == lat2 and lon1 == lon2:\n"
        "        return 0.0\n"
        "    phi1, phi2 = math.radians(lat1), math.radians(lat2)\n"
        "    d_phi, d_lam = math.radians(lat2 - lat1), math.radians(lon2 - lon1)\n"
        "    sin_dp, sin_dl = math.sin(d_phi * 0.5), math.sin(d_lam * 0.5)\n"
        "    a = sin_dp * sin_dp + math.cos(phi1) * math.cos(phi2) * sin_dl * sin_dl\n"
        "    a = min(1.0, max(0.0, a))\n"
        "    return 2.0 * 6_371_000.0 * math.asin(math.sqrt(a))\n\n"
        "def snap_to_nearest_node(self, lat: float, lon: float) -> SnapResult:\n"
        "    best_id, best_lat, best_lon, best_dist = -1, 0.0, 0.0, math.inf\n"
        "    for nid, n_lat, n_lon in self._node_coords:\n"
        "        d = haversine_m(lat, lon, n_lat, n_lon)\n"
        "        if d < best_dist:\n"
        "            best_dist, best_id = d, nid\n"
        "            best_lat, best_lon = n_lat, n_lon\n"
        "    return SnapResult(best_id, best_lat, best_lon, float(lat), float(lon), best_dist)"
    )
    rb.code_block(
        "Đoạn mã 4.2: Vòng lặp chính thuật toán A* với heuristic Haversine (algorithms.py)",
        "def astar(self, start: int, goal: int, heuristic_fn=None) -> RouteResult:\n"
        "    self._validate_endpoints(start, goal)\n"
        "    h_fn = heuristic_fn or self.haversine_heuristic\n"
        "    t0 = time.perf_counter_ns()\n"
        "    h_start = h_fn(start, goal)\n"
        "    g_score, discovered, closed = {start: 0.0}, {start}, set()\n"
        "    parent_edge, visited_order = {}, []\n"
        "    heap = [(h_start, h_start, start)]\n"
        "    while heap:\n"
        "        _, _, u = heapq.heappop(heap)\n"
        "        if u in closed:\n"
        "            continue\n"
        "        closed.add(u); visited_order.append(u)\n"
        "        if u == goal:\n"
        "            path, edges, total_m = self._reconstruct_path(start, goal, parent_edge)\n"
        "            elapsed = (time.perf_counter_ns() - t0) / 1_000_000.0\n"
        "            return RouteResult(\n"
        "                'astar', True, start, goal, path, edges, total_m,\n"
        "                len(edges), len(visited_order), len(discovered), visited_order, elapsed\n"
        "            )\n"
        "        g_u = g_score[u]\n"
        "        for edge in self.adj[u]:\n"
        "            v = int(edge['to_node'])\n"
        "            if v in closed:\n"
        "                continue\n"
        "            new_g = g_u + float(edge['length_m'])\n"
        "            if new_g < g_score.get(v, math.inf):\n"
        "                g_score[v] = new_g; parent_edge[v] = edge; discovered.add(v)\n"
        "                h_v = h_fn(v, goal)\n"
        "                heapq.heappush(heap, (new_g + h_v, h_v, v))\n"
        "    elapsed = (time.perf_counter_ns() - t0) / 1_000_000.0\n"
        "    return RouteResult('astar', False, start, goal, visited_count=len(visited_order),\n"
        "                       generated_count=len(discovered), visited_order=visited_order, elapsed_ms=elapsed)"
    )

    # 4.7
    rb.h2("4.7. Dữ liệu thực nghiệm và kiểm tra tính nhất quán heuristic")
    rb.p(
        f"Dữ liệu thực nghiệm được trích xuất từ bản chụp OpenStreetMap [7] API v0.6 ngày {ds['download_date']} "
        f"trên khung tọa độ [21,041°B; 105,781°Đ] → [21,051°B; 105,794°Đ] (diện tích {vf(ds['bbox_area_km2'], 4)} km²), bao phủ Trường Đại học Điện lực, Học viện Kĩ thuật Quân sự, Bệnh viện E, Học viện Chính trị Quốc gia Hồ Chí Minh, Chợ Nghĩa Tân và các tuyến trục Hoàng Quốc Việt, Phạm Văn Đồng, Nguyễn Phong Sắc, Trần Cung, Đặng Thùy Trâm, Phạm Tuấn Tài, Trần Quốc Hoàn. "
        f"Đồ thị thực nghiệm WCC-0 gồm {vi(fin['nodes'])} nút, {vi(fin['directed_edges'])} cung có hướng (tổng độ dài Haversine {vf(ds['geodesy_totals']['total_haversine_m'], 2)} m) và {vi(fin['ways'])} tuyến đường (phân bố chi tiết theo cấp đường ở Bảng 4.5). "
        f"Trên đồ thị này, kiểm tra vét cạn tính nhất quán h(u) ≤ w(u,v) + h(v) qua {hc['goals_checked']} đỉnh đích ngẫu nhiên × {vi(hc['edges_per_goal'])} cung = {vi(hc['total_edge_checks'])} phép thử cho kết quả 0 vi phạm (max_excess_m = 0,0 m)."
    )
    rb.add_table(
        "Phân bố cấp đường của 320 tuyến (Way) và 1.155 cung (Edge) trong mạng WCC-0",
        ["Cấp đường OSM (highway)", "Số Way", "Số cung có hướng", "Tỷ lệ cung (%)", "Đặc trưng trong khu vực ĐH Điện lực"],
        [
            ["residential", "101", "506", "43,81%", "Đường khu dân cư Nghĩa Tân, Trần Cung, Đặng Thùy Trâm, Phạm Tuấn Tài"],
            ["service (có tên phố/ngõ)", "146", "442", "38,27%", "Ngõ 234, Ngõ 238, Ngõ 487 Hoàng Quốc Việt, ngách khu tập thể"],
            ["secondary", "25", "84", "7,27%", "Đường Hoàng Quốc Việt (tách 2 làn 1 chiều), Nguyễn Phong Sắc, Trần Cung"],
            ["tertiary", "5", "56", "4,85%", "Phố Tôn Quang Phiệt, Phố Tô Hiệu, Phố Nghĩa Tân"],
            ["primary & primary_link", "35", "50", "4,33%", "Đường Phạm Văn Đồng và các nhánh rẽ nút giao Hoàng Quốc Việt"],
            ["unclassified / secondary_link / living_street", "8", "17", "1,47%", "Đoạn nối Trần Quốc Hoàn và đường nội khu dân sinh"],
        ],
        [4.2, 1.6, 2.5, 2.1, 5.6],
        align_cols=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT],
        font_pt=10.0,
    )

    # 4.8
    rb.h2("4.8. Kịch bản kiểm thử trên ứng dụng")
    rb.p(
        "Để đánh giá toàn diện hệ thống theo đúng đề cương, 8 kịch bản kiểm thử thực tế (S1 đến S7, trong đó S4 chia hai chiều S4a/S4b) đã được chạy tự động qua cả Python và giao diện trình duyệt Playwright Chrome, bao phủ đầy đủ các nhóm tình huống: cặp gần, cặp trung bình, cặp xa xuyên vùng, cặp có đường một chiều thuận/ngược (Hình 4.3), cặp không có đường đi (Hình 4.4b), cặp BFS đi vòng dài hơn tối ưu (Hình 4.2, Hình 4.4a), và thao tác bấm bản đồ snap hai điểm (Hình 4.5)."
    )
    rb.add_figure(
        "fig_4_2_ui_epu_market.png",
        "Kịch bản S7 (ĐH Điện lực → Chợ Nghĩa Tân): A* và Dijkstra cùng tìm tuyến tối ưu 1.863,3 m (30 đoạn), A* chỉ xét 82 nút so với 414 nút của Dijkstra (−80,19%), trong khi BFS đi vòng 2.330,8 m.",
    )
    rb.add_figure(
        "fig_4_3_ui_oneway_pair.png",
        "Kịch bản S4a và S4b (ĐH Điện lực ↔ Trường CĐ Du lịch Hà Nội): minh họa tác động đường một chiều Hoàng Quốc Việt làm lộ trình đảo chiều tăng từ 138,3 m lên 996,1 m (gấp 7,20×).",
    )
    rb.add_figure(
        "fig_4_4_ui_bfs_and_unreachable.png",
        "Kịch bản S6 chứng minh BFS (30 đoạn = 3.053,8 m) dài hơn tối ưu (+1.586,1 m) (a) và kịch bản S5 không tồn tại đường đi có hướng từ Ngõ 641 Phạm Văn Đồng (SCC-1) về ĐH Điện lực (b).",
    )
    rb.add_figure(
        "fig_4_5_ui_click_snap.png",
        "Minh họa chức năng mục 4.5: bấm chọn trực tiếp hai vị trí ngoài đường trên bản đồ, hệ thống tự động gắn Snap A (47,7 m) và Snap B (34,5 m) về nút giao lộ gần nhất.",
    )

    # 4.9
    rb.h2("4.9. Bảng so sánh BFS, Dijkstra và A* trên các kịch bản")
    rb.p(
        "Bảng 4.6 tổng hợp toàn bộ kết quả đo đạc tự chạy (lặp 50 lần cho mỗi truy vấn để ổn định thời gian thực thi trung bình) của ba thuật toán BFS, Dijkstra và A* trên tất cả 8 kịch bản kiểm thử."
    )
    scen_labels = {
        "S1_near": "S1: ĐH ĐL → TDP Hoàng 18 (Gần)",
        "S2_medium": "S2: ĐH ĐL → Viện Đo đạc (TB)",
        "S3_far": "S3: Hoàng 16 → THCS Nghĩa Tân (Xa)",
        "S4a_oneway_forward": "S4a: ĐH ĐL → CĐ Du lịch (Thuận 1C)",
        "S4b_oneway_reverse": "S4b: CĐ Du lịch → ĐH ĐL (Ngược 1C)",
        "S5_unreachable": "S5: Ngõ 641 PVĐ → ĐH ĐL (Đứt SCC)",
        "S6_bfs_longer": "S6: ĐH ĐL → NBK (BFS > Tối ưu)",
        "S7_epu_market": "S7: ĐH ĐL → Chợ Nghĩa Tân",
    }
    scen_rows = []
    for sc in EXP["explicit_scenarios"]:
        b = sc["algorithms"]["bfs"]
        d = sc["algorithms"]["dijkstra"]
        a = sc["algorithms"]["astar"]
        len_b = f"{vf(b['total_length_m'],2)} ({b['segment_count']}đ)" if b["found"] else "Không thấy"
        len_d = f"{vf(d['total_length_m'],2)} ({d['segment_count']}đ)" if d["found"] else "Không thấy"
        len_a = f"{vf(a['total_length_m'],2)} ({a['segment_count']}đ)" if a["found"] else "Không thấy"
        red_pct = vf((1.0 - a["visited_count"] / d["visited_count"]) * 100.0, 1) + "%" if d["visited_count"] > 0 else "0%"
        scen_rows.append([
            scen_labels.get(sc["id"], sc["id"]),
            len_b,
            f"{b['visited_count']} nút\n({vf(b['avg_elapsed_ms'],4)} ms)",
            len_d,
            f"{d['visited_count']} nút\n({vf(d['avg_elapsed_ms'],4)} ms)",
            len_a,
            f"{a['visited_count']} nút (−{red_pct})\n({vf(a['avg_elapsed_ms'],4)} ms)",
        ])
    rb.add_table(
        "So sánh chi tiết BFS, Dijkstra và A* trên 8 kịch bản thực tế quanh Trường ĐH Điện lực",
        ["Kịch bản", "BFS: Dài m (Đoạn)", "BFS: Xét / TG", "Dijkstra: Dài m (Đoạn)", "Dij: Xét / TG", "A*: Dài m (Đoạn)", "A*: Xét / TG"],
        scen_rows,
        [3.3, 2.1, 2.0, 2.1, 2.0, 2.1, 2.4],
        align_cols=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT],
        font_pt=9.2,
    )

    # 4.10
    rb.h2("4.10. Kiểm chứng kết quả với NetworkX trên 500 cặp ngẫu nhiên")
    rb.p(
        f"Để loại trừ hoàn toàn sai sót cục bộ hoặc thiên vị khi chọn mẫu kịch bản, nhóm triển khai kiểm chứng trên {bm['pair_count']} cặp điểm xuất phát – đích rút mẫu ngẫu nhiên (seed = {bm['seed']}, mỗi truy vấn lặp {bm['repeats_per_query']} lần) và đối chiếu trực tiếp từng cặp một với thư viện đồ thị chuẩn NetworkX [8] (hàm dijkstra_path_length và shortest_path_length). Kết quả thống kê tổng hợp được trình bày tại Bảng 4.7, trích mẫu từng cặp ở Bảng 4.8 và trực quan hóa trên Hình 4.6."
    )
    met = bm["metrics"]
    rb.add_table(
        "Kết quả tổng hợp kiểm chứng với NetworkX trên 500 cặp ngẫu nhiên (WCC-0)",
        ["Chỉ tiêu đo đạc (500 cặp ngẫu nhiên)", "BFS (không trọng số)", "Dijkstra (Min-Heap)", "A* (Heuristic Haversine)"],
        [
            ["Độ khớp tuyệt đối với NetworkX", "500/500 (sai số 0 đoạn)", "500/500 (max err = 0,0 m)", "500/500 (max err = 0,0 m)"],
            ["Độ dài tuyến trung bình (m)", vf(met["bfs_length_m"]["mean"], 2), vf(met["optimal_length_m"]["mean"], 2), vf(met["optimal_length_m"]["mean"], 2)],
            ["Độ dài trung vị / P95 (m)", f"{vf(met['bfs_length_m']['median'],1)} / {vf(met['bfs_length_m']['p95'],1)}", f"{vf(met['optimal_length_m']['median'],1)} / {vf(met['optimal_length_m']['p95'],1)}", f"{vf(met['optimal_length_m']['median'],1)} / {vf(met['optimal_length_m']['p95'],1)}"],
            ["Số đoạn cung trung bình", vf(met["bfs_segments"]["mean"], 3), vf(met["optimal_segments"]["mean"], 3), vf(met["optimal_segments"]["mean"], 3)],
            ["Số nút đã xét trung bình (Mean)", vf(met["bfs_visited"]["mean"], 3), vf(met["dijkstra_visited"]["mean"], 3), vf(met["astar_visited"]["mean"], 3)],
            ["Số nút đã xét trung vị / P95", f"{vf(met['bfs_visited']['median'],1)} / {vf(met['bfs_visited']['p95'],1)}", f"{vf(met['dijkstra_visited']['median'],1)} / {vf(met['dijkstra_visited']['p95'],1)}", f"{vf(met['astar_visited']['median'],1)} / {vf(met['astar_visited']['p95'],1)}"],
            ["Số nút mở rộng (generated) TB", vf(met["bfs_generated"]["mean"], 2), vf(met["dijkstra_generated"]["mean"], 2), vf(met["astar_generated"]["mean"], 2)],
            ["Thời gian chạy trung bình (ms)", vf(met["bfs_time_ms"]["mean"], 4), vf(met["dijkstra_time_ms"]["mean"], 4), vf(met["astar_time_ms"]["mean"], 4)],
            ["Thời gian chạy trung vị (ms)", vf(met["bfs_time_ms"]["median"], 4), vf(met["dijkstra_time_ms"]["median"], 4), vf(met["astar_time_ms"]["median"], 4)],
        ],
        [5.2, 3.6, 3.6, 3.6],
        align_cols=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER],
        font_pt=10.0,
    )

    sample_500 = []
    for r in BENCH_ROWS[:8]:
        sample_500.append([
            r["pair_id"],
            f"{r['start_node']} → {r['goal_node']}",
            vf(float(r["nx_optimal_length_m"]), 2),
            vf(float(r["bfs_length_m"]), 2),
            f"+{vf(float(r['bfs_excess_m']), 2)}",
            r["dijkstra_visited"],
            r["astar_visited"],
            vf(float(r["astar_abs_err_m"]), 1),
        ])
    rb.add_table(
        "Trích 8 cặp đầu tiên trong 500 cặp kiểm chứng ngẫu nhiên (results/benchmark_500.csv)",
        ["STT", "Cặp nút (Start → Goal)", "NetworkX (m)", "BFS (m)", "Dư BFS (m)", "Dij xét", "A* xét", "Sai số A* (m)"],
        sample_500,
        [1.0, 4.4, 2.0, 2.0, 1.8, 1.5, 1.5, 1.8],
        align_cols=[WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT],
        font_pt=9.5,
    )
    rb.p("*Ghi chú Bảng 4.8: Cột Dư BFS được tính trực tiếp từ độ dài thực chưa làm tròn (nên ở dòng 7–8 có thể lệch 0,01 m so với hiệu hai cột đã làm tròn tới 2 chữ số thập phân).", italic=True, size_pt=10.5, space_after=6.0)
    rb.add_figure(
        "fig_4_6_benchmark_500_pairs.png",
        "Tổng hợp kết quả kiểm chứng 500 cặp ngẫu nhiên với NetworkX: (a) nút xét TB, (b) phân tán nút xét theo độ dài, (c) phân bố độ lệch BFS và (d) thời gian chạy.",
    )

    # 4.11
    rb.h2("4.11. Nhận xét và trả lời ba câu hỏi nghiên cứu ở mục 1.3")
    rb.p(
        "Đối chiếu trực tiếp kết quả thực nghiệm tự chạy tại mục 4.8–4.10 với ba câu hỏi nghiên cứu đặt ra ở mục 1.3, nhóm tổng hợp các kết luận định lượng tại Bảng 4.9:"
    )
    rb.add_table(
        "Tổng kết trả lời ba câu hỏi nghiên cứu dựa trên số liệu thực nghiệm Chương 4",
        ["Câu hỏi (Mục 1.3)", "Kết luận khẳng định", "Bằng chứng định lượng đo từ hệ thống"],
        [
            [
                "Q1: A* có cho cùng độ dài với Dijkstra và xét ít nút hơn không?",
                "CÓ — Đạt độ dài tối ưu giống hệt Dijkstra và giảm mạnh số nút xét.",
                f"Trên 500 cặp kiểm chứng NetworkX, cả Dijkstra và A* đều có sai số tối đa 0,0 m (khớp 500/500). Số nút xét TB của A* là {vf(met['astar_visited']['mean'],2)} so với {vf(met['dijkstra_visited']['mean'],2)} của Dijkstra (giảm {vf(eff['astar_visited_reduction_vs_dijkstra_pct'],2)}%); thời gian chạy TB nhanh hơn {vf(eff['astar_speedup_vs_dijkstra'],2)}× ({vf(met['astar_time_ms']['mean'],4)} ms vs {vf(met['dijkstra_time_ms']['mean'],4)} ms). Ở S7 (ĐH ĐL → Chợ Nghĩa Tân), A* giảm tới 80,19% nút xét.",
            ],
            [
                "Q2: Đường ít đoạn nhất (BFS) có ngắn nhất theo mét không?",
                "KHÔNG — BFS chỉ tối ưu số đoạn, phần lớn trường hợp đi dài hơn.",
                f"Trong 500 cặp ngẫu nhiên, có tới {eff['bfs_longer_than_optimal_pairs']}/500 cặp ({vf(eff['bfs_longer_than_optimal_pct'],1)}%) mà BFS trả về đường đi dài hơn tối ưu mét (dư TB +{vf(eff['bfs_excess_mean_when_longer_m'],2)} m, tối đa +{vf(eff['bfs_excess_max_m'],2)} m). Ở S6 (ĐH ĐL → Nguyễn Bỉnh Khiêm), BFS chỉ cần 30 đoạn nhưng dài 3.053,81 m, hơn gấp đôi tuyến tối ưu 1.467,75 m (35 đoạn).",
            ],
            [
                "Q3: Đường một chiều làm lộ trình thay đổi thế nào?",
                "Lộ trình bị bất đối xứng mạnh, buộc đi vòng xa hoặc mất kết nối có hướng.",
                f"Trong WCC-0 có 105 cung một chiều tạo ra 17 SCC (11.023/236.682 cặp mất kết nối có hướng). Kịch bản S4a/S4b (ĐH Điện lực ↔ CĐ Du lịch): chiều thuận dài 138,29 m (3 đoạn), chiều ngược buộc đi vòng qua nút giao Phạm Văn Đồng & Phạm Tuấn Tài dài 996,09 m (19 đoạn, gấp 7,20 lần). Kịch bản S5 (Ngõ 641 Phạm Văn Đồng → ĐH ĐL) không có đường đi dù thuộc cùng WCC-0.",
            ],
        ],
        [3.6, 3.8, 8.6],
        align_cols=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        font_pt=10.0,
    )


def build_back_matter(rb: ReportBuilder) -> None:
    ds = EXP["dataset_statistics"]
    fin = ds["final_graph_wcc0"]
    bm = EXP["benchmark_500_pairs"]
    eff = bm["efficiency_comparison"]

    # ---- KẾT LUẬN ----
    rb.unnumbered_chapter("KẾT LUẬN, HẠN CHẾ VÀ HƯỚNG PHÁT TRIỂN")
    rb.h2("1. Kết quả đạt được")
    rb.p(
        f"Đề tài đã hoàn thành việc xây dựng một hệ thống tìm đường hoàn chỉnh dựa trên dữ liệu OpenStreetMap tại khu vực Trường Đại học Điện lực – Hoàng Quốc Việt – Nghĩa Đô (diện tích {vf(ds['bbox_area_km2'],4)} km², mốc 24/12/2026) và gắn kết chặt chẽ giữa lý thuyết Hệ thống thông tin không gian với thực nghiệm phần mềm:"
    )
    rb.bullet("Về nền tảng GIS: ", "Hệ thống hóa đầy đủ mô hình Geoid, Ellipsoid WGS-84 (khắc phục lỗi đảo tên bán trục tại Slide 02A tr. 14 và xác lập chuẩn ECEF bàn tay phải đối chiếu tr. 28–29), lưới chiếu UTM 48N / VN-2000, công thức Haversine (Sinnott, 1984), mô hình Vector Topology cung–nút (04B tr. 23) và chuẩn hóa CSDL 3NF/BCNF (03B tr. 53–54).")
    rb.bullet("Về hệ thống phần mềm: ", f"Tự cài đặt sạch sẽ toàn bộ pipeline Python (XML parser, SQLite epu_routing.db gồm 320 Way, 487 Node, 1.155 Edge), hàm gắn điểm snap-to-node theo quan hệ điểm–điểm, ba thuật toán tìm đường BFS, Dijkstra, A* (Haversine) và giao diện bản đồ Web tương tác kiểm chứng không lỗi qua Playwright Chrome.")
    rb.bullet("Về thực nghiệm và trả lời câu hỏi nghiên cứu: ", f"Kiểm chứng độc lập với NetworkX trên 500 cặp ngẫu nhiên đạt sai số 0,0 m; khẳng định A* Haversine giảm {vf(eff['astar_visited_reduction_vs_dijkstra_pct'],2)}% số nút xét so với Dijkstra, BFS đi dài hơn tối ưu ở {vf(eff['bfs_longer_than_optimal_pct'],1)}% số cặp (tối đa +{vf(eff['bfs_excess_max_m'],2)} m), và đường một chiều khiến cặp đảo chiều trên Hoàng Quốc Việt tăng gấp 7,20 lần (138,29 m → 996,09 m) hoặc gây đứt kết nối cục bộ ở {vi(fin['unreachable_ordered_pairs'])} cặp SCC.")

    rb.h2("2. Hạn chế của đề tài")
    rb.bullet("Dữ liệu giao thông tĩnh: ", "Trọng số cung hiện mới dựa trên chiều dài hình học (m), chưa tích hợp mật độ phương tiện kẹt xe thời gian thực, chu kỳ dừng đèn tín hiệu tại các ngã tư lớn (như nút giao Phạm Văn Đồng – Hoàng Quốc Việt hay Nguyễn Phong Sắc – Trần Quốc Hoàn).")
    rb.bullet("Quy tắc rẽ phức tạp và phân tách phương tiện: ", "Chưa xử lý các relation cấm rẽ trái/quay đầu theo khung giờ cao điểm (turn restrictions) và chưa tách riêng đồ thị cho hai chế độ ô tô và xe máy (một số ngõ hẹp hoặc ngoại lệ oneway:motorcycle=no).")
    rb.bullet("Gắn điểm đầu cuối và phạm vi vùng cắt: ", "Hàm snap hiện gắn điểm bấm về nút giao lộ gần nhất chứ chưa chiếu vuông góc xuống đoạn đường giữa hai giao lộ; đồng thời phạm vi khung cắt 1,5001 km² làm một số điểm sát rìa bản đồ (như Ngõ 641 Phạm Văn Đồng) mất đường quay vòng ngoại biên.")

    rb.h2("3. Hướng phát triển")
    rb.bullet("Tích hợp trọng số thời gian và luật giao thông đầy đủ: ", "Bổ sung hàm chi phí theo thời gian (s) dựa vào thẻ maxspeed và độ trễ rẽ tại ngã tư; mở rộng đồ thị sang mô hình đồ thị cạnh (edge-based graph) để xử lý biển cấm rẽ từ thẻ relation type=restriction của OSM.")
    rb.bullet("Nâng cấp snap điểm–đường và mở rộng quy mô dữ liệu: ", "Cài đặt tách cạnh tạm thời tại hình chiếu vuông góc từ vị trí bấm chuột xuống đoạn phố gần nhất (quan hệ điểm–đường trong HTTTKG-04B tr. 36), kết hợp mở rộng vùng trích xuất ra toàn quận Cầu Giấy và áp dụng thuật toán tăng tốc như Bidirectional A* hoặc Contraction Hierarchies.")

    # ---- TÀI LIỆU THAM KHẢO ----
    rb.unnumbered_chapter("TÀI LIỆU THAM KHẢO")
    refs = [
        "[1] TS. Đào Nam Anh, Bộ bài giảng học phần Hệ thống thông tin không gian (HTTTKG-00 đến HTTTKG-04B), Khoa Điện toán và Công nghệ số năng lượng, Trường Đại học Điện lực, Hà Nội.",
        "[2] R. W. Sinnott, “Virtues of the Haversine”, Sky & Telescope, Vol. 68, No. 2, pp. 158–159, Aug. 1984. (Tài liệu gốc ngoài slide cho công thức Haversine).",
        "[3] E. W. Dijkstra, “A note on two problems in connexion with graphs”, Numerische Mathematik, Vol. 1, pp. 269–271, 1959.",
        "[4] P. E. Hart, N. J. Nilsson, and B. Raphael, “A Formal Basis for the Heuristic Determination of Minimum Cost Paths”, IEEE Transactions on Systems Science and Cybernetics, Vol. 4, No. 2, pp. 100–107, 1968.",
        "[5] S. Aronoff, Geographic Information Systems: A Management Perspective, WDL Publications, Ottawa, 1993.",
        "[6] E. F. Codd, “A Relational Model of Data for Large Shared Data Banks”, Communications of the ACM, Vol. 13, No. 6, pp. 377–387, 1970.",
        "[7] OpenStreetMap contributors, OpenStreetMap API v0.6 Planet Data (khu vực Cầu Giấy, Hà Nội, truy cập ngày 24/12/2026), Open Database License (ODbL) 1.0, https://www.openstreetmap.org/copyright.",
        "[8] A. Hagberg, P. Swart, and D. S. Chult, “Exploring Network Structure, Dynamics, and Function using NetworkX”, Proc. 7th Python in Science Conference (SciPy), pp. 11–15, 2008.",
        "[9] National Geospatial-Intelligence Agency (NGA), Department of Defense World Geodetic System 1984 (WGS 84): Its Definition and Relationships with Local Geodetic Systems, NGA.STND.0036_1.0.0_WGS84 (TR8350.2), 2014.",
    ]
    for rtxt in refs:
        rb.p(rtxt, align=WD_ALIGN_PARAGRAPH.LEFT, size_pt=12.5, space_after=5.0)

    # ---- PHỤ LỤC ----
    rb.unnumbered_chapter("PHỤ LỤC HƯỚNG DẪN CHẠY VÀ MÃ NGUỒN CỐT LÕI")
    rb.h2("Phụ lục A. Hướng dẫn cài đặt môi trường và tái lập thực nghiệm")
    rb.p("Toàn bộ mã nguồn, dữ liệu OpenStreetMap và kịch bản kiểm chứng được tổ chức tại thư mục dự án epu_routing/ trên nền Python 3.11 (thư viện chuẩn sqlite3, heapq, http.server cùng networkx, numpy và playwright để kiểm chứng độc lập). Người dùng có thể tái lập toàn bộ kết quả trong báo cáo qua 4 lệnh sau:")
    rb.code_block(
        "Lệnh chạy tái lập từ thư mục gốc epu_routing/",
        "# 1. Tiền xử lý epu_area.osm -> tạo CSDL epu_routing.db và thư mục exports/\n"
        "python preprocess.py\n\n"
        "# 2. Chạy thực nghiệm 8 kịch bản + kiểm chứng 500 cặp NetworkX -> results/\n"
        "python experiments.py\n\n"
        "# 3. Chạy bộ 9 kiểm thử đơn vị (unit + integration tests)\n"
        "python -m unittest discover -s tests -v\n\n"
        "# 4. Chạy giao diện Web tương tác tại http://127.0.0.1:8085 (hoặc kiểm thử Playwright)\n"
        "python server.py --port 8085\n"
        "python verify_web_playwright.py"
    )

    rb.h2("Phụ lục B. Mã nguồn lõi tiền xử lý tách cung và các thuật toán BFS, Dijkstra, A*")
    prep_lines = (ROOT / "preprocess.py").read_text(encoding="utf-8").splitlines()
    alg_lines = (ROOT / "algorithms.py").read_text(encoding="utf-8").splitlines()
    rb.code_block(
        "Trích đoạn preprocess.py — Phân loại thẻ highway và chuẩn hóa một chiều",
        "\n".join(prep_lines[55:97]),
    )
    rb.code_block(
        "Trích đoạn algorithms.py — Cài đặt BFS, Dijkstra và A* trong lớp RoadGraph",
        "\n".join(alg_lines[287:490]),
    )


def main() -> None:
    rb = ReportBuilder()
    build_front_matter(rb)
    build_chapter_1(rb)
    build_chapter_2(rb)
    build_chapter_3(rb)
    build_chapter_4(rb)
    build_back_matter(rb)
    rb.doc.save(str(OUT_DOCX))
    print(f"Saved draft DOCX successfully to: {OUT_DOCX} ({OUT_DOCX.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
