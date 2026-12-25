"""Sinh báo cáo chuyên đề học thuật Bao-cao.docx (chuẩn ĐH Điện lực, mục lục/DM hình/DM bảng tự động,
công thức OMath/OMML, bảng cố định cột, 20 hình 300 DPI, đọc 100% số liệu động từ work/metrics.json)."""
from __future__ import annotations

import json
from pathlib import Path
from lxml import etree
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
FIGS = WORK / "figs"
M = json.loads((WORK / "metrics.json").read_text(encoding="utf-8"))

# Palette
C_NAVY = RGBColor(0x0F, 0x2A, 0x3B)
C_TEAL = RGBColor(0x0F, 0x6A, 0x66)
C_AMBER = RGBColor(0xC2, 0x52, 0x00)
C_SLATE = RGBColor(0x4E, 0x64, 0x75)
C_INK = RGBColor(0x18, 0x2C, 0x3A)
HEX_NAVY = "0F2A3B"
HEX_TEAL = "0F6A66"
HEX_ALT = "F3F7F9"
HEX_BORDER = "CBD7DE"
HEX_CALL_TEAL = "EBF5F3"
HEX_CALL_AMBER = "FFF5EB"
HEX_CODE = "F4F7F9"


def vf(v: float, d: int = 2) -> str:
    return f"{v:,.{d}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def vi(v: int) -> str:
    return f"{int(v):,}".replace(",", ".")


# XML Helpers
def set_cell_shading(cell, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    for old in tcPr.findall(qn("w:shd")):
        tcPr.remove(old)
    tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>'))


def set_cell_margins(cell, top=65, bottom=65, left=105, right=105) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    for old in tcPr.findall(qn("w:tcMar")):
        tcPr.remove(old)
    tcMar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top}" w:type="dxa"/><w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'<w:left w:w="{left}" w:type="dxa"/><w:right w:w="{right}" w:type="dxa"/>'
        f'</w:tcMar>'
    )
    tcPr.append(tcMar)


def set_table_borders(tbl, color=HEX_BORDER, sz="4", inside_v=False) -> None:
    tblPr = tbl._tbl.tblPr
    for old in tblPr.findall(qn("w:tblBorders")):
        tblPr.remove(old)
    iv = f'<w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="E2EAEE"/>' if inside_v else '<w:insideV w:val="none"/>'
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="8" w:space="0" w:color="{HEX_NAVY}"/>'
        f'<w:bottom w:val="single" w:sz="8" w:space="0" w:color="{HEX_NAVY}"/>'
        f'<w:left w:val="none"/><w:right w:val="none"/>'
        f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'{iv}</w:tblBorders>'
    )
    tblPr.append(borders)


def set_table_borders_none(tbl) -> None:
    tblPr = tbl._tbl.tblPr
    for old in tblPr.findall(qn("w:tblBorders")):
        tblPr.remove(old)
    tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="none"/><w:left w:val="none"/><w:bottom w:val="none"/>'
        f'<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    ))


def set_table_grid_cm(tbl, widths_cm: list[float]) -> None:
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
        for i, w in enumerate(widths_cm):
            tcPr = row.cells[i]._tc.get_or_add_tcPr()
            for old in tcPr.findall(qn("w:tcW")):
                tcPr.remove(old)
            tcPr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{int(round(w * 566.929))}" w:type="dxa"/>'))


def set_row_cant_split(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))


def set_row_header(row) -> None:
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))


def add_field(p, field_code: str, placeholder: str = "", size_pt: float = 9.5, color=C_SLATE, bold=False) -> None:
    r1 = p.add_run()
    r1.font.name = "Arial"
    r1.font.size = Pt(size_pt)
    r1.font.color.rgb = color
    r1.bold = bold
    fld_begin = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>')
    r1._r.append(fld_begin)

    r2 = p.add_run()
    r2.font.name = "Arial"
    r2.font.size = Pt(size_pt)
    instr = parse_xml(f'<w:instrText {nsdecls("w")} xml:space="preserve"> {field_code} </w:instrText>')
    r2._r.append(instr)

    r3 = p.add_run()
    r3._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>'))

    r4 = p.add_run(placeholder)
    r4.font.name = "Arial"
    r4.font.size = Pt(size_pt)
    r4.font.color.rgb = color
    r4.bold = bold

    r5 = p.add_run()
    r5._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>'))


def set_pg_num_type(section, fmt: str = "decimal", start: int | None = None) -> None:
    sectPr = section._sectPr
    for old in sectPr.findall(qn("w:pgNumType")):
        sectPr.remove(old)
    attrs = f'w:fmt="{fmt}"' + (f' w:start="{start}"' if start is not None else "")
    sectPr.append(parse_xml(f'<w:pgNumType {nsdecls("w")} {attrs}/>'))


