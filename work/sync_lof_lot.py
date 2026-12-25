"""Quét Bao-cao.pdf để tìm chính xác số trang in của từng Hình/Bảng, sau đó cập nhật cột 'Trang'
vào 2 bảng Danh mục hình ảnh & Danh mục bảng biểu trong Bao-cao.docx."""
from __future__ import annotations

import json
import re
from pathlib import Path
import pymupdf
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
import sys
sys.path.insert(0, str(WORK))
from gen_report import (  # noqa: E402
    C_NAVY, C_INK, HEX_NAVY, HEX_ALT, set_cell_shading, set_cell_margins, set_table_grid_cm, set_table_borders, set_row_cant_split, set_row_header,
)


def find_pages(pdf_path: Path, labels: list[str]) -> dict[str, str]:
    doc = pymupdf.open(pdf_path)
    # Find the Arabic page number offset: look for "CHƯƠNG 1" -> printed page 1
    body_start_idx = None
    for idx, pg in enumerate(doc):
        txt = pg.get_text("text")
        if "TỔNG QUAN ĐỀ TÀI VÀ PHƯƠNG PHÁP NGHIÊN CỨU" in txt and "CHƯƠNG 1" in txt.upper():
            body_start_idx = idx
            break
    if body_start_idx is None:
        raise RuntimeError("Không tìm thấy trang bắt đầu CHƯƠNG 1 trong PDF!")
    out: dict[str, str] = {}
    for lbl in labels:
        # Match actual caption (skip front-matter tables before body_start_idx!)
        pat = re.escape(lbl)
        found = "—"
        for idx in range(body_start_idx, len(doc)):
            txt = doc[idx].get_text("text")
            if re.search(pat, txt):
                found = str(idx - body_start_idx + 1)
                break
        out[lbl] = found
    return out


def rebuild_3col_list(doc: Document, old_tbl, items: list[tuple[str, str, int]], col1_title: str, pmap: dict[str, str]) -> None:
    parent = old_tbl._tbl.getparent()
    idx = list(parent).index(old_tbl._tbl)
    tbl = doc.add_table(rows=len(items) + 1, cols=3)
    set_table_borders(tbl)
    set_row_header(tbl.rows[0])
    hdrs = [col1_title, "Tên / mô tả nội dung", "Trang"]
    for ci, ht in enumerate(hdrs):
        c = tbl.rows[0].cells[ci]
        set_cell_shading(c, HEX_NAVY)
        set_cell_margins(c, 42, 42, 75, 75)
        p = c.paragraphs[0]; p.paragraph_format.space_after = Pt(0)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if ci == 2 else WD_ALIGN_PARAGRAPH.LEFT
        r = p.add_run(ht); r.font.name = "Arial"; r.font.size = Pt(8.5); r.font.bold = True; r.font.color.rgb = RGBColor(0xFF,0xFF,0xFF)
    for ri, (lbl, desc, _) in enumerate(items):
        row = tbl.rows[ri + 1]; set_row_cant_split(row)
        vals = [lbl, desc, pmap.get(lbl, "—")]
        for ci, txt in enumerate(vals):
            c = row.cells[ci]
            if ri % 2 == 1: set_cell_shading(c, HEX_ALT)
            set_cell_margins(c, 32, 32, 75, 75)
            p = c.paragraphs[0]; p.paragraph_format.space_after = Pt(0); p.paragraph_format.line_spacing = 1.12
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if ci == 2 else WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(txt); r.font.name = "Arial"; r.font.size = Pt(8.1)
            if ci in (0, 2): r.font.bold = True; r.font.color.rgb = C_NAVY
            else: r.font.color.rgb = C_INK
    set_table_grid_cm(tbl, [2.3, 12.5, 1.4])
    parent.insert(idx, tbl._tbl)
    parent.remove(old_tbl._tbl)


def main() -> None:
    meta = json.loads((WORK / "lof_lot_meta.json").read_text(encoding="utf-8"))
    pdf = ROOT / "Bao-cao.pdf"
    docx_p = ROOT / "Bao-cao.docx"
    fig_lbls = [x[0] for x in meta["figures"]]
    tbl_lbls = [x[0] for x in meta["tables"]]
    pmap = find_pages(pdf, fig_lbls + tbl_lbls)
    # Dynamically find exact Roman page numbers for front-matter tables (Bảng 1:, Bảng 2:)
    def to_roman(num: int) -> str:
        vals = [(10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")]
        res = []
        for v, s in vals:
            while num >= v:
                res.append(s); num -= v
        return "".join(res)

    doc_pdf = pymupdf.open(pdf)
    tom_tat_idx = next(i for i in range(min(10, len(doc_pdf))) if "TÓM TẮT" in doc_pdf[i].get_text("text"))
    for lbl in ("Bảng 1:", "Bảng 2:"):
        if lbl in tbl_lbls:
            for i in range(tom_tat_idx, len(doc_pdf)):
                t = doc_pdf[i].get_text("text")
                if lbl in t and "DANH MỤC BẢNG" not in t:
                    pmap[lbl] = to_roman(i - tom_tat_idx + 1)
                    break

    d = Document(docx_p)
    # Find the two 2-column list tables whose cell (0,0) == "Số hiệu"
    targets = []
    for t in d.tables:
        if len(t.columns) == 2 and t.cell(0, 0).text.strip() == "Số hiệu":
            targets.append(t)
    assert len(targets) == 2, f"Expected 2 LOF/LOT tables, found {len(targets)}"
    rebuild_3col_list(d, targets[0], meta["figures"], "Hình", pmap)
    rebuild_3col_list(d, targets[1], meta["tables"], "Bảng", pmap)
    d.save(docx_p)
    print("Synced exact PDF page numbers into LOF & LOT:", pmap)


if __name__ == "__main__":
    main()