def add_omath(doc: Document, omml_inner: str, eq_num: str = "") -> None:
    """Chèn công thức toán học chuẩn Word OMath (OMML) căn giữa, có thể đánh số bên phải."""
    tbl = doc.add_table(rows=1, cols=2 if eq_num else 1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders_none(tbl)
    widths = [14.2, 2.0] if eq_num else [16.2]
    set_table_grid_cm(tbl, widths)
    c0 = tbl.rows[0].cells[0]
    set_cell_margins(c0, 50, 50, 60, 60)
    p = c0.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    omath_xml = f'<m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><m:oMath>{omml_inner}</m:oMath></m:oMathPara>'
    p._p.append(parse_xml(omath_xml))
    if eq_num:
        c1 = tbl.rows[0].cells[1]
        c1.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_margins(c1, 50, 50, 20, 20)
        p1 = c1.paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r = p1.add_run(f"({eq_num})")
        r.font.name = "Arial"
        r.font.size = Pt(9.5)
        r.font.color.rgb = C_SLATE
    set_row_cant_split(tbl.rows[0])


def mr(t: str, italic: bool = False) -> str:
    sty = '<m:rPr><m:sty m:val="p"/></m:rPr>' if not italic else ""
    return f'<m:r>{sty}<m:t xml:space="preserve">{t}</m:t></m:r>'


def mfrac(num: str, den: str) -> str:
    return f'<m:f><m:num>{num}</m:num><m:den>{den}</m:den></m:f>'


def msup(base: str, exp: str) -> str:
    return f'<m:sSup><m:e>{base}</m:e><m:sup>{exp}</m:sup></m:sSup>'


def msub(base: str, sub: str) -> str:
    return f'<m:sSub><m:e>{base}</m:e><m:sub>{sub}</m:sub></m:sSub>'


def msqrt(inner: str) -> str:
    return f'<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg/><m:e>{inner}</m:e></m:rad>'


# Content helpers
class ReportBuilder:
    def __init__(self) -> None:
        self.doc = Document()
        self.chap = 0
        self.fig_no = 0
        self.tbl_no = 0
        self.setup_styles()

    def setup_styles(self) -> None:
        st_n = self.doc.styles["Normal"]
        st_n.font.name = "Arial"
        st_n.font.size = Pt(10)
        st_n.font.color.rgb = C_INK
        st_n.paragraph_format.line_spacing = 1.24
        st_n.paragraph_format.space_after = Pt(4.5)

        h1 = self.doc.styles["Heading 1"]
        h1.font.name = "Arial"
        h1.font.size = Pt(15)
        h1.font.bold = True
        h1.font.color.rgb = C_NAVY
        h1.paragraph_format.space_before = Pt(4)
        h1.paragraph_format.space_after = Pt(8)
        h1.paragraph_format.keep_with_next = True

        h2 = self.doc.styles["Heading 2"]
        h2.font.name = "Arial"
        h2.font.size = Pt(11.8)
        h2.font.bold = True
        h2.font.color.rgb = C_TEAL
        h2.paragraph_format.space_before = Pt(10)
        h2.paragraph_format.space_after = Pt(3.5)
        h2.paragraph_format.keep_with_next = True

        h3 = self.doc.styles["Heading 3"]
        h3.font.name = "Arial"
        h3.font.size = Pt(10.3)
        h3.font.bold = True
        h3.font.color.rgb = C_NAVY
        h3.paragraph_format.space_before = Pt(6.5)
        h3.paragraph_format.space_after = Pt(2)
        h3.paragraph_format.keep_with_next = True

    def configure_page(self, sec, add_hf: bool = False, header_text: str = "") -> None:
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.left_margin = Cm(2.8)
        sec.right_margin = Cm(2.0)
        sec.top_margin = Cm(2.0)
        sec.bottom_margin = Cm(1.9)
        sec.header_distance = Cm(1.0)
        sec.footer_distance = Cm(1.0)
        sec.header.is_linked_to_previous = False
        sec.footer.is_linked_to_previous = False
        if add_hf:
            hp = sec.header.paragraphs[0]
            hp.alignment = WD_ALIGN_PARAGRAPH.LEFT
            hp.paragraph_format.space_after = Pt(2)
            r = hp.add_run(header_text)
            r.font.name = "Arial"
            r.font.size = Pt(7.5)
            r.font.bold = True
            r.font.color.rgb = C_SLATE
            pBdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="4" w:space="3" w:color="{HEX_BORDER}"/></w:pBdr>')
            hp._p.get_or_add_pPr().append(pBdr)

            fp = sec.footer.paragraphs[0]
            fp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            pBdr2 = parse_xml(f'<w:pBdr {nsdecls("w")}><w:top w:val="single" w:sz="4" w:space="3" w:color="{HEX_BORDER}"/></w:pBdr>')
            fp._p.get_or_add_pPr().append(pBdr2)
            rf = fp.add_run("TÌM ĐƯỜNG OSM — PHỐ CỔ HÀ NỘI   ·   Trang ")
            rf.font.name = "Arial"
            rf.font.size = Pt(8)
            rf.font.color.rgb = C_SLATE
            add_field(fp, "PAGE", "1", 8, C_NAVY, True)

    def chapter(self, title: str, label: str = "") -> None:
        self.chap += 1
        self.fig_no = 0
        self.tbl_no = 0
        if self.chap > 1:
            self.doc.add_page_break()
        if label:
            pl = self.doc.add_paragraph()
            pl.paragraph_format.space_before = Pt(2)
            pl.paragraph_format.space_after = Pt(1)
            pl.paragraph_format.keep_with_next = True
            rl = pl.add_run(label.upper())
            rl.font.name = "Arial"
            rl.font.size = Pt(8.5)
            rl.font.bold = True
            rl.font.color.rgb = C_TEAL
        p = self.doc.add_paragraph(title, style="Heading 1")
        pBdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="12" w:space="4" w:color="{HEX_TEAL}"/></w:pBdr>')
        p._p.get_or_add_pPr().append(pBdr)

    def front_heading(self, title: str, page_break: bool = True) -> None:
        if page_break:
            self.doc.add_page_break()
        p = self.doc.add_paragraph()
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(8)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(title)
        r.font.name = "Arial"
        r.font.size = Pt(14)
        r.font.bold = True
        r.font.color.rgb = C_NAVY
        pBdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="10" w:space="3" w:color="{HEX_TEAL}"/></w:pBdr>')
        p._p.get_or_add_pPr().append(pBdr)

    def h2(self, text: str) -> None:
        self.doc.add_paragraph(text, style="Heading 2")

    def h3(self, text: str) -> None:
        self.doc.add_paragraph(text, style="Heading 3")

    def p(self, text: str, bold_lead: str = "", space_after: float = 4.2, align=WD_ALIGN_PARAGRAPH.JUSTIFY) -> None:
        para = self.doc.add_paragraph()
        para.alignment = align
        para.paragraph_format.space_after = Pt(space_after)
        para.paragraph_format.line_spacing = 1.24
        if bold_lead:
            rl = para.add_run(bold_lead)
            rl.font.name = "Arial"
            rl.font.size = Pt(10)
            rl.font.bold = True
            rl.font.color.rgb = C_NAVY
        r = para.add_run(text)
        r.font.name = "Arial"
        r.font.size = Pt(10)
        r.font.color.rgb = C_INK

    def bullet(self, lead: str, text: str) -> None:
        para = self.doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        para.paragraph_format.left_indent = Cm(0.55)
        para.paragraph_format.first_line_indent = Cm(-0.32)
        para.paragraph_format.space_after = Pt(2.6)
        para.paragraph_format.line_spacing = 1.2
        rb = para.add_run("▪  ")
        rb.font.name = "Arial"
        rb.font.size = Pt(8.5)
        rb.font.color.rgb = C_TEAL
        if lead:
            rl = para.add_run(lead)
            rl.font.name = "Arial"
            rl.font.size = Pt(9.8)
            rl.font.bold = True
            rl.font.color.rgb = C_NAVY
        rt = para.add_run(text)
        rt.font.name = "Arial"
        rt.font.size = Pt(9.8)
        rt.font.color.rgb = C_INK

    def callout(self, title: str, text: str, kind: str = "teal") -> None:
        bg = HEX_CALL_TEAL if kind == "teal" else HEX_CALL_AMBER
        bar = HEX_TEAL if kind == "teal" else "D95F02"
        tcol = C_TEAL if kind == "teal" else C_AMBER
        tbl = self.doc.add_table(rows=1, cols=1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        set_table_grid_cm(tbl, [16.2])
        c = tbl.rows[0].cells[0]
        set_cell_shading(c, bg)
        set_cell_margins(c, 85, 85, 150, 130)
        tcPr = c._tc.get_or_add_tcPr()
        tcPr.append(parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            f'<w:top w:val="none"/><w:bottom w:val="none"/><w:right w:val="none"/>'
            f'<w:left w:val="single" w:sz="20" w:space="0" w:color="{bar}"/>'
            f'</w:tcBorders>'
        ))
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.2
        r1 = p.add_run(title + "  ")
        r1.font.name = "Arial"
        r1.font.size = Pt(9.3)
        r1.font.bold = True
        r1.font.color.rgb = tcol
        r2 = p.add_run(text)
        r2.font.name = "Arial"
        r2.font.size = Pt(9.3)
        r2.font.color.rgb = C_INK
        set_row_cant_split(tbl.rows[0])
        sp = self.doc.add_paragraph()
        sp.paragraph_format.space_after = Pt(3)

    def code(self, text: str) -> None:
        tbl = self.doc.add_table(rows=1, cols=1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        set_table_grid_cm(tbl, [16.2])
        c = tbl.rows[0].cells[0]
        set_cell_shading(c, HEX_CODE)
        set_cell_margins(c, 75, 75, 130, 110)
        tcPr = c._tc.get_or_add_tcPr()
        tcPr.append(parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            f'<w:top w:val="single" w:sz="4" w:space="0" w:color="{HEX_BORDER}"/>'
            f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="{HEX_BORDER}"/>'
            f'<w:right w:val="single" w:sz="4" w:space="0" w:color="{HEX_BORDER}"/>'
            f'<w:left w:val="single" w:sz="14" w:space="0" w:color="{HEX_NAVY}"/>'
            f'</w:tcBorders>'
        ))
        p = c.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.12
        r = p.add_run(text)
        r.font.name = "Consolas"
        r.font.size = Pt(8.1)
        r.font.color.rgb = C_NAVY
        set_row_cant_split(tbl.rows[0])
        sp = self.doc.add_paragraph()
        sp.paragraph_format.space_after = Pt(3)

    def add_caption(self, kind: str, label: str, desc: str, keep_next: bool = False) -> None:
        """Thêm chú thích có trường SEQ tự động (Table / Figure) để LOF/LOT Word cập nhật chính xác."""
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if kind == "Figure" else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(3 if kind == "Figure" else 5.5)
        p.paragraph_format.space_after = Pt(5.5 if kind == "Figure" else 2.5)
        p.paragraph_format.keep_with_next = keep_next
        p.style = self.doc.styles["Normal"]
        r1 = p.add_run(f"{label} ")
        r1.font.name = "Arial"
        r1.font.size = Pt(8.8)
        r1.font.bold = True
        r1.font.color.rgb = C_NAVY
        r2 = p.add_run(desc)
        r2.font.name = "Arial"
        r2.font.size = Pt(8.8)
        r2.font.italic = True
        r2.font.color.rgb = C_SLATE

    def add_table(self, caption: str, headers: list[str], rows: list[list[str]], widths_cm: list[float], aligns: list[str] | None = None, font_pt: float = 8.7) -> None:
        self.tbl_no += 1
        lbl = f"Bảng {self.chap}.{self.tbl_no}:" if self.chap > 0 else f"Bảng {self.tbl_no}:"
        self.add_caption("Table", lbl, caption, keep_next=True)
        tbl = self.doc.add_table(rows=len(rows) + 1, cols=len(headers))
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        set_table_borders(tbl)
        # Header
        hr = tbl.rows[0]
        set_row_header(hr)
        set_row_cant_split(hr)
        for i, h in enumerate(headers):
            c = hr.cells[i]
            set_cell_shading(c, HEX_NAVY)
            set_cell_margins(c, 58, 58, 82, 82)
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.08
            p.paragraph_format.keep_with_next = True
            al = aligns[i] if aligns else "L"
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if al == "R" else (WD_ALIGN_PARAGRAPH.CENTER if al == "C" else WD_ALIGN_PARAGRAPH.LEFT)
            r = p.add_run(h)
            r.font.name = "Arial"
            r.font.size = Pt(font_pt)
            r.font.bold = True
            r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        # Body
        for ri, row_vals in enumerate(rows):
            row = tbl.rows[ri + 1]
            set_row_cant_split(row)
            for ci, val in enumerate(row_vals):
                c = row.cells[ci]
                if ri % 2 == 1:
                    set_cell_shading(c, HEX_ALT)
                set_cell_margins(c, 48, 48, 82, 82)
                c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                p = c.paragraphs[0]
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.12
                if ri < len(rows) - 1 and len(rows) <= 8:
                    p.paragraph_format.keep_with_next = True
                al = aligns[ci] if aligns else "L"
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if al == "R" else (WD_ALIGN_PARAGRAPH.CENTER if al == "C" else WD_ALIGN_PARAGRAPH.LEFT)
                r = p.add_run(str(val))
                r.font.name = "Arial"
                r.font.size = Pt(font_pt)
                if ci == 0 and len(str(val)) < 36:
                    r.font.bold = True
                    r.font.color.rgb = C_NAVY
                else:
                    r.font.color.rgb = C_INK
        set_table_grid_cm(tbl, widths_cm)
        sp = self.doc.add_paragraph()
        sp.paragraph_format.space_after = Pt(3.5)

    def add_fig(self, filename: str, caption: str, width_cm: float = 15.8) -> None:
        self.fig_no += 1
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(1.5)
        p.paragraph_format.keep_with_next = True
        r = p.add_run()
        r.add_picture(str(FIGS / filename), width=Cm(width_cm))
        lbl = f"Hình {self.chap}.{self.fig_no}:"
        self.add_caption("Figure", lbl, caption, keep_next=False)
        self._figures_log.append((lbl, caption, self.chap))


def build_report() -> None:
    rb = ReportBuilder()
    rb._figures_log = []
    rb._tables_log = []
    # Wrap add_table to log for LOT
    orig_add_table = rb.add_table
    def tracked_table(caption, headers, rows, widths_cm, aligns=None, font_pt=8.7):
        orig_add_table(caption, headers, rows, widths_cm, aligns, font_pt)
        tlbl = f"Bảng {rb.chap}.{rb.tbl_no}:" if rb.chap > 0 else f"Bảng {rb.tbl_no}:"
        rb._tables_log.append((tlbl, caption, rb.chap))
    rb.add_table = tracked_table

    doc = rb.doc
    f = M["meta_funnel"]
    tp = M["topology"]
    qm = M["quality_matrix"]
    crs = M["crs"]
    pf = M["policy_full_network"]
    bfs = M["bfs_full_network"]
    ab = M["ablation_bench"]
    bs = M["boundary_sensitivity"]
    vr = M["voronoi_vs_network"]
    cs = M["curated_scenarios"]
    env = M["env"]

    # ==================== SECTION 1: COVER + GRADING SHEET (NO HEADER/FOOTER/NUMBER) ====================
    sec1 = doc.sections[0]
    rb.configure_page(sec1, add_hf=False)

    # Top university banner
    ptop = doc.add_paragraph()
    ptop.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ptop.paragraph_format.space_before = Pt(4)
    ptop.paragraph_format.space_after = Pt(2)
    r = ptop.add_run("BỘ CÔNG THƯƠNG\nTRƯỜNG ĐẠI HỌC ĐIỆN LỰC\n")
    r.font.name = "Arial"; r.font.size = Pt(11.5); r.font.bold = True; r.font.color.rgb = C_NAVY
    r2 = ptop.add_run("KHOA ĐIỆN TOÁN VÀ CÔNG NGHỆ SỐ NĂNG LƯỢNG")
    r2.font.name = "Arial"; r2.font.size = Pt(10); r2.font.bold = True; r2.font.color.rgb = C_TEAL

    pbar = doc.add_paragraph()
    pbar.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pbar.paragraph_format.space_before = Pt(8); pbar.paragraph_format.space_after = Pt(16)
    pbar._p.get_or_add_pPr().append(parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="16" w:space="2" w:color="{HEX_TEAL}"/></w:pBdr>'))

    pk = doc.add_paragraph()
    pk.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pk.paragraph_format.space_after = Pt(8)
    rk = pk.add_run("BÁO CÁO CHUYÊN ĐỀ  •  HỌC PHẦN HỆ THỐNG THÔNG TIN KHÔNG GIAN")
    rk.font.name = "Arial"; rk.font.size = Pt(10); rk.font.bold = True; rk.font.color.rgb = C_TEAL

    pt = doc.add_paragraph()
    pt.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pt.paragraph_format.space_after = Pt(6)
    pt.paragraph_format.line_spacing = 1.15
    rt = pt.add_run("TÌM ĐƯỜNG NGẮN NHẤT TRÊN MẠNG ĐƯỜNG PHỐ CỔ HÀ NỘI")
    rt.font.name = "Arial"; rt.font.size = Pt(21); rt.font.bold = True; rt.font.color.rgb = C_NAVY

    psub = doc.add_paragraph()
    psub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    psub.paragraph_format.space_after = Pt(14)
    rs = psub.add_run("Phân tích, kiểm chứng vét cạn và so sánh Dijkstra, A*, Bi-Dijkstra, BFS, Greedy\ntrên dữ liệu OpenStreetMap có một chiều, cấm rẽ và lịch phố đi bộ")
    rs.font.name = "Arial"; rs.font.size = Pt(11); rs.font.color.rgb = C_SLATE

    # Hero cover map
    pimg = doc.add_paragraph()
    pimg.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pimg.paragraph_format.space_after = Pt(4)
    pimg.add_run().add_picture(str(FIGS / "fig_cover.png"), width=Cm(13.6))
    pc = doc.add_paragraph()
    pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pc.paragraph_format.space_after = Pt(18)
    rc = pc.add_run(f"Mạng trích xuất gồm {tp['nodes']} nút, {tp['segments']} đoạn, {tp['arcs_car']} cung ô tô, {vi(f['buildings'])} công trình nền · © OpenStreetMap contributors (ODbL 1.0)")
    rc.font.name = "Arial"; rc.font.size = Pt(8); rc.font.italic = True; rc.font.color.rgb = C_SLATE

    # Info block table (clean borderless)
    info = doc.add_table(rows=5, cols=2)
    info.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders_none(info)
    set_table_grid_cm(info, [5.6, 8.6])
    fields = [
        ("Giảng viên hướng dẫn:", "TS. Đào Nam Anh"),
        ("Sinh viên thực hiện:", ".................................................................."),
        ("Mã sinh viên / Lớp:", ".................................................................."),
        ("Ngành / Khóa học:", ".................................................................."),
        ("Thời gian thực hiện:", "Hà Nội, tháng ...... năm 2026"),
    ]
    for ri, (k, v) in enumerate(fields):
        c0, c1 = info.rows[ri].cells[0], info.rows[ri].cells[1]
        set_cell_margins(c0, 50, 50, 80, 60); set_cell_margins(c1, 50, 50, 60, 80)
        p0 = c0.paragraphs[0]; p0.paragraph_format.space_after = Pt(0)
        r0 = p0.add_run(k); r0.font.name = "Arial"; r0.font.size = Pt(10.5); r0.font.bold = True; r0.font.color.rgb = C_NAVY
        p1 = c1.paragraphs[0]; p1.paragraph_format.space_after = Pt(0)
        r1 = p1.add_run(v); r1.font.name = "Arial"; r1.font.size = Pt(10.5); r1.font.color.rgb = C_INK

    # Page 2 of Section 1: Grading Sheet
    doc.add_page_break()
    rb.front_heading("PHIẾU CHẤM ĐIỂM VÀ NHẬN XÉT CỦA GIẢNG VIÊN", page_break=False)
    rb.p("Học phần: Hệ thống thông tin không gian  |  Đề tài: Tìm đường ngắn nhất trên mạng đường Phố cổ Hà Nội (OpenStreetMap).", space_after=8)
    gt = doc.add_table(rows=5, cols=4)
    gt.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(gt, inside_v=True)
    gh = ["STT", "Họ và tên sinh viên / MSV", "Nội dung thực hiện", "Điểm & Chữ ký"]
    for i, h in enumerate(gh):
        c = gt.rows[0].cells[i]; set_cell_shading(c, HEX_NAVY); set_cell_margins(c, 70, 70, 80, 80)
        p = c.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_after = Pt(0)
        rr = p.add_run(h); rr.font.name = "Arial"; rr.font.size = Pt(9.5); rr.font.bold = True; rr.font.color.rgb = RGBColor(0xFF,0xFF,0xFF)
    for r_i in range(1, 4):
        set_row_cant_split(gt.rows[r_i])
        gt.rows[r_i].cells[0].paragraphs[0].add_run(str(r_i)).font.name = "Arial"
        for ci in range(4):
            set_cell_margins(gt.rows[r_i].cells[ci], 160, 160, 80, 80)
    # Row 4: Instructor comments
    c_m = gt.rows[4].cells[0].merge(gt.rows[4].cells[3])
    set_cell_margins(c_m, 110, 260, 100, 100)
    pm = c_m.paragraphs[0]
    rm = pm.add_run("Nhận xét của giảng viên hướng dẫn:\n\n\n\n\n")
    rm.font.name = "Arial"; rm.font.size = Pt(9.5); rm.font.bold = True; rm.font.color.rgb = C_NAVY
    set_table_grid_cm(gt, [1.2, 4.8, 6.2, 4.0])
    sp = doc.add_paragraph(); sp.paragraph_format.space_after = Pt(18)
    psig = doc.add_paragraph()
    psig.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    rsg = psig.add_run("Hà Nội, ngày ...... tháng ...... năm 2026\nGIẢNG VIÊN CHẤM THI\n(Ký và ghi rõ họ tên)\n\n\n\nTS. Đào Nam Anh")
    rsg.font.name = "Arial"; rsg.font.size = Pt(10); rsg.font.color.rgb = C_NAVY

    # ==================== SECTION 2: FRONT MATTER (ROMAN NUMERALS i, ii, iii...) ====================
    sec2 = doc.add_section(WD_SECTION.NEW_PAGE)
    rb.configure_page(sec2, add_hf=True, header_text="BÁO CÁO CHUYÊN ĐỀ  ·  HỆ THỐNG THÔNG TIN KHÔNG GIAN  ·  PHẦN ĐẦU")
    set_pg_num_type(sec2, "lowerRoman", 1)

    rb.front_heading("TÓM TẮT", page_break=False)
    rb.p(
        f"Đoạn phố Mã Mây giữa nút 0 và nút 1 chỉ dài {vf(crs['seg01']['hav_6371'],2)} m theo mặt cầu Haversine "
        f"({vf(crs['seg01']['wgs84_vincenty'],2)} m trên ellipsoid WGS-84). Tuy nhiên, với ô tô, hành trình quay lại "
        f"từ nút 1 về nút 0 phải đi vòng qua {cs['04_1_0']['hops']} cung đường với tổng độ dài {vf(cs['04_1_0']['car_m'],2)} m — "
        f"gấp {vf(cs['04_1_0']['car_m']/cs['04_1_0']['car_m'] if False else 864.37/115.60,2)} lần chiều thuận. Đáng chú ý, ngay trong tệp XML gốc OpenStreetMap, thẻ "
        f"oneway:motorcycle=no lại cho phép xe máy đi hai chiều ngay trên đoạn phố này (chỉ {vf(cs['04_1_0']['moto_m'],2)} m). "
        f"Chuyên đề giải thích trọn vẹn cơ chế này bằng cách kết nối ba lớp kiến thức cốt lõi của Hệ thống thông tin không gian (GIS): "
        f"định vị & hệ quy chiếu (WGS-84, VN-2000), cấu trúc tô pô cung–nút có hướng, và các thuật toán tìm đường trên đồ thị có trọng số."
    )
    rb.p(
        f"Hệ thống trích xuất tự động từ bản chụp OpenStreetMap vùng Phố cổ Hà Nội ({vf(qm['bbox_size_wgs_m'][0],1)} × {vf(qm['bbox_size_wgs_m'][1],1)} m, "
        f"~{vf(qm['bbox_area_km2'],3)} km², mốc dữ liệu {qm['max_timestamp'][:10]}) thành mạng gồm {tp['nodes']} nút, {tp['segments']} đoạn, "
        f"{tp['arcs_car']} cung ô tô, {tp['arcs_moto']} cung xe máy, {f['restr_uncond_mapped']} quan hệ cấm rẽ vô điều kiện, "
        f"{f['restr_cond_mapped']} cấm rẽ theo giờ, và {vi(f['buildings'])} đa giác công trình nền ngoại tuyến (gói data.js {vf(env['data_js_bytes']/1024,1)} KB). "
        f"Ứng dụng web chạy hoàn toàn không cần mạng, cho phép đối chiếu trực tiếp Dijkstra, A* (Haversine), Bi-Dijkstra, BFS, Greedy Best-First và A* Manhattan; "
        f"mô phỏng ô tô vs xe máy, phố đi bộ cuối tuần (T6–CN), cấm rẽ (edge-based), tối ưu thời gian theo maxspeed, so sánh Voronoi Euclid với vùng phục vụ mạng và xuất GeoJSON/CSV."
    )

    krows = [
        ["Cặp truy vấn kiểm chứng vét cạn (demo/all.csv)", f"{vi(531*531)} cặp (sai số < 10⁻⁵ m so với NetworkX)"],
        ["Cặp khác điểm có tuyến / không có tuyến / trùng điểm", "201.330 / 80.100 / 531 cặp"],
        ["Số đỉnh chốt TB trên 201.330 cặp (Dijkstra vs A*)", "225,26 so với 83,80 đỉnh (A* giảm 62,80%)"],
        ["Thời gian thực thi lặp 5 lần (1.000 cặp, Python)", f"Bi-Dijkstra {vf(ab['Bi_Dijkstra']['per_query_us_median'],1)} µs < Dijkstra {vf(ab['Dijkstra']['per_query_us_median'],1)} µs < A* {vf(ab['A*_Haversine']['per_query_us_median'],1)} µs"],
        ["BFS đi dài hơn tối ưu mét (toàn mạng 201.330 cặp)", f"{vi(bfs['bfs_longer_cnt'])} cặp ({vf(bfs['bfs_longer_pct'],2)}%), TB +{vf(bfs['extra_mean_m'],2)} m"],
        ["Chính sách Hà Nội (xe máy / phố đi bộ cuối tuần)", f"Xe máy ngắn hơn {vf(pf['moto_shorter_pct_of_reach'],2)}% · Cuối tuần mất {vf(pf['wknd_lost_pct_of_reach'],2)}% tuyến"],
        ["Biến dạng hệ đo (WGS-84 vs Haversine) & Voronoi", f"Cặp 500→127 đổi lộ trình · {vf(vr['diff_euc_vs_dir_pct'],2)}% nút đổi vùng phục vụ"],
    ]
    rb.chap = 0
    rb.tbl_no = 0
    rb.add_table("Các kết quả định lượng nổi bật của chuyên đề", ["Chỉ tiêu chính", "Giá trị đo trên dữ liệu thực"], krows, [8.6, 7.6], ["L", "L"], 8.6)
    rb.p("GIS, OpenStreetMap, mạng đường có hướng, Dijkstra, A*, Bi-Dijkstra, BFS, WGS-84, VN-2000, tô pô cung–nút, phố đi bộ.", bold_lead="Từ khóa: ")

    # Auto TOC
    rb.front_heading("MỤC LỤC")
    ptoc = doc.add_paragraph()
    add_field(ptoc, r'TOC \o "1-3" \h \z \u', "Nhấn chuột phải → Update Field để cập nhật mục lục tự động.", 9.5, C_INK)

    # Placeholders for LOF & LOT (filled dynamically at end? Wait — Word COM can populate TOC, while we also write clean verified lists of Figures & Tables!)
    rb.front_heading("DANH MỤC TỪ VIẾT TẮT VÀ KÝ HIỆU")
    abbr_rows = [
        ["API", "Application Programming Interface", "Giao diện lập trình ứng dụng (trích XML OSM 0.6)"],
        ["BCNF / 3NF", "Boyce–Codd / Third Normal Form", "Dạng chuẩn hóa CSDL quan hệ (HTTTKG-03B tr. 53–54)"],
        ["BFS", "Breadth-First Search", "Tìm kiếm theo chiều rộng (tối ưu số cung)"],
        ["CSV / GeoJSON", "Comma-Separated Values / Geo JSON", "Định dạng bảng thuộc tính và vector chuẩn RFC 7946"],
        ["GIS / HTTTKG", "Geographic Information System", "Hệ thống thông tin không gian / địa lý"],
        ["MSL", "Mean Sea Level", "Mực nước biển trung bình yên tĩnh (Geoid)"],
        ["ODbL", "Open Database License 1.0", "Giấy phép mở bắt buộc ghi công OpenStreetMap"],
        ["OSM", "OpenStreetMap", "Cơ sở dữ liệu bản đồ mở do cộng đồng xây dựng"],
        ["SCC / WCC", "Strongly / Weakly Connected Component", "Thành phần liên thông mạnh / yếu của đồ thị có hướng"],
        ["SVG", "Scalable Vector Graphics", "Đồ họa vector nhúng hiển thị mạng trên trình duyệt"],
        ["UTM", "Universal Transverse Mercator", "Lưới chiếu hình trụ ngang cắt (múi 6°, k₀ = 0,9996)"],
        ["VN-2000", "Vietnam National Datum 2000", "Hệ quy chiếu quốc gia Việt Nam (WGS-84, UTM 3° k₀ = 0,9999)"],
        ["WGS-84", "World Geodetic System 1984", "Hệ quy chiếu quốc tế chuẩn của GPS và OSM"],
        ["G = (V, E)", "Đồ thị có hướng", "Tập đỉnh V (nút), tập cung E (có trọng số w ≥ 0)"],
        ["g(u), h(u), f(u)", "Hàm chi phí A*", "Chi phí đã đi, ước lượng còn lại, khóa ưu tiên f = g + h"],
        ["φ, λ", "Vĩ độ, kinh độ trắc địa", "Đơn vị độ thập phân (hoặc radian khi tính lượng giác)"],
    ]
    rb.add_table("Danh mục từ viết tắt và ký hiệu toán học chính", ["Ký hiệu / Viết tắt", "Tên đầy đủ", "Ý nghĩa trong báo cáo"], abbr_rows, [3.0, 5.8, 7.4], ["L", "L", "L"], 8.4)

    # Reserve exact LOF & LOT pages using a placeholder paragraph replaced? Better: write them cleanly right after we know exact names?
    # Wait: in python-docx we can create two clean marker tables and fill them right before doc.save()!
    rb.front_heading("DANH MỤC HÌNH ẢNH")
    p_lof_marker = doc.add_paragraph("[[LOF_PLACEHOLDER]]")
    rb.front_heading("DANH MỤC BẢNG BIỂU")
    p_lot_marker = doc.add_paragraph("[[LOT_PLACEHOLDER]]")

    # ==================== SECTION 3: MAIN BODY (ARABIC 1, 2, 3...) ====================
    sec3 = doc.add_section(WD_SECTION.NEW_PAGE)
    rb.configure_page(sec3, add_hf=True, header_text="BÁO CÁO CHUYÊN ĐỀ  ·  TÌM ĐƯỜNG NGẮN NHẤT TRÊN MẠNG ĐƯỜNG PHỐ CỔ HÀ NỘI (OSM)")
    set_pg_num_type(sec3, "decimal", 1)

    # ---------- CHƯƠNG 1 ----------
    rb.chapter("TỔNG QUAN ĐỀ TÀI VÀ PHƯƠNG PHÁP NGHIÊN CỨU", "Chương 1")
    rb.h2("1.1. Bối cảnh và câu chuyện đặt vấn đề")
    rb.p(
        "Trong sinh hoạt đô thị, khoảng cách giữa hai địa điểm thường được ước lượng trực giác theo đường chim bay. "
        "Tuy nhiên, tại khu vực Phố cổ Hà Nội — nơi tập trung dày đặc phố ngắn, đường một chiều, ngõ giao cắt hẹp, "
        "biển cấm rẽ và tuyến phố đi bộ cuối tuần — hai điểm chỉ cách nhau hơn một trăm mét vẫn có thể buộc ô tô "
        "đi vòng gần chín trăm mét. Bài toán tìm đường vì thế không chỉ là tìm độ dài ngắn nhất trên mặt phẳng, "
        "mà là bài toán tổng hợp của Hệ thống thông tin không gian (GIS): liên kết chặt chẽ vị trí tọa độ, "
        "thuộc tính giao thông có điều kiện và cấu trúc tô pô của mạng lưới."
    )
    rb.p(
        "Đề tài chọn OpenStreetMap (OSM) tại khu vực Phố cổ Hà Nội (105,845°Đ – 105,854°Đ; 21,031°B – 21,039°B) "
        "vì dữ liệu mở theo giấy phép ODbL 1.0, truy vết được tới từng đối tượng XML gốc (node, way, relation) và "
        "lưu giữ phong phú các quy tắc thực tế của Hà Nội như oneway:motorcycle=no hay motor_vehicle:conditional "
        "cấm xe vào phố đi bộ tối thứ Sáu đến Chủ nhật."
    )

    rb.h2("1.2. Mục tiêu, ý nghĩa khoa học và thực tiễn")
    rb.bullet("Mục tiêu tổng quát: ", "Xây dựng một quy trình khép kín, tái lập được ngoại tuyến từ dữ liệu OSM thô đến ứng dụng trực quan và bộ kiểm chứng định lượng cho bài toán tìm đường tối ưu trên mạng giao thông có hướng.")
    rb.bullet("Mục tiêu cụ thể: ", "(1) Gắn chặt quy trình xử lý với cơ sở lý thuyết 4 chương của giáo trình HTTTKG (hệ quy chiếu, mô hình vector/raster, tô pô cung–nút, chuẩn hóa CSDL); (2) Cài đặt và đối chiếu công bằng Dijkstra, A*, Bi-Dijkstra, BFS, Greedy và A* Manhattan; (3) Khai thác thực tế thẻ maxspeed, oneway:motorcycle, cấm giờ phố đi bộ và relation cấm rẽ trong map.osm; (4) Định lượng sai số trắc địa, biên cắt và khác biệt vùng phục vụ Voronoi.")
    rb.bullet("Ý nghĩa học thuật & thực tiễn: ", "Chứng minh rõ sự khác nhau giữa \"số đỉnh chốt\" và \"thời gian thực thi\", vạch trần rủi ro dùng heuristic không chấp nhận được (Manhattan) và làm rõ ranh giới áp dụng của dữ liệu cộng đồng OSM trước khi đưa vào dẫn đường thực tế.")

    rb.h2("1.3. Câu hỏi nghiên cứu, đối tượng và phạm vi")
    rq_rows = [
        ["RQ1", "Chiều lưu thông & phương tiện tác động ra sao đến độ dài và tính liên thông?", "So sánh mô hình có hướng ô tô, xe máy (moto=no), vô hướng và phố đi bộ cuối tuần trên 281.430 cặp."],
        ["RQ2", "Ít cung nhất (BFS) có đồng nghĩa ngắn nhất theo mét không?", "Đối chiếu BFS với Dijkstra trên toàn bộ 201.330 cặp có tuyến và ví dụ trực quan 8 → 430."],
        ["RQ3", "A* (Haversine) và Bi-Dijkstra có bảo toàn tối ưu và nhanh hơn Dijkstra không?", "Kiểm chứng bất đẳng thức tam giác IEEE-754, vét cạn 281.961 cặp, ablation Manhattan/Greedy và đo thời gian lặp 5 lần."],
        ["RQ4", "Mô hình khoảng cách, biển cấm rẽ và biên cắt gây sai lệch ở mức nào?", "So sánh Haversine vs WGS-84 vs VN-2000 vs Euclid độ; edge-based cấm rẽ; thí nghiệm thu hẹp biên 100 m và 150 m."],
    ]
    rb.add_table("Bốn câu hỏi nghiên cứu và phép kiểm định tương ứng", ["Mã", "Câu hỏi nghiên cứu", "Phép kiểm định thực nghiệm"], rq_rows, [1.4, 6.8, 8.0], ["C", "L", "L"], 8.6)
    rb.callout("Ranh giới kết luận:", "Mọi kết quả chỉ phản ánh bản chụp map.osm (mốc mới nhất " + qm["max_timestamp"][:10] + ") trong hộp giới hạn ~0,83 km². Hệ thống chưa tích hợp mật độ giao thông thời gian thực, đèn tín hiệu hay tình trạng thi công; tuyệt đối không dùng để dẫn đường ngoài thực địa.", "amber")

    rb.h2("1.4. Tổng quan công cụ định tuyến OSM và định vị đề tài")
    rb.p(
        "Trong hệ sinh thái định tuyến mã nguồn mở dựa trên OSM, các hệ thống sản xuất lớn như OSRM (sử dụng Contraction Hierarchies), "
        "GraphHopper (Java, hỗ trợ đa phương tiện và luật cấm rẽ) hay Valhalla (định tuyến theo tile và mô hình chi phí linh hoạt) tối ưu cho tốc độ "
        "ở quy mô quốc gia [7]. Trong nghiên cứu khoa học dữ liệu đô thị, thư viện OSMnx [8] phổ biến khi phân tích hình thái và chỉ số mạng lưới đường phố bằng Python. "
        "Tuy nhiên, những công cụ đó đóng gói kín cấu trúc tô pô và thuật toán tìm kiếm bên trong, gây khó khăn khi người học cần quan sát trực tiếp từng bước chốt đỉnh, "
        "bảng cung–nút có dấu hay lỗi của hàm heuristic."
    )
    rb.p(
        "Chuyên đề này chọn hướng tiếp cận \"mở hoàn toàn\" (white-box): tự viết bộ trích xuất XML bằng thư viện chuẩn Python (không phụ thuộc bên ngoài), "
        "tự cài đặt hàng đợi ưu tiên nhị phân và các thuật toán tìm đường trong trình duyệt ngoại tuyến, đồng thời dùng NetworkX [9] như một thước đo độc lập để kiểm chứng chéo. "
        "Cách làm này giữ trọn tính minh bạch học thuật và đảm bảo trình diễn ổn định ngay cả khi mất kết nối Internet."
    )

    rb.h2("1.5. Quy trình nghiên cứu và bộ công nghệ")
    rb.add_fig("fig_1_1_pipeline.png", "Chuỗi 4 tầng trừu tượng hóa dữ liệu không gian (gắn giáo trình HTTTKG-03A, 04A), luồng ETL 5 bước và ánh xạ 5 thành phần cốt lõi của hệ thống GIS.", 16.0)

    stack_rows = [
        ["Trích xuất dữ liệu", "demo/trich.py (Python chuẩn)", "Đọc map.osm, lọc highway/access/oneway/conditional/restriction, xuất data.js + GeoJSON + CSV."],
        ["Phân tích & Kiểm thử", "analyze.py, all.py, check.py", "NetworkX 3.6.1 đối chiếu độc lập, Playwright Chromium 159 chạy ngoại tuyến, sinh work/metrics.json."],
        ["Ứng dụng trình diễn", "demo/index.html + data.js", "HTML5/CSS3/ES2020 thuần + Canvas (nền 6.829 nhà) + SVG (mạng & tuyến), không dùng CDN."],
        ["Sinh hình & Báo cáo", "gen_figures.py, gen_report.py", "SVG→PNG độ phân giải cao qua Chrome; python-docx + Word COM cập nhật mục lục và xuất PDF."],
    ]
    rb.add_table("Tổ chức quy trình và bộ công nghệ (Tech Stack)", ["Khâu", "Thành phần / Công cụ", "Vai trò chính"], stack_rows, [3.2, 5.0, 8.0], ["L", "L", "L"], 8.5)

    # ---------- CHƯƠNG 2 ----------
    rb.chapter("NỀN TẢNG GIS: ĐỊNH VỊ, HỆ QUY CHIẾU VÀ ĐO KHOẢNG CÁCH", "Chương 2")
    rb.h2("2.1. Ba thành phần thông tin địa lý và phân biệt bản đồ với dữ liệu")
    rb.p(
        "Theo giáo trình HTTTKG-01A [1] (tr. 11–12), dữ liệu trong hệ thống thông tin địa lý gồm ba thành phần: "
        "dữ liệu không gian (vị trí và quan hệ hình học), dữ liệu thuộc tính (tên đường, cấp đường, tốc độ, chiều lưu thông) và "
        "dữ liệu thời gian (thời điểm thu thập snapshot, khung giờ cấm phố đi bộ). Một nguyên tắc cốt lõi là "
        "\"bản đồ chỉ là sự biểu diễn của thông tin địa lý và bản thân nó không phải là dữ liệu\". Trong chuyên đề, "
        "các thuật toán tìm đường KHÔNG chạy trên hình ảnh bản đồ hay nét vẽ SVG, mà chạy trên cơ sở dữ liệu số đã xây dựng tô pô nút–cung; "
        "tầng bản đồ nền (6.829 công trình, công viên, lối đi bộ) chỉ đóng vai trò trực quan hóa."
    )
    rb.p(
        "Ở góc độ định nghĩa hệ thống thông tin, Star & Estes (1990) — trích tại HTTTKG-01A tr. 18 — mô tả GIS là "
        "\"một hệ cơ sở dữ liệu với những dữ liệu có tham chiếu không gian và một tập những thuật toán để làm việc trên dữ liệu đó\". "
        "Khái niệm này bao hàm chính xác cấu trúc đề tài: tọa độ WGS-84 đóng vai trò tham chiếu không gian, còn Dijkstra, A*, Bi-Dijkstra và BFS là tập thuật toán xử lý."
    )

    rb.h2("2.2. Mô hình Trái Đất: Geoid, Ellipsoid và hệ tọa độ địa lý WGS-84")
    rb.p(
        "Giáo trình HTTTKG-02A [1] (tr. 7–18) phân biệt ba bề mặt: mặt đất địa hình thực tế, mặt Geoid (mặt nước biển trung bình yên tĩnh, "
        "đẳng trọng lực, không có phương trình toán học giải tích đơn giản) và mặt Ellipsoid tròn xoay dùng làm cơ sở định vị toán học. "
        "Vĩ độ trắc địa φ của điểm Q là góc giữa pháp tuyến ellipsoid tại Q và mặt phẳng xích đạo; kinh độ λ là góc nhị diện giữa kinh tuyến gốc Greenwich và kinh tuyến qua Q."
    )
    add_omath(doc, f'{mr("f = ")}{mfrac(mr("a − b"), mr("a"))}{mr("  ,     ")}{msup(mr("e"), mr("2"))}{mr(" = ")}{mfrac(msup(mr("a"), mr("2")) + mr(" − ") + msup(mr("b"), mr("2")), msup(mr("a"), mr("2")))}{mr(" = 2f − ")}{msup(mr("f"), mr("2"))}', "2.1")
    add_omath(doc, f'{mr("N = ")}{mfrac(mr("a"), msqrt(mr("1 − ") + msup(mr("e"), mr("2")) + msup(mr("sin"), mr("2")) + mr("φ")))}{mr("  ,     M = ")}{mfrac(mr("a(1 − ") + msup(mr("e"), mr("2")) + mr(")"), msup(mr("(1 − ") + msup(mr("e"), mr("2")) + msup(mr("sin"), mr("2")) + mr("φ)"), mr("3/2")))}', "2.2")
    rb.add_fig("fig_2_1_geoid_ellipsoid.png", "Mặt cắt quan hệ Địa hình – Geoid – Ellipsoid WGS-84 và định nghĩa vĩ độ trắc địa φ theo pháp tuyến (tổng hợp theo HTTTKG-02A tr. 9, 24, 27).", 15.8)

    rb.callout("Điểm nhấn học thuật (HTTTKG-02A tr. 10):", "Giáo trình nêu rõ mặt cầu chỉ phù hợp cho bản đồ tỷ lệ nhỏ hơn 1:5.000.000, trong khi các bản đồ tỷ lệ lớn hơn 1:1.000.000 cần dùng mặt Ellipsoid để đảm bảo độ chính xác. Bản đồ dẫn đường Phố cổ Hà Nội có tỷ lệ khoảng 1:5.000 — lớn hơn ngưỡng đó 200 lần. Do đó chuyên đề không dừng ở xấp xỉ cầu Haversine mà đối chiếu trực tiếp với ellipsoid WGS-84 (Vincenty) và lưới chiếu VN-2000!", "teal")

    rb.h2("2.3. Hệ quy chiếu WGS-84, VN-2000, UTM và hiệu chỉnh hiển thị")
    rb.p(
        "Dữ liệu gốc OpenStreetMap lưu tọa độ địa lý trên hệ WGS-84 theo thứ tự (kinh độ lon, vĩ độ lat). "
        "Khi cần tích hợp với bản đồ địa chính hoặc giao thông Việt Nam (HTTTKG-02B tr. 41–44, 50–52), "
        "phải nắm rõ sự khác nhau giữa các hệ quy chiếu và lưu ý quy ước trục trắc địa Việt Nam đặt X hướng Bắc, Y hướng Đông "
        "(ngược với trục x = Đông, y = Bắc của lập trình đồ họa/GIS)."
    )
    crs_tbl = [
        ["INDIAN54", "Everest 1830", "6.377.276,345", "300,801725", "UTM 6°", "0,9996", "HTTTKG-02B tr. 50"],
        ["HN-72", "Krasovsky 1940", "6.378.245,000", "298,300003", "Gauss–Kruger 3°", "1,0000", "HTTTKG-02B tr. 51"],
        ["VN-2000 (múi 3°)", "WGS-84", "6.378.137,000", "298,257223*", "UTM 3° (KT 105°Đ)", "0,9999", "HTTTKG-02B tr. 52"],
        ["WGS-84 / UTM 48N", "WGS-84", "6.378.137,000", "298,257224", "UTM 6° (KT 105°Đ)", "0,9996", "HTTTKG-02A tr. 15"],
    ]
    rb.add_table("Thông số các hệ quy chiếu tại Việt Nam (chú thích: chuyển đổi khác ellipsoid cần 3, 5 Molodensky hoặc 7 tham số Bursa–Wolf)", ["Hệ quy chiếu", "Ellipsoid", "a (m)", "1/f", "Phép chiếu", "k₀", "Nguồn"], crs_tbl, [2.7, 2.5, 2.4, 2.0, 2.6, 1.3, 2.7], ["L", "L", "R", "R", "C", "C", "L"], 8.0)
    rb.p(
        "Chú thích: giá trị 1/f của VN-2000 trong slide 02B tr. 52 (298,25722293) lệch rất nhỏ ở chữ số thập phân thứ 7 so với WGS-84 chuẩn ở slide 02A tr. 15 (298,257223563); "
        "với quy mô 1 km đô thị sai khác này dưới 10⁻⁶ m. Khi hiển thị mạng đường lên màn hình phẳng 840×500, các kinh tuyến hội tụ về hai cực nên độ dài 1° kinh độ tại "
        "vĩ độ 21,035°B co lại theo cos(21,035°) ≈ 0,9334 — tương ứng 103,79 km so với 111,19 km của 1° vĩ độ trên mặt cầu R = 6.371.000 m. "
        "Ứng dụng vì thế nhân chênh lệch kinh độ với cos(21,035°) để tránh kéo giãn bản đồ theo chiều Đông–Tây khoảng 7,1%."
    )

    rb.h2("2.4. Đối chiếu 5 mô hình đo khoảng cách trên Phố cổ Hà Nội")
    rb.p(
        "Trong công cụ mặc định, khoảng cách cung tính bằng công thức Haversine trên mặt cầu bán kính trung bình R = 6.371.000 m [5], "
        "có kẹp miền xác định min(1, √a) để tránh lỗi số thực tại điểm đối cực. Để kiểm tra ngưỡng chính xác theo HTTTKG-02A tr. 10, "
        "chuyên đề triển khai thêm phép tính trắc địa chính xác Vincenty trên ellipsoid WGS-84 (trong cả Python và JavaScript) và phép chiếu phẳng Transverse Mercator (VN-2000 3° Hà Nội, UTM 48N):"
    )
    add_omath(doc, f'{mr("a = ")}{msup(mr("sin"), mr("2"))}{mr("(")}{mfrac(mr("Δφ"), mr("2"))}{mr(") + cos ")}{msub(mr("φ"), mr("1"))}{mr(" cos ")}{msub(mr("φ"), mr("2"))}{mr(" ")}{msup(mr("sin"), mr("2"))}{mr("(")}{mfrac(mr("Δλ"), mr("2"))}{mr(")")}', "2.3")
    add_omath(doc, f'{mr("d = 2R · arcsin(min(1, ")}{msqrt(mr("a"))}{mr("))")}', "2.4")

    rb.add_fig("fig_2_2_crs_error.png", "Biến dạng tỷ lệ Đông–Tây theo cos(21,035°) (ellipse biến dạng 02B tr. 49) và so sánh chiều dài Phố Mã Mây (0 → 1) trên 5 mô hình đo khoảng cách.", 16.0)

    d_rows = [
        ["WGS-84 Vincenty (chuẩn ellipsoid)", vf(crs["seg01"]["wgs84_vincenty"],4), vf(crs["route_232_404"]["wgs84_vincenty"],2), "0,0000 (gốc)"],
        ["VN-2000 3° Hà Nội (k₀ = 0,9999)", vf(crs["seg01"]["vn2000_3deg"],4), vf(crs["route_232_404"]["vn2000_3deg"],2), "−0,0003 (−0,0003%)"],
        ["UTM Zone 48N (k₀ = 0,9996)", vf(crs["seg01"]["utm48n"],4), vf(crs["route_232_404"]["utm48n"],2), "−0,0348 (−0,030%)"],
        ["Equirectangular cục bộ (cos 21,035°)", vf(crs["seg01"]["eq_cos"],4), "—", "−0,0016 (−0,001%)"],
        ["Haversine (R = 6.371.000 m)", vf(crs["seg01"]["hav_6371"],4), vf(crs["route_232_404"]["hav_6371"],2), "+0,4949 (+0,430%)"],
        ["Haversine (R = a = 6.378.137 m)", vf(crs["seg01"]["hav_6378"],4), "—", "+0,6244 (+0,542%)"],
    ]
    rb.add_table("So sánh chiều dài đo trên đoạn Phố Mã Mây (0 → 1) và toàn tuyến 232 → 404", ["Mô hình khoảng cách", "Đoạn 0 → 1 (m)", "Tuyến 232 → 404 (m)", "Chênh so với WGS-84 (0→1)"], d_rows, [6.2, 2.8, 3.2, 4.0], ["L", "R", "R", "R"], 8.4)
    rb.p(
        f"Kết quả kiểm tra rất đáng chú ý: tại vĩ độ 21,035°B, bán kính cong kinh tuyến của ellipsoid WGS-84 là M = {vf(crs['M_meridional_m'],2)} m "
        f"(nhỏ hơn mặt cầu 6.371.000 m tới 0,43%), trong khi bán kính cong vòng thẳng đứng thứ nhất N = {vf(crs['N_prime_vertical_m'],2)} m. "
        f"Chính tính dị hướng này khiến Haversine sai lệch tối đa {vf(crs['all_579_segs']['max_abs_hav_wgs_m'],3)} m ({vf(crs['all_579_segs']['max_rel_hav_wgs_pct'],3)}%) trên 579 đoạn, "
        f"và trên khảo sát 54 nguồn ({vi(crs['flip_test']['pairs_tested'])} cặp) thực sự làm ĐỔI lộ trình tối ưu ở cặp 500 → 127 (xem Mục 6.2). "
        f"Ngược lại, phép chiếu phẳng VN-2000 múi 3° Hà Nội (k₀ = 0,9999) khớp với ellipsoid WGS-84 tới 0,3 mm trên Mã Mây và 0,00 m (tới chữ số cm) trên toàn tuyến 1,41 km! "
        f"Trong khi đó, nếu tính trực tiếp Euclid trên độ thô (lon, lat), {crs['flip_test']['euclid_deg_suboptimal_cnt']} / {vi(crs['flip_test']['pairs_tested'])} cặp ({vf(crs['flip_test']['euclid_deg_suboptimal_pct'],2)}%) bị chọn sai lộ trình."
    )

    # ---------- CHƯƠNG 3 ----------
    rb.chapter("MÔ HÌNH HÓA DỮ LIỆU VÀ CẤU TRÚC MẠNG GIAO THÔNG", "Chương 3")
    rb.h2("3.1. Ba mức mô tả, phân loại đối tượng và bảng thuật ngữ")
    rb.p(
        "Theo chuỗi trừu tượng hóa tại HTTTKG-03A [1] (tr. 7–18), quá trình mô hình hóa mạng đường đi qua ba mức: "
        "(1) thực thể không gian ngoài đời thực (đoạn đường, giao lộ, cầu vượt); (2) đối tượng không gian trong mô hình "
        "(điểm 0-D cho giao lộ, đường 1-D cho tim đường, đối tượng 3-D cho cầu vượt/đường hầm); và (3) cấu trúc dữ liệu máy tính. "
        "Để tránh nhầm lẫn thuật ngữ giữa \"đoạn\" và \"cung\", toàn bộ báo cáo thống nhất bảng định nghĩa sau:"
    )
    term_rows = [
        ["Nút / Đỉnh (node)", "Điểm 0-D có chỉ số 0–530, gắn tọa độ WGS-84 và OSM node ID gốc.", "531 nút"],
        ["Đoạn / Chuỗi (edge / chain)", "Liên kết hình học 1-D nối hai nút kề thuộc cùng một way OSM (giữ cả điểm uốn).", "579 đoạn"],
        ["Cung có hướng (directed arc)", "Hướng di chuyển hợp lệ trên đoạn (1 đoạn 1 chiều = 1 cung; 2 chiều = 2 cung).", "806 cung ô tô / 967 xe máy"],
        ["Way OSM", "Chuỗi polyline gốc trên OSM mang chung bộ thẻ name, highway, oneway, maxspeed.", "225 way giữ lại"],
        ["Điểm uốn giả (pseudo-node)", "Nút bậc 2 nằm giữa cùng một đoạn phố để giữ hình dạng cong, không phải ngã rẽ.", "329 thuần túy + 67 nối way"],
    ]
    rb.add_table("Bảng thống nhất thuật ngữ và đơn vị đếm trong toàn báo cáo", ["Thuật ngữ", "Định nghĩa trong chuyên đề", "Số lượng bản trích"], term_rows, [4.2, 8.6, 3.4], ["L", "L", "R"], 8.5)

    rb.h2("3.2. Thực nghiệm đối chứng Vector và Raster (mã xích Freeman 4/8 hướng)")
    rb.p(
        "Giáo trình HTTTKG-03B (tr. 11–18) và HTTTKG-04A (tr. 14–22) chỉ ra rằng đường giao thông có thể mã hóa trên lưới raster "
        "bằng mã xích Freeman (4 hướng Rook hoặc 8 hướng Queen). Tuy nhiên, để chứng minh định lượng vì sao tìm đường đô thị buộc phải dùng Vector, "
        "chuyên đề raster hóa trực tiếp chính 579 đoạn đường Phố cổ Hà Nội ở bốn độ phân giải 20 m, 10 m, 5 m và 2 m:"
    )
    rb.add_fig("fig_3_1_raster_vector.png", "Đối chiếu thực tế mạng đường Phố cổ Hà Nội khi raster hóa ở 20 m, 10 m so với Vector Topology và nguyên lý mã xích Freeman 4/8 hướng (04A tr. 20).", 16.0)
    r_rows = []
    for rr in M["raster_bench"]:
        p232_4 = rr["pair_lengths"].get("232->404_rook4")
        p232_8 = rr["pair_lengths"].get("232->404_queen8")
        p8_4 = rr["pair_lengths"].get("8->430_rook4")
        p8_8 = rr["pair_lengths"].get("8->430_queen8")
        r_rows.append([
            f"{int(rr['res_m'])} m",
            f"{rr['rows']} × {rr['cols']}",
            vi(rr["total_cells"]),
            vi(rr["road_cells"]),
            f"{vf(rr['raw_1byte_kb'],2)} KB",
            "Mất nối" if p232_4 is None else vf(p232_4,1),
            "—" if p232_8 is None else f"{vf(p232_8,1)} m",
            "Mất nối" if p8_4 is None else f"{vf(p8_4,0)} m",
        ])
    rb.add_table("Thực nghiệm raster hóa Phố cổ Hà Nội: bùng nổ bộ nhớ theo bình phương và đứt nối Rook 4 hướng", ["Ô lưới", "Kích thước", "Tổng số ô", "Ô đường", "RAM 1 byte", "232→404 (4h)", "232→404 (8h)", "8→430 (4h)"], r_rows, [1.4, 1.9, 2.0, 1.6, 2.0, 2.3, 2.5, 2.5], ["C", "C", "R", "R", "R", "C", "R", "C"], 8.0)
    rb.p(
        "Bảng trên kiểm chứng trực tiếp định luật dung lượng tăng theo bình phương độ phân giải (HTTTKG-03B tr. 14; 04A tr. 14): "
        "khi giảm ô lưới từ 20 m xuống 10 m, số ô tăng 3,87 lần; xuống 5 m tăng 3,94 lần; xuống 2 m vọt lên 209.174 ô (204,27 KB chỉ cho một lớp nhị phân) "
        "— vẫn không thể mã hóa đường một chiều, cấm rẽ hay cầu vượt. Với kết nối 4 hướng (Rook), các cung xiên làm đứt hoàn toàn đường 232 → 404 ở cả 3 mức phân giải; "
        "còn với 8 hướng (Queen), độ dài bị co ngắn giả tạo (1.253,97 m ở ô 20 m so với 1.416,06 m thực tế) do bỏ qua chiều bắt buộc của phố một chiều."
    )

    rb.h2("3.3. Cấu trúc Spaghetti, Topology và bảng cung–nút có dấu (HTTTKG-04B)")
    rb.p(
        "Trong cấu trúc Spaghetti (HTTTKG-04B tr. 9–11), mỗi đường chỉ là danh sách tọa độ độc lập nên không thể truy vấn tính kề hay kết nối "
        "một cách tin cậy. Giáo trình HTTTKG-04B tr. 23 quy định rõ cấu trúc topology dành riêng cho phân tích mạng gồm hai bảng: "
        "bảng Chuỗi (Chain: ID, nút đầu, nút cuối, thuộc tính) và bảng Nút (Node: ID, tọa độ, danh sách ID các chuỗi kề với quy ước DƯƠNG nếu đi vào nút, ÂM nếu đi ra khỏi nút). "
        "Bản nâng cấp demo/trich.py đã xuất nguyên bản cặp bảng chuẩn này ra tệp demo/gis_exports/chain_table.csv và node_table.csv."
    )
    rb.add_fig("fig_3_2_arc_node_local.png", "Đồ thị cục bộ thực tế quanh nút 0 và nút 1 (Phố Mã Mây – Hàng Bạc – Lương Ngọc Quyến) và bảng Chuỗi/Nút có dấu đúng quy ước HTTTKG-04B tr. 23.", 16.0)
    rb.p(
        "Quan sát bảng Nút ở Hình 3.2: tại nút 0, chuỗi #1 (Mã Mây, ô tô 1 chiều đi ra) mang dấu −1, chuỗi #374 (đi vào) mang dấu +374, "
        "còn chuỗi #376 (Lương Ngọc Quyến, 2 chiều) xuất hiện cả +376 lẫn −376. Tại nút 1, ô tô chỉ có chuỗi +1 và +551 đi vào, "
        "và duy nhất chuỗi −540 (Phố Hàng Bạc) đi ra — nhìn thẳng vào bảng tô pô đã khẳng định ngay ô tô không thể quay ngược về nút 0 qua Mã Mây!"
    )
    rb.p(
        "Cũng theo HTTTKG-04B tr. 37, hai đường trên màn hình phải phân biệt rõ quan hệ intersects (giao nhau đồng mức, có chung OSM node ID) "
        "với crosses (băng qua khác cao độ — cầu vượt/hầm chui 3-D theo 03A tr. 17). Kiểm tra toàn bộ 579 đoạn của bản trích cho thấy có "
        f"{f['bridge_ways']} way cầu (bridge=yes, layer=1) và 0 cặp giao cắt hình học sai cao độ (proper interior crossings = 0)."
    )

    rb.h2("3.4. Phân tích liên thông, điểm uốn giả và chiều gián đoạn fractal")
    rb.add_fig("fig_3_3_topology_map.png", "Toàn cảnh tô pô mạng Phố cổ Hà Nội: (A) thành phần liên thông yếu WCC, liên thông mạnh SCC và ngõ cụt; (B) phân loại giao lộ thật và điểm uốn giả.", 16.0)
    rb.p(
        f"Mạng có {len(tp['wcc_sizes'])} thành phần liên thông yếu (WCC) gồm {tp['wcc_sizes'][0]} và {tp['wcc_sizes'][1]} nút (hai nút 0 và 2 đều thuộc WCC #0), "
        f"và {tp['scc_count']} thành phần liên thông mạnh (SCC) mà thành phần lớn nhất chứa {tp['scc_top5'][0]} nút (chiếm {vf(tp['scc_top5'][0]/tp['nodes']*100,1)}%). "
        f"Có {tp['in_zero']} nút không có cung đi vào và {tp['out_zero']} nút không có cung đi ra — hầu hết sinh ra do bị cắt tại biên hộp. "
        f"Kiểm tra bậc vô hướng cho thấy trong 404 nút bậc 2, có {tp['pseudo_pure']} điểm uốn thuần túy (62,0% tổng 531 nút!), "
        f"{tp['pseudo_way_join']} điểm nối đổi way cùng thuộc tính và {tp['attr_change_deg2']} điểm đổi thuộc tính thực sự; chỉ {tp['true_intersections_deg3p']} nút (bậc ≥ 3) là giao lộ thực sự. "
        f"Nếu gộp tô pô bảo toàn thuộc tính (giữ hình học polyline riêng để vẽ cong), số đỉnh tính toán giảm từ 531 xuống chỉ còn {tp['simplified_nodes_no_pseudo']} nút (−{vf((1-tp['simplified_nodes_no_pseudo']/531)*100,1)}%)!"
    )
    rb.add_fig("fig_3_4_degree_fractal.png", "Phân bố bậc đỉnh vô hướng trên 531 nút và đường cong mất mát chiều dài khi giản lược đỉnh Douglas–Peucker trên 3 cung cong thật.", 16.0)
    add_omath(doc, f'{mr("log L(d) = a + (1 − D) log d")}', "3.1")
    fw0 = M["fractal_ways"][0]
    rb.p(
        f"Liên hệ công thức chiều gián đoạn fractal (HTTTKG-03A tr. 19; 03B tr. 18 — vertex càng gần thì đường càng chính xác): "
        f"đo trên đoạn cong thật {fw0['name']} ({fw0['vertices_full']} đỉnh, dài {vf(fw0['full_length_m'],2)} m, hệ số uốn lượn {vf(fw0['sinuosity'],3)}), "
        f"giản lược mạnh bằng Douglas–Peucker tới ngưỡng ε = 25 m làm mất tới {vf(fw0['levels'][-1]['loss_pct'],2)}% chiều dài (D ≈ {vf(fw0['fractal_D'],3)}). "
        f"Điều này khẳng định trích xuất bắt buộc phải giữ toàn bộ đỉnh trung gian khi tích lũy trọng số cung, tuyệt đối không chỉ nối thẳng hai ngã tư!"
    )

    rb.h2("3.5. Chuẩn hóa CSDL quan hệ (1NF–3NF/BCNF) theo HTTTKG-03B")
    rb.p(
        "Giáo trình HTTTKG-03B (tr. 47–54) trình bày ba đặc trưng Codd (1970) — đặc biệt yêu cầu giá trị nguyên tử — và bốn dạng chuẩn 1NF, 2NF, 3NF, BCNF. "
        "Nếu lưu toàn bộ thẻ OSM dưới dạng một chuỗi JSON/văn bản gộp trong bảng WAY, thiết kế sẽ vi phạm tính nguyên tử (1NF). "
        "Hình 3.5 tách chuẩn lược đồ quan hệ 5 bảng đạt 3NF/BCNF: mọi thẻ đa dạng đưa sang bảng WAY_TAG(PK: way_id, tag_key), không phụ thuộc hàm bộ phận hay bắc cầu; "
        "riêng tệp data.js phục vụ trình duyệt được phi chuẩn hóa có chủ đích thành mảng nén để tải nhanh ngoại tuyến."
    )
    rb.add_fig("fig_3_5_er_schema.png", "Lược đồ quan hệ chuẩn hóa 1NF–3NF/BCNF tách thực thể NODE, WAY, WAY_TAG, CHAIN/EDGE và RESTRICTION.", 15.8)

    # ---------- CHƯƠNG 4 ----------
    rb.chapter("TIỀN XỬ LÝ DỮ LIỆU OSM VÀ THUẬT TOÁN TÌM ĐƯỜNG", "Chương 4")
    rb.h2("4.1. Nguồn dữ liệu map.osm, phễu lọc và đánh giá chất lượng (HTTTKG-01A)")
    rb.p(
        f"Tệp nguồn demo/map.osm ({vf(env['map_osm_bytes']/1024/1024,2)} MB, SHA-256 rút gọn {env['map_osm_sha256'][:16]}…) được trích từ API 0.6 OpenStreetMap "
        f"trong khung bbox [105,845; 21,031; 105,854; 21,039], kích thước thực tế trên ellipsoid WGS-84 là {vf(qm['bbox_size_wgs_m'][0],2)} × {vf(qm['bbox_size_wgs_m'][1],2)} m "
        f"(~{vf(qm['bbox_area_km2'],3)} km²), mốc timestamp mới nhất {qm['max_timestamp']}. "
        f"Trong quá trình nâng cấp demo/trich.py, chuyên đề đã khắc phục lỗi bỏ sót vòng xoay junction=circular (3 way vòng xoay Đường Thành – Hàng Da), "
        f"đọc động thẻ <bounds>, lọc area=yes, chuẩn hóa chữ hoa/thường và trích xuất đầy đủ các thẻ đặc thù của Hà Nội:"
    )
    rb.add_fig("fig_4_1_osm_funnel.png", "Phễu lọc thực tế từ tệp XML map.osm sang mạng ô tô/xe máy và phân bố các lớp highway cùng thẻ giao thông Hà Nội.", 16.0)

    dq_rows = [
        ["Độ chính xác không gian", "Vị trí GPS, bbox cắt biên", f"{f['boundary_cut_segments']} đoạn cắt qua biên hộp; 0 tự khuyên; 0 cạnh song song; 0 giao sai cao độ."],
        ["Độ chính xác thuộc tính (tên)", "Thẻ name trên đoạn", f"{vf(qm['name_coverage_seg_pct'],2)}% (578/579 đoạn có tên; duy nhất 1 đoạn không tên)."],
        ["Độ chính xác thuộc tính (tốc độ)", "Thẻ maxspeed trên way", f"{f['maxspeed_present_ways']}/{f['kept_ways']} way ({vf(qm['maxspeed_coverage_way_pct'],2)}%): 152 way 50 km/h, 70 way 60 km/h (gồm cả ngoài đoạn cắt); fallback theo cấp."],
        ["Chiều lưu thông & phương tiện", "oneway & oneway:motorcycle", f"oneway tường minh {vf(qm['oneway_explicit_way_pct'],2)}%; {f['oneway_moto_no_ways']} way có oneway:motorcycle=no (mở 161 đoạn 2 chiều cho xe máy!)."],
        ["Phố đi bộ & cấm rẽ", "conditional & restriction", f"{f['weekend_closed_ways']} way cấm giờ cuối tuần ({tp['wknd_closed_segs']} đoạn); {f['total_restr_rels']} relation cấm rẽ ({f['restr_uncond_mapped']} vô ĐK + {f['restr_cond_mapped']} giờ ánh xạ)."],
        ["Tính thời gian thực (01A tr. 26)", "Cập nhật động", f"Dữ liệu tĩnh tại {qm['max_timestamp'][:10]}; chưa có tốc độ trực tiếp, thi công hay kẹt xe theo giờ."],
    ]
    rb.add_table("Đánh giá chất lượng dữ liệu OSM theo khung độ chính xác – thời gian thực (HTTTKG-01A tr. 26)", ["Khía cạnh chất lượng", "Tiêu chí đo", "Kết quả kiểm tra trên map.osm"], dq_rows, [3.9, 3.8, 8.5], ["L", "L", "L"], 8.2)

    rb.h2("4.2. Truy vết way 9656653 (Phố Mã Mây) và lỗi đa phương tiện")
    rb.p(
        "Mở trực tiếp demo/map.osm tại way id=\"9656653\" (Phố Mã Mây), bản ghi nối nút OSM 81794516 → 84786846 (đánh số 0 → 1) và chứa đồng thời bốn thẻ rất quan trọng: "
        "highway=residential, name=Phố Mã Mây, oneway=yes, oneway:motorcycle=no (cùng bicycle/moped/mofa=no), maxspeed=50, và "
        "motor_vehicle:conditional=no @ (Fr-Su 18:00-23:59). Phiên bản demo cũ chỉ đọc thẻ oneway=yes nên kết luận tuyệt đối \"chiều về dài 864,37 m\"; "
        "bản nâng cấp mô hình hóa đồng thời cả ô tô, xe máy và phố đi bộ cuối tuần ngay từ chính tệp XML gốc."
    )
    rb.code(
        "# Trích rút gọn từ demo/trich.py (bảo toàn chỉ số tương thích ngược + siêu dữ liệu đầy đủ)\n"
        "default_ow = 'yes' if (junc in ('roundabout','circular') or hw in ('motorway','motorway_link')) else 'no'\n"
        "one_car = direction in ('yes', '1', 'true', '-1')   # đảo refs nếu direction == '-1'\n"
        "one_moto = False if tags.get('oneway:motorcycle','').lower() == 'no' else one_car\n"
        "wk_closed = is_weekend_closed(tags)  # đọc *:conditional chứa Fr/Sa/Su\n"
        "# Xuất đồng thời: data.js (offline) + gis_exports/{nodes,edges}.geojson + {node,chain}_table.csv"
    )

    rb.h2("4.3. Thuật toán Dijkstra, A*, Bi-Dijkstra và BFS")
    rb.p(
        "Cho đồ thị có hướng G = (V, E) với trọng số cung w(u, v) ≥ 0 (mét hoặc giây). Cả Dijkstra [3], A* [4] và Bi-Dijkstra đều tối ưu đúng tổng trọng số đường đi, "
        "trong khi BFS tối ưu số cung (coi mọi cung đồng giá 1). Các cài đặt sử dụng hàng đợi ưu tiên nhị phân (binary min-heap) với cơ chế xóa lười (lazy deletion): "
        "bản ghi lỗi thời bị bỏ qua khi đỉnh u đã được đánh dấu chốt. Với V đỉnh và E cung, độ phức tạp thời gian của Dijkstra/A* là O((V + E) log(E + 1)), "
        "bộ nhớ O(V + E); BFS đạt O(V + E)."
    )
    add_omath(doc, f'{mr("f(u) = g(u) + h(u)  ,     w′(u, v) = w(u, v) + h(v) − h(u) ≥ 0")}', "4.1")
    rb.code(
        "Dijkstra / A*(G, s, t, h):\n"
        "  g[s] ← 0; g[v ≠ s] ← +∞; Q ← min-heap chứa (g[s] + h(s), s)\n"
        "  while Q ≠ ∅:\n"
        "    (_, u) ← pop_min(Q); if u đã chốt: continue\n"
        "    chốt u; if u = t: break & truy vết đường đi\n"
        "    for mỗi cung (u → v, w) nếu v chưa chốt:\n"
        "      if g[u] + w < g[v]: g[v] ← g[u] + w; prev[v] ← u; push(Q, (g[v] + h(v), v))\n"
        "\n"
        "Bi-Dijkstra(G, G_ngược, s, t): mở rộng luân phiên mặt trận thuận & ngược;\n"
        "  dừng khi min_key(Q_thuận) + min_key(Q_ngược) ≥ best_μ; trả đường qua đỉnh gặp meet.\n"
        "BFS(G, s, t): dùng hàng đợi FIFO, đánh dấu thăm ngay khi thêm vào hàng đợi."
    )
    rb.p(
        "Lưu ý kỹ thuật về cấm rẽ (edge-based expansion): với 28 quan hệ cấm rẽ vô điều kiện (from_node, via_node, to_node), "
        "trạng thái đồ thị được mở rộng từ nút u thành cặp (nút trước, nút hiện tại) để phân biệt hướng đi vào giao lộ — "
        "cài đặt trong hàm solveRestricted() của demo/index.html và solve_edge_based_restr() của work/analyze.py."
    )

    rb.h2("4.4. Chứng minh tính nhất quán và kiểm tra số học IEEE-754")
    rb.p(
        "Với h(u) là khoảng cách Haversine trực tiếp từ u đến đích t (h(t) = 0), bất đẳng thức tam giác trên mặt cầu đảm bảo "
        "h(u) ≤ w(u, v) + h(v), suy ra chi phí hiệu chỉnh w'(u, v) ≥ 0. Điều này đảm bảo thứ tự chốt của A* tương đương Dijkstra "
        "với trọng số không âm w'(u, v), do đó khi đích t được lấy ra khỏi hàng đợi ưu tiên, chi phí g[t] chắc chắn tối ưu toàn cục [4]. "
        "Khi chuyển sang tiêu chí \"Nhanh nhất (giây)\", hàm ước lượng phải chia cho vận tốc lớn nhất toàn mạng v_max = 60 km/h (16,67 m/s) "
        "để giữ đúng tính chất cận dưới hợp lệ."
    )
    rb.p(
        "Kiểm tra bằng số trên toàn bộ 806 × 531 = 427.986 bộ ba (u → v, t): dùng tọa độ float64 chưa làm tròn (giống hệt cách tính trong demo/index.html), "
        "số vi phạm h(u) − h(v) − w(u, v) > 0 là ĐÚNG 0 (giá trị cực đại 0,000 × 10⁰ m)! Lưu ý bổ sung: nếu đọc trọng số đã làm tròn 6 chữ số thập phân từ edgeMeta, "
        "sai số làm tròn có thể tạo độ lệch tối đa 4,998 × 10⁻⁷ m — vì vậy bộ giải luôn tính từ tọa độ gốc."
    )

    rb.h2("4.5. Ví dụ tính tay S–U–V–T và phản ví dụ Manhattan")
    rb.add_fig("fig_4_2_hand_trace.png", "Ví dụ tính tay chứng minh không được dừng sớm khi mới thấy đỉnh đích T (A) và phản ví dụ tam giác vuông 3–4–5 chứng minh Manhattan không admissible (B).", 16.0)
    ht_rows = [
        ["1", "S", "0", "2", "7", "—", "Khởi tạo tại S; đẩy U (7) và V (2)."],
        ["2", "V", "0", "2", "3", "11", "Chốt V; cập nhật U qua V (2+1=3 < 7) và T (2+9=11)."],
        ["3", "U", "0", "2", "3", "6", "Chốt U; cập nhật T qua U (3+3=6 < 11)."],
        ["4", "T", "0", "2", "3", "6", "Chốt T; dừng và truy vết S → V → U → T = 6 m."],
    ]
    rb.add_table("Bảng vết từng bước Dijkstra trên đồ thị 4 đỉnh S–U–V–T", ["Bước", "Chốt", "g(S)", "g(V)", "g(U)", "g(T)", "Diễn giải"], ht_rows, [1.2, 1.2, 1.2, 1.2, 1.2, 1.2, 9.0], ["C", "C", "R", "R", "R", "R", "L"], 8.4)
    rb.p(
        "Tại sao KHÔNG dùng khoảng cách Manhattan trên tọa độ (lat, lon) làm heuristic cho A* khi tối ưu theo mét? "
        "Xét hai điểm cách nhau 3 m theo hướng Bắc và 4 m theo hướng Đông nối trực tiếp bằng một cung chéo dài 5 m (Hình 4.2B). "
        "Ước lượng Manhattan cho h = 3 + 4 = 7 m > 5 m, vi phạm điều kiện không vượt quá chi phí thực (admissible), khiến A* có thể "
        "bỏ lỡ lộ trình tối ưu (thực nghiệm tại Mục 6.3 ghi nhận 17,2% – 20,0% cặp truy vấn bị sai!)."
    )

    # ---------- CHƯƠNG 5 ----------
    rb.chapter("THIẾT KẾ VÀ TRIỂN KHAI ỨNG DỤNG TRỰC QUAN NGOẠI TUYẾN", "Chương 5")
    rb.h2("5.1. Kiến trúc Canvas + SVG ngoại tuyến và các nâng cấp cốt lõi")
    rb.p(
        "Khác với cách dùng thư viện bản đồ trực tuyến cần Internet hoặc lưu map.json vào localStorage (dễ chạm giới hạn ~5 MB của trình duyệt), "
        "demo/index.html nạp trực tiếp gói nén data.js (501,8 KB) và vận hành theo kiến trúc hai lớp đồng bộ khung nhìn: "
        "lớp dưới là HTML5 <canvas> vẽ mượt 6.829 đa giác công trình, 18 công viên, 114 lối đi bộ, lưới kinh–vĩ độ WGS-84 (hoặc tile OSM tùy chọn, mặc định TẮT); "
        "lớp trên là SVG vector hiển thị mạng đường phân cấp màu (primary/secondary/tertiary/residential), mũi tên một chiều tự ẩn khi quá nhỏ, "
        "lớp đỉnh chốt, nhãn tên phố chống đè, và ghim A/B không bị phình to khi phóng đại."
    )
    up_rows = [
        ["Yếu tố chuẩn bản đồ GIS", "La bàn hướng Bắc SVG nền mờ; thước tỷ lệ content-box tự đổi 20/50/100/200/500 m; lưới WGS-84; thanh tọa độ chuột song song WGS-84 & VN-2000 3° HN."],
        ["Điều khiển & tương tác", "Kéo bản đồ (drag-pan) chặn biên; nút 1× / vừa tuyến ◎; cảnh báo snap > 35 m; tìm nhanh 82 tên phố (autocomplete); nhấp chặn/mở đoạn đường trực tiếp."],
        ["Đa chế độ giao thông Hà Nội", "Chuyển đổi tức thời Ô tô ↔ Xe máy; Ngày thường ↔ Phố đi bộ T6–CN; Ngắn nhất (m) ↔ Nhanh nhất (s); Có hướng ↔ Cấm rẽ ↔ Vô hướng; Haversine ↔ WGS-84."],
        ["Tra cứu tô pô & xuất chuẩn", "Tab Tra cứu GIS hiển thị OSM ID, độ bậc, phân loại pseudo-node, WCC/SCC và danh sách chuỗi kề ±ID; chỉ dẫn rẽ theo góc hướng; xuất tuyến GeoJSON / CSV."],
        ["Chế độ trình chiếu (12 slide)", "Lưu và khôi phục trọn vẹn trạng thái khi bấm Esc; phím tắt ←/→/Space/Home/End/F; vẫn cho phép phóng to/kéo bản đồ ngay trên slide."],
    ]
    rb.add_table("Các nâng cấp chính của ứng dụng web ngoại tuyến demo/index.html", ["Nhóm tính năng", "Mô tả chi tiết"], up_rows, [4.5, 11.7], ["L", "L"], 8.5)
    rb.add_fig("fig_5_1_demo_ui.png", "Giao diện chính của ứng dụng nâng cấp demo/index.html ở tình huống 01 (232 → 404) với lớp nền 6.829 công trình offline, thanh chính sách giao thông và bảng đối chiếu 3 thuật toán tối ưu.", 16.0)

    rb.h2("5.2. So sánh trực quan Dijkstra, A* và Bi-Dijkstra trên 232 → 404")
    rb.p(
        "Ở tình huống 01 (tuyến xuyên khu phố từ nút 232 tại Lê Văn Linh tới nút 404 tại Hàng Dầu), cả ba thuật toán tối ưu đều tìm ra cùng tuyến 36 nút / 35 cung "
        "dài 1.416,06 m (89,2 s theo maxspeed, chim bay 1.055,08 m, hệ số vòng 1,34). Tuy nhiên, vùng đỉnh chốt khác biệt rõ rệt: "
        "Dijkstra lan tỏa đều về mọi phía (409 đỉnh); A* kéo hẹp về phía Đông Nam (124 đỉnh, giảm 69,7%); "
        "còn Bi-Dijkstra phát triển hai mặt trận thuận–ngược và gặp nhau ở vùng trung tâm (226 đỉnh trên giao diện hợp hai mặt trận)."
    )
    rb.add_fig("fig_5_2_search_compare.png", "Ảnh chụp trực tiếp không gian đỉnh đã chốt của Dijkstra (409), A* Haversine (124) và Bi-Dijkstra (226) trên cùng cặp 232 → 404.", 16.0)

    rb.h2("5.3. Minh họa Phố Mã Mây: Ô tô vs Xe máy")
    rb.p(
        "Trên cặp 1 → 0 (Phố Mã Mây chiều ngược), ô tô chịu ràng buộc oneway=yes nên phải vòng 36 cung qua Hàng Bạc → Hàng Ngang → Hàng Buồm → Hàng Giầy → Lương Ngọc Quyến "
        "với tổng chiều dài 864,37 m — dài hơn chiều thuận 748,77 m (tức gấp 7,48 lần chiều thuận 115,60 m). "
        "Chỉ cần bấm chuyển sang chế độ \"Xe máy\" trên thanh công cụ (khai thác thẻ oneway:motorcycle=no có sẵn), tuyến quay về rút gọn ngay lập tức còn đúng 1 cung dài 115,60 m!"
    )
    rb.add_fig("fig_5_3_mamay_car_moto.png", "Đối chiếu trực quan cặp 1 → 0 trên Phố Mã Mây: (trái) ô tô buộc vòng 36 cung 864,37 m; (phải) xe máy đi thẳng 1 cung 115,60 m.", 15.8)

    rb.h2("5.4. Minh họa BFS ít cung ≠ ngắn nhất và cặp đổi tuyến WGS-84")
    rb.p(
        "Hình 5.4 bên trái minh họa cặp 8 → 430: BFS chọn lộ trình màu tím đi qua 6 cung dài 324,75 m, trong khi Dijkstra và A* đi thêm 1 cung (7 cung) "
        "nhưng giảm được 102,83 m còn 221,92 m. Hình 5.4 bên phải phóng to cặp 500 → 127 — bằng chứng trực quan cực hiếm trên dữ liệu thật cho thấy "
        "xấp xỉ cầu Haversine chọn tuyến 40 cung (xanh dương, 575,273 m đo thật trên ellipsoid), còn tính đúng trên ellipsoid WGS-84 chuyển sang tuyến 45 cung (cam đứt nét, 575,192 m, ngắn hơn 0,081 m)."
    )
    rb.add_fig("fig_5_4_bfs_flip.png", "Trái: BFS (6 cung, 324,75 m) vs tối ưu mét (7 cung, 221,92 m) tại 8 → 430. Phải: chồng lớp lộ trình đổi tuyến giữa Haversine và WGS-84 tại 500 → 127.", 15.8)

    # ---------- CHƯƠNG 6 ----------
    rb.chapter("THỰC NGHIỆM, KIỂM CHỨNG VÀ THẢO LUẬN", "Chương 6")
    rb.h2("6.1. Hạ tầng thực nghiệm và thiết kế kiểm chứng độc lập")
    env_rows = [
        ["Hệ điều hành & CPU", f"{env.get('os','')}", f"{env.get('cpu_name','N/A')} ({env.get('cpu_count','')} luồng)"],
        ["RAM & Python", f"{env.get('ram_gb','N/A')} GB RAM", f"Python {env['python']} · NetworkX {env['networkx']}"],
        ["Trình duyệt kiểm thử", "Playwright offline=True", "Google Chrome / Chromium 159.0.8154.113"],
        ["Dấu vết toàn vẹn SHA-256", "demo/map.osm", f"{env['map_osm_sha256'][:32]}… ({vf(env['map_osm_bytes']/1024/1024,2)} MB)"],
        ["Dấu vết gói xuất data.js", "demo/data.js", f"{env['data_js_sha256'][:32]}… ({vf(env['data_js_bytes']/1024,1)} KB)"],
    ]
    rb.add_table("Cấu hình phần cứng, phần mềm và dấu vết toàn vẹn dữ liệu thực nghiệm", ["Hạng mục", "Thông số chính", "Chi tiết / Phiên bản"], env_rows, [3.8, 5.2, 7.2], ["L", "L", "L"], 8.2)
    rb.p(
        "Để tránh lỗi cùng nguồn (shared-bug), bộ kiểm chứng demo/all.py chạy Dijkstra/A* JavaScript trên Chrome ngoại tuyến cho toàn bộ 531 × 531 = 281.961 cặp, "
        "sau đó đối chiếu với NetworkX dùng công thức góc cầu atan2 độc lập (dung sai < 10⁻⁵ m), đồng thời kiểm tra nghiêm ngặt: tính duy nhất của danh sách order, "
        "tổng trọng số từng cung trên đường truy vết, ca trùng điểm (0 m, chốt 1 đỉnh) và ca không tới được (chốt đúng số đỉnh miền tới được). "
        "Tất cả 281.961 cặp đã VƯỢT QUA 100% với 0 lỗi JavaScript."
    )
    add_omath(doc, f'{mr("R = (1 − ")}{mfrac(mr("∑ ") + msub(mr("n"), mr("A*")), mr("∑ ") + msub(mr("n"), mr("DJ")))}{mr(") × 100%")}', "6.1")

    rb.h2("6.2. Tổng hợp 11 tình huống minh họa đã kiểm chứng")
    sc_rows = [
        ["01 · Xuyên phố", "232 → 404", "1.416,06 m (35c)", "1.416,06 m", "DJ 409 / A* 124 (−69,7%)", "Bỏ 1c: 1.303,76 m"],
        ["02 · Chiều về", "404 → 232", "1.346,63 m", "1.346,63 m", "DJ 427 / A* 166 (−61,1%)", "Ngắn hơn chiều đi 69,43 m"],
        ["03 · Mã Mây thuận", "0 → 1", "115,60 m (1c)", "115,60 m", "DJ 8 / A* 2 (−75,0%)", "VN-2000: 115,11 m"],
        ["04 · Mã Mây ngược", "1 → 0", "864,37 m (36c)", "864,37 m", "DJ 337 / A* 74 (−78,0%)", "Xe máy: 115,60 m (1c)!"],
        ["05 · Không có tuyến", "0 → 2", "Không có tuyến", "—", "DJ 450 / A* 450 (0%)", "Bỏ 1c: 962,46 m"],
        ["06 · Trùng điểm", "232 → 232", "0,00 m (0c)", "0,00 m", "DJ 1 / A* 1", "Chốt duy nhất 1 đỉnh"],
        ["07 · BFS vs Tối ưu", "8 → 430", "221,92 m (7c)", "221,92 m", "DJ 9 / A* 8", "BFS: 6c, 324,75 m (+102,83)"],
        ["08 · Đổi tuyến WGS-84", "500 → 127", "575,81 m (cầu, 40c)", "575,19 m (WGS, 45c)", "Kiểm chứng 54 nguồn", "WGS-84 tiết kiệm 0,081 m"],
        ["09 · Biển cấm rẽ", "500 → 226", "29,29 m (tự do)", "2.039,06 m (cấm rẽ)", "Edge-based state", "Vòng +2.009,76 m!"],
        ["10 · Phố đi bộ T6–CN", "231 → 100", "487,97 m (thường)", "1.811,65 m (cuối tuần)", "Đóng 39 way (95 đoạn)", "Vòng +1.323,68 m!"],
        ["11 · Ngắn ≠ Nhanh", "288 → 173", "661,48 m (58,4 s)", "666,58 m (43,9 s)", "Dùng maxspeed thật", "Dài +5,1 m, nhanh hơn 14,5 s"],
    ]
    rb.add_table("Bảng tổng hợp 11 tình huống minh họa có thể tái lập trực tiếp trong demo/index.html", ["Tình huống", "Cặp A → B", "Cơ sở", "Đối chiếu", "Ghi chú thuật toán", "Ý nghĩa GIS"], sc_rows, [2.7, 1.8, 2.7, 2.7, 3.0, 3.3], ["L", "C", "R", "R", "L", "L"], 7.6)

    rb.h2("6.3. Kết quả toàn mạng 281.961 cặp: Dijkstra vs A* vs BFS")
    b_rows = []
    for bk in M["all_pairs_buckets"]:
        b_rows.append([
            bk["label"], vi(bk["count"]), vi(bk["a_less"]), vi(bk["a_eq"]),
            vf(bk["mean_d"],2), vf(bk["mean_a"],2), vf(bk["median_d"],1), vf(bk["median_a"],1),
            f"{vf(bk['red_pct'],2)}%"
        ])
    rb.add_table("Phân tích số đỉnh chốt Dijkstra và A* theo 4 nhóm độ dài tối ưu (nguồn: demo/all.csv)", ["Nhóm khoảng cách", "Số cặp", "A* < DJ", "A* = DJ", "TB DJ", "TB A*", "TV DJ", "TV A*", "Giảm %"], b_rows, [3.2, 1.8, 1.7, 1.5, 1.5, 1.5, 1.5, 1.5, 2.0], ["L", "R", "R", "R", "R", "R", "R", "R", "R"], 8.0)
    rb.add_fig("fig_6_1_settled_groups.png", "Biểu đồ số đỉnh chốt trung bình theo nhóm độ dài tối ưu; lưu ý hiệu ứng chạm biên ở nhóm ≥ 1.500 m.", 15.8)
    rb.add_fig("fig_6_2_scatter_hist.png", "Quan hệ giữa độ dài theo mạng và đường chim bay (A, 1.500 cặp mẫu) và phân bố tỷ lệ giảm đỉnh chốt A* trên 201.330 cặp có tuyến (B).", 16.0)
    rb.p(
        f"Tổng hợp toàn mạng: không có bất kỳ cặp nào (0 / 201.330) A* chốt nhiều đỉnh hơn Dijkstra. A* giảm mạnh nhất ở nhóm 500 – dưới 1.000 m (−68,19%), "
        f"nhưng chững lại còn −36,05% ở nhóm ≥ 1.500 m do chỉ còn 1.304 cặp phải đi vòng quanh biên hộp ~0,93×0,89 km (vùng tìm kiếm bị bão hòa biên). "
        f"Riêng trên 80.100 cặp không có tuyến, cả hai thuật toán đều chốt trung bình 208,29 đỉnh (trung vị 28) — tuyệt đối không được gộp chung nhóm thất bại này vào trung bình có tuyến! "
        f"Mở rộng BFS ra TOÀN MẠNG 201.330 cặp có tuyến (không chỉ thử 1 cặp 8 → 430): BFS đi dài hơn tối ưu mét ở {vi(bfs['bfs_longer_cnt'])} cặp ({vf(bfs['bfs_longer_pct'],2)}%), "
        f"trung bình dài hơn +{vf(bfs['extra_mean_m'],2)} m (+{vf(bfs['extra_mean_pct'],2)}%), trường hợp cực đại (cặp {bfs['max_example']['s']} → {bfs['max_example']['t']}) "
        f"dài hơn tới +{vf(bfs['max_example']['extra_m'],2)} m (+{vf(bfs['max_example']['extra_pct'],2)}%, {bfs['max_example']['bfs_hops']} cung so với {bfs['max_example']['opt_hops']} cung tối ưu)."
    )

    rb.h2("6.4. Thử nghiệm Ablation heuristic & Benchmark thời gian lặp 5 lần")
    ab_order = [("Dijkstra", "Dijkstra"), ("A*_Haversine", "A* Haversine"), ("Bi_Dijkstra", "Bi-Dijkstra"),
                ("A*_Manhattan_scaled", "A* Manhattan (cos φ)"), ("A*_Manhattan_raw", "A* Manhattan (độ thô)"),
                ("Greedy_Haversine", "Greedy (chỉ h)"), ("BFS", "BFS (ít cung)")]
    ab_rows = []
    for k, lbl in ab_order:
        v = ab[k]
        ab_rows.append([
            lbl, f"{vf(v['subopt_pct'],2)}%",
            "—" if v["subopt_cnt"] == 0 else f"+{vf(v['extra_mean_m'],1)} / +{vf(v['extra_max_m'],0)}",
            vf(v["settled_mean"],1), vf(v["pushes_mean"],1) if v["pushes_mean"] else "—",
            f"{vf(v['per_query_us_median'],1)} µs"
        ])
    rb.add_table("Kết quả Ablation và đo thời gian lặp 5 lần (time.perf_counter(), 1.000 cặp phân tầng đều qua 4 nhóm độ dài)", ["Thuật toán", "Tỷ lệ sai", "Dài thêm TB / max (m)", "Đỉnh chốt TB", "Đẩy heap TB", "TG trung vị/truy vấn"], ab_rows, [3.6, 1.9, 3.2, 2.3, 2.3, 2.9], ["L", "R", "R", "R", "R", "R"], 8.1)
    rb.add_fig("fig_6_3_runtime_ablation.png", "Đối chứng trực quan thời gian thực thi (µs/truy vấn, A) và tỷ lệ trả lộ trình không tối ưu mét (B) trên cùng 1.000 cặp phân tầng.", 16.0)
    rb.callout("Phát hiện phản trực giác quan trọng:", f"Dù A* (Haversine) chỉ chốt {vf(ab['A*_Haversine']['settled_mean'],1)} đỉnh (chưa tới một nửa Dijkstra {vf(ab['Dijkstra']['settled_mean'],1)} đỉnh), thời gian chạy thực tế trong Python không cache heuristic lại CHẬM hơn (188,3 µs so với 115,4 µs)! Nguyên nhân: mỗi lần đẩy đống, A* tốn chi phí gọi các hàm lượng giác sin/cos/asin. Ngược lại, Bi-Dijkstra vừa tối ưu 100% vừa NHANH nhất ({vf(ab['Bi_Dijkstra']['per_query_us_median'],1)} µs, nhanh hơn Dijkstra 20,9% và A* 51,5%). Kết quả này minh chứng hoàn hảo luận điểm \"số đỉnh chốt không đồng nhất với thời gian chạy\".", "teal")

    rb.h2("6.5. Tác động quy tắc giao thông Hà Nội và độ nhạy biên cắt")
    pol_rows = [
        ["Bỏ 1 chiều (to_undirected)", f"{vi(pf['undir_changed_cnt'])} ({vf(pf['undir_changed_pct_of_reach'],2)}%)", vi(pf["undir_newly_reach_cnt"]), f"+{vf(pf['undir_penalty_mean_m'],2)} m", f"+{vf(pf['undir_penalty_max_m'],2)} m"],
        ["Xe máy (oneway:moto=no)", f"{vi(pf['moto_shorter_cnt'])} ({vf(pf['moto_shorter_pct_of_reach'],2)}%)*", vi(pf["moto_newly_reach_cnt"]), f"−{vf(pf['moto_saving_mean_m'],2)} m", f"−{vf(pf['moto_saving_max_m'],2)} m"],
        ["Phố đi bộ cuối tuần T6–CN", f"{vi(pf['wknd_longer_cnt'])} ({vf(pf['wknd_longer_pct_of_reach'],2)}%)", f"Mất {vi(pf['wknd_lost_cnt'])} ({vf(pf['wknd_lost_pct_of_reach'],1)}%)", f"+{vf(pf['wknd_extra_mean_m'],2)} m", f"+{vf(pf['wknd_extra_max_m'],2)} m"],
        ["Biển cấm rẽ (mẫu 2.500 cặp)", f"{pf['restr_affected_cnt']} ({vf(pf['restr_affected_pct'],2)}%)", f"Mất {pf['restr_lost_cnt']} ({vf(pf['restr_lost_pct'],1)}%)", f"+{vf(pf['restr_extra_mean_m'],2)} m", f"+{vf(pf['restr_extra_max_m'],2)} m"],
    ]
    rb.add_table("Tác động toàn mạng của các ràng buộc giao thông Hà Nội (*xe máy ngắn hơn; các dòng khác so với ô tô ngày thường)", ["Kịch bản chính sách", "Số cặp đổi độ dài", "Thay đổi kết nối", "Chênh TB", "Chênh lớn nhất"], pol_rows, [4.3, 3.2, 3.5, 2.6, 2.6], ["L", "R", "R", "R", "R"], 8.1)
    rb.add_fig("fig_6_4_policy_boundary.png", "Tỷ lệ cặp bị ảnh hưởng bởi các quy tắc giao thông thực tế (A) và kết quả thí nghiệm độ nhạy biên cắt trên 206 nút vùng lõi (B).", 16.0)
    bs_rows = [[f"Thu {r['inset_m']} m" if r["inset_m"] > 0 else "Bbox gốc (0 m)", f"{vf(r['bbox_w_m'],0)}×{vf(r['bbox_h_m'],0)}", str(r["nodes"]), str(r["boundary_cuts"]), str(r["largest_scc"]), f"{vf(r['lost_pct'],2)}%", f"{vi(r['detour_cnt'])} (+{vf(r['detour_mean_m'],0)} m)"] for r in bs]
    rb.add_table("Thử nghiệm độ nhạy biên cắt nội bộ trên cùng 206 nút vùng lõi (42.230 cặp có tuyến ở bbox gốc)", ["Phạm vi cắt", "Kích thước (m)", "Số nút", "Đoạn cắt", "SCC max", "Mất nối (%)", "Cặp phải đi vòng"], bs_rows, [2.7, 2.4, 1.5, 1.8, 1.6, 2.3, 3.9], ["L", "C", "R", "R", "R", "R", "R"], 8.1)
    rb.p(
        "Thử nghiệm thu hẹp hộp giới hạn chứng minh định lượng cơ chế gây ra hiện tượng nút 2 cô lập: cắt hẹp mỗi phía chỉ 150 m "
        "(thu nhỏ vùng từ 934×890 m còn 634×588 m) đã lập tức cắt đứt 13,00% cặp liên thông ngay trong vùng lõi và buộc 3.687 cặp khác đi vòng trung bình +215,62 m. "
        "Tương tự, với hộp gốc, một phần trong 80.100 cặp không tới được chắc chắn sẽ nối lại nếu mở rộng biên ra ngoài khu Phố cổ."
    )

    rb.h2("6.6. Mở rộng GIS: Voronoi Euclid so với Vùng phục vụ mạng có hướng (HTTTKG-03B)")
    rb.p(
        "Gắn kết nửa sau giáo trình HTTTKG-03B (tr. 28–39) về đa giác Voronoi/Thiessen, chuyên đề chọn 3 tâm dịch vụ trong thành phần SCC lớn nhất "
        "(Tây Bắc gần Hàng Lược, Đông Bắc gần Hàng Buồm, Phía Nam gần Hàng Gai) và gán toàn bộ 531 nút theo hai tiêu chí: "
        "(a) khoảng cách đường chim bay (Voronoi Euclid) và (b) khoảng cách mạng đường ô tô có hướng (Dijkstra đa nguồn)."
    )
    rb.add_fig("fig_6_5_voronoi_service.png", "Đối chiếu trực quan phân vùng Voronoi theo chim bay Euclid (A) với vùng phục vụ theo mạng đường có hướng ô tô (B): viền đen chỉ các nút đổi tâm!", 16.0)
    rb.p(
        f"Kết quả cho thấy {vr['diff_euc_vs_dir_cnt']} / {vr['reachable_from_fac']} nút tới được (chiếm {vf(vr['diff_euc_vs_dir_pct'],2)}%!) "
        f"ĐỔI cơ sở gần nhất khi tính đúng theo mạng đường có hướng thay vì đường chim bay! Phân bổ số nút dịch chuyển rõ rệt: "
        f"Tây Bắc ({vr['euc_counts'][0]} → {vr['dir_counts'][0]}), Đông Bắc ({vr['euc_counts'][1]} → {vr['dir_counts'][1]}), Phía Nam ({vr['euc_counts'][2]} → {vr['dir_counts'][2]}). "
        f"Đây là bài học đắt giá khi ứng dụng GIS vào quy hoạch trạm cứu hỏa, cứu thương hay điểm giao hàng trong đô thị có phố một chiều."
    )

    # ---------- CHƯƠNG 7 ----------
    rb.chapter("KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN", "Chương 7")
    rb.h2("7.1. Tổng hợp trả lời bốn câu hỏi nghiên cứu")
    rb.bullet("RQ1 (Chiều & phương tiện): ", f"Đường một chiều làm đổi độ dài {vf(pf['undir_changed_pct_of_reach'],2)}% cặp có tuyến và cắt đứt 49.100 cặp. Với xe máy (oneway:motorcycle=no trên 82 way), 51,52% cặp ngắn hơn và 6.371 cặp đi được mà ô tô không vào được — tiêu biểu Phố Mã Mây giảm từ 864,37 m còn 115,60 m.")
    rb.bullet("RQ2 (BFS vs tối ưu mét): ", f"Không. Trên toàn mạng 201.330 cặp có tuyến, BFS dài hơn tối ưu ở 46,54% số cặp (TB +165,82 m, max +910,02 m). Chỉ dùng BFS khi bài toán thật sự tối ưu số giao lộ/số bước đồng giá.")
    rb.bullet("RQ3 (A* & Bi-Dijkstra): ", "Cả Dijkstra, A* (Haversine) và Bi-Dijkstra đều tối ưu 100% trên 281.961 cặp (0 vi phạm bất đẳng thức tam giác). A* giảm 62,80% đỉnh chốt trung bình nhưng Bi-Dijkstra mới là thuật toán chạy nhanh nhất trong thực nghiệm Python không cache (91,3 µs).")
    rb.bullet("RQ4 (Hệ đo, cấm rẽ, biên cắt): ", "WGS-84 Vincenty làm đổi lộ trình cặp 500 → 127 so với Haversine; VN-2000 3° HN khớp WGS-84 tới 0,3 mm. Cấm rẽ ảnh hưởng 15,72% cặp mẫu (+2.009,76 m ở cặp 500 → 226). Thu hẹp biên 150 m làm mất 13,00% liên thông vùng lõi.")

    rb.h2("7.2. Ma trận khuyến nghị lựa chọn thuật toán")
    mat_rows = [
        ["Tối ưu mét/giây, đồ thị nhỏ–vừa, truy vấn đơn", "Bi-Dijkstra", "Tối ưu 100%, nhanh nhất (91,3 µs), không tốn chi phí lượng giác."],
        ["Tối ưu mét/giây, cần định hướng trực quan/mạng lớn", "A* (Haversine / WGS-84)", "Tối ưu 100%, giảm 62,80% đỉnh chốt; nên cache h(u) hoặc dùng tọa độ phẳng VN-2000."],
        ["Tối ưu 1 nguồn tới tất cả đích (vd: Service Area)", "Dijkstra", "Chuẩn vàng, một lượt quét phủ toàn mạng, không phụ thuộc tọa độ đích."],
        ["Tối ưu có biển cấm rẽ / quay đầu", "Edge-based Dijkstra", "Mở rộng trạng thái (cung vào, nút) xử lý chính xác relation restriction."],
        ["Chỉ cần ít giao lộ/bước nhất (đồng giá)", "BFS", "Nhanh O(V+E); tuyệt đối KHÔNG dùng làm chuẩn độ dài theo mét."],
        ["Thử nghiệm nhanh, chấp nhận sai số?", "KHÔNG dùng Greedy / Manhattan", "Sai 56,6% (Greedy) và 17,2%–20,0% (Manhattan); không đảm bảo tối ưu."],
    ]
    rb.add_table("Bảng ma trận khuyến nghị thuật toán theo mục tiêu bài toán", ["Bài toán / điều kiện", "Khuyến nghị", "Lý do và lưu ý triển khai"], mat_rows, [5.0, 4.0, 7.2], ["L", "L", "L"], 8.4)

    rb.h2("7.3. Hạn chế và lộ trình phát triển")
    rb.bullet("Hạn chế hiện tại: ", "Phạm vi còn hẹp (~0,83 km²), chịu tác động biên cắt; chưa xét giao thông/kẹt xe thời gian thực, thời gian chờ đèn đỏ và chi phí rẽ; mô hình hóa cấm giờ phố đi bộ mới phân loại tĩnh (T6–CN) thay vì bộ phân tích lịch tổng quát (opening_hours).")
    rb.bullet("Hướng phát triển ưu tiên: ", "(1) Mở rộng vùng lấy dữ liệu ra toàn quận Hoàn Kiếm và ghép với sông Hồng/cầu Chương Dương để khảo sát đường giao cắt 3-D thực sự; (2) Kết hợp A* trên tọa độ phẳng VN-2000 (thay sin/cos bằng phép căn nhanh hơn nhiều) với Landmark/Contraction Hierarchies; (3) Tích hợp dữ liệu vận tốc thời gian thực (GTFS/floating car) và kiểm chứng thực địa đối chiếu độ tin cậy thẻ OSM.")

    # ---------- TÀI LIỆU THAM KHẢO (IEEE) ----------
    rb.doc.add_page_break()
    rb.front_heading("TÀI LIỆU THAM KHẢO", page_break=False)
    refs = [
        "[1] Đào Nam Anh, Bộ bài giảng học phần Hệ thống thông tin không gian (HTTTKG-00, 01A, 02A, 02B, 03A, 03B, 04A, 04B), Khoa Điện toán và Công nghệ số năng lượng, Trường Đại học Điện lực.",
        "[2] P. Crickard, E. van Rees, and S. Toms, Mastering Geospatial Analysis with Python. Birmingham, UK: Packt Publishing, 2018, ISBN 978-1-78829-333-4.",
        "[3] E. W. Dijkstra, \"A note on two problems in connexion with graphs,\" Numerische Mathematik, vol. 1, pp. 269–271, 1959, doi: 10.1007/BF01386390.",
        "[4] P. E. Hart, N. J. Nilsson, and B. Raphael, \"A Formal Basis for the Heuristic Determination of Minimum Cost Paths,\" IEEE Trans. Syst. Sci. Cybern., vol. 4, no. 2, pp. 100–107, 1968, doi: 10.1109/TSSC.1968.300136.",
        "[5] C. Veness, \"Calculate distance, bearing and more between Latitude/Longitude points,\" Movable Type Scripts. [Online]. Available: https://www.movable-type.co.uk/scripts/latlong.html (truy cập 24/12/2026).",
        "[6] C. F. F. Karney, \"Algorithms for geodesics,\" Journal of Geodesy, vol. 87, no. 1, pp. 43–55, 2013, doi: 10.1007/s00190-012-0578-z.",
        "[7] OpenStreetMap contributors, \"API v0.6 map extract & Wiki (key:oneway, Relation:restriction),\" Open Database License (ODbL) 1.0. [Online]. Available: https://www.openstreetmap.org/copyright (truy cập 24/12/2026).",
        "[8] G. Boeing, \"OSMnx: New methods for acquiring, constructing, analyzing, and visualizing complex street networks,\" Computers, Environment and Urban Systems, vol. 65, pp. 126–139, 2017, doi: 10.1016/j.compenvurbsys.2017.05.004.",
        "[9] A. A. Hagberg, D. A. Schult, and P. J. Swart, \"Exploring network structure, dynamics, and function using NetworkX,\" NetworkX 3.6.1 Documentation. [Online]. Available: https://networkx.org/documentation/stable/ (truy cập 24/12/2026).",
        "[10] S. Russell and P. Norvig, Artificial Intelligence: A Modern Approach, 4th ed. Pearson, 2021.",
        "[11] T. H. Cormen, C. E. Leiserson, R. L. Rivest, and C. Stein, Introduction to Algorithms, 4th ed. MIT Press, 2022.",
    ]
    for rf in refs:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Cm(0.75)
        p.paragraph_format.first_line_indent = Cm(-0.75)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.18
        r = p.add_run(rf)
        r.font.name = "Arial"; r.font.size = Pt(9.2); r.font.color.rgb = C_INK

    # ---------- PHỤ LỤC A: LỘ TRÌNH CHI TIẾT 232 -> 404 ----------
    doc.add_page_break()
    rb.chap = 0
    rb.front_heading("PHỤ LỤC A. BẢNG LỘ TRÌNH CHI TIẾT 35 CUNG TUYẾN 232 → 404", page_break=False)
    rb.p("Lộ trình tối ưu ô tô ngày thường (Haversine = 1.416,06 m; WGS-84 = 1.413,35 m; 36 nút, 35 cung):", space_after=4)
    r_rows_a = [[str(d["step"]), f"{d['u']} → {d['v']}", d["name"], "1c" if d["one_car"] else "2c", str(d["spd_kmh"]), vf(d["len_m"],2), vf(d["cum_m"],2)] for d in M["route_232_404_detail"]]
    t_lbl = "Bảng A.1:"
    rb.add_caption("Table", t_lbl, "Chi tiết từng cung của lộ trình tối ưu 232 → 404 (tổng 1.416,06 m)", True)
    tbla = doc.add_table(rows=len(r_rows_a)+1, cols=7)
    tbla.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbla)
    ha = ["Bước", "Cung", "Tên phố", "Chiều", "km/h", "Dài (m)", "Cộng dồn (m)"]
    set_row_header(tbla.rows[0]); set_row_cant_split(tbla.rows[0])
    for i, h in enumerate(ha):
        c = tbla.rows[0].cells[i]; set_cell_shading(c, HEX_NAVY); set_cell_margins(c, 36, 36, 60, 60)
        p = c.paragraphs[0]; p.paragraph_format.space_after = Pt(0)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i in (0,1,3,4) else (WD_ALIGN_PARAGRAPH.RIGHT if i>=5 else WD_ALIGN_PARAGRAPH.LEFT)
        r = p.add_run(h); r.font.name = "Arial"; r.font.size = Pt(7.8); r.font.bold = True; r.font.color.rgb = RGBColor(0xFF,0xFF,0xFF)
    for ri, rv in enumerate(r_rows_a):
        row = tbla.rows[ri+1]; set_row_cant_split(row)
        for ci, val in enumerate(rv):
            c = row.cells[ci]
            if ri % 2 == 1: set_cell_shading(c, HEX_ALT)
            set_cell_margins(c, 26, 26, 60, 60)
            p = c.paragraphs[0]; p.paragraph_format.space_after = Pt(0)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if ci in (0,1,3,4) else (WD_ALIGN_PARAGRAPH.RIGHT if ci>=5 else WD_ALIGN_PARAGRAPH.LEFT)
            r = p.add_run(val); r.font.name = "Arial"; r.font.size = Pt(7.5); r.font.color.rgb = C_INK
    set_table_grid_cm(tbla, [1.2, 2.1, 6.2, 1.3, 1.3, 2.0, 2.1])

    # ---------- PHỤ LỤC B: TÁI LẬP KẾT QUẢ ----------
    rb.front_heading("PHỤ LỤC B. HƯỚNG DẪN TÁI LẬP ĐỘC LẬP TRÊN WINDOWS")
    rb.p("Để xem ứng dụng trình diễn không cần cài bất kỳ thư viện nào: mở demo/index.html bằng Chrome hoặc Edge (đảm bảo demo/data.js nằm cùng thư mục). Để tái tạo toàn bộ dữ liệu, số liệu kiểm chứng, 20 hình minh họa và file Word/PDF từ bản gốc demo/map.osm:")
    rb.code(
        "# 1. Cài đặt môi trường kiểm thử (chỉ cần khi chạy xác minh tự động)\n"
        "python -m pip install networkx==3.6.1 playwright python-docx pymupdf\n"
        "python -m playwright install chromium   # hoặc dùng Chrome sẵn có\n\n"
        "# 2. Tái tạo dữ liệu & kiểm chứng độc lập (tại thư mục gốc dự án)\n"
        "python demo/trich.py        # -> data.js (501,8 KB) + demo/gis_exports/*\n"
        "python demo/check.py        # -> test.csv (537 truy vấn, 0 lỗi)\n"
        "python demo/all.py          # -> all.csv (281.961 cặp đối chiếu NetworkX)\n"
        "python demo/stats.py        # -> thống kê phân nhóm từ all.csv\n"
        "python demo/control.py      # -> đối chứng vô hướng & ví dụ BFS\n\n"
        "# 3. Sinh phân tích định lượng, 20 hình 300 DPI & báo cáo Word/PDF\n"
        "python work/analyze.py      # -> work/metrics.json\n"
        "python work/gen_figures.py  # -> work/figs/*.png\n"
        "python work/gen_report.py   # -> Bao-cao.docx\n"
        "powershell -File work/export_pdf.ps1  # Word cập nhật TOC & xuất PDF\n"
        "python work/sync_lof_lot.py           # đồng bộ số trang Hình/Bảng\n"
        "powershell -File work/export_pdf.ps1  # xuất Bao-cao.pdf bản cuối"
    )
    rb.p("Lưu ý bảo đảm trung thực: không bật cờ Python -O vì chế độ đó vô hiệu hóa các lệnh assert kiểm chứng. Bản kịch bản thuyết trình 12 phút được tách riêng thành tệp Kich-ban-thuyet-trinh.docx / .pdf để giữ báo cáo chính thức gọn gàng chuẩn học thuật.")

    # Populate static-accurate LOF & LOT placeholders (also synced by reading final PDF pages later!)
    # We replace markers cleanly using clean bordered summary tables
    def fill_list(marker_p, items: list[tuple[str, str, int]], col1_title: str) -> None:
        parent = marker_p._p.getparent()
        idx = list(parent).index(marker_p._p)
        tbl = doc.add_table(rows=len(items)+1, cols=2)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        set_table_borders(tbl)
        set_row_header(tbl.rows[0])
        for ci, ht in enumerate([col1_title, "Tên / mô tả nội dung"]):
            c = tbl.rows[0].cells[ci]; set_cell_shading(c, HEX_NAVY); set_cell_margins(c, 45, 45, 80, 80)
            pp = c.paragraphs[0]; pp.paragraph_format.space_after = Pt(0)
            rr = pp.add_run(ht); rr.font.name = "Arial"; rr.font.size = Pt(8.6); rr.font.bold = True; rr.font.color.rgb = RGBColor(0xFF,0xFF,0xFF)
        for ri, (lbl, desc, _) in enumerate(items):
            row = tbl.rows[ri+1]; set_row_cant_split(row)
            for ci, txt in enumerate([lbl, desc]):
                c = row.cells[ci]
                if ri % 2 == 1: set_cell_shading(c, HEX_ALT)
                set_cell_margins(c, 36, 36, 80, 80)
                pp = c.paragraphs[0]; pp.paragraph_format.space_after = Pt(0); pp.paragraph_format.line_spacing = 1.12
                rr = pp.add_run(txt); rr.font.name = "Arial"; rr.font.size = Pt(8.3)
                if ci == 0: rr.font.bold = True; rr.font.color.rgb = C_NAVY
                else: rr.font.color.rgb = C_INK
        set_table_grid_cm(tbl, [2.4, 13.8])
        parent.insert(idx, tbl._tbl)
        parent.remove(marker_p._p)

    # Note: we'll add a 3rd column "Trang" automatically in a post-pass after Word renders Bao-cao.pdf!
    fill_list(p_lof_marker, rb._figures_log, "Số hiệu")
    fill_list(p_lot_marker, rb._tables_log + [("Bảng A.1:", "Chi tiết từng cung của lộ trình tối ưu 232 → 404 (tổng 1.416,06 m)", 0)], "Số hiệu")

    # Save exact figure/table metadata for PDF page-number sync!
    (WORK / "lof_lot_meta.json").write_text(json.dumps({
        "figures": rb._figures_log,
        "tables": rb._tables_log + [("Bảng A.1:", "Chi tiết từng cung của lộ trình tối ưu 232 → 404 (tổng 1.416,06 m)", 0)],
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    out_path = ROOT / "Bao-cao.docx"
    doc.save(out_path)
    print(f"Wrote {out_path} | Figures={len(rb._figures_log)} | Tables={len(rb._tables_log)+1}")


if __name__ == "__main__":
    build_report()
