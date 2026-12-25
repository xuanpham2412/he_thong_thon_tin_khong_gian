"""Sinh tài liệu tách riêng: Kich-ban-thuyet-trinh.docx (kịch bản 12 phút, thao tác trực tiếp, Q&A phản biện).
Tách rời khỏi báo cáo chính thức Bao-cao.docx để đảm bảo tính học thuật chuẩn mực."""
from __future__ import annotations

import json
from pathlib import Path
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
M = json.loads((WORK / "metrics.json").read_text(encoding="utf-8"))

import sys
sys.path.insert(0, str(WORK))
from gen_report import (  # noqa: E402
    C_NAVY, C_TEAL, C_SLATE, C_INK, HEX_NAVY, HEX_ALT, HEX_TEAL, HEX_BORDER,
    set_cell_shading, set_cell_margins, set_table_borders, set_table_grid_cm,
    set_row_cant_split, set_row_header, ReportBuilder,
)


def main() -> None:
    rb = ReportBuilder()
    doc = rb.doc
    sec = doc.sections[0]
    rb.configure_page(sec, add_hf=True, header_text="KỊCH BẢN THUYẾT TRÌNH & PHẢN BIỆN  ·  ĐỀ TÀI TÌM ĐƯỜNG OSM PHỐ CỔ HÀ NỘI")

    p0 = doc.add_paragraph()
    p0.paragraph_format.space_after = Pt(2)
    rk = p0.add_run("TÀI LIỆU HỖ TRỢ TRÌNH BÀY (KHÔNG BẮT BUỘC NỘP KÈM BÁO CÁO CHÍNH)")
    rk.font.name = "Arial"; rk.font.size = Pt(8.5); rk.font.bold = True; rk.font.color.rgb = C_TEAL

    p1 = doc.add_paragraph()
    p1.paragraph_format.space_after = Pt(6)
    rt = p1.add_run("KỊCH BẢN THUYẾT TRÌNH 12 PHÚT & ÔN TẬP PHẢN BIỆN")
    rt.font.name = "Arial"; rt.font.size = Pt(17); rt.font.bold = True; rt.font.color.rgb = C_NAVY
    p1._p.get_or_add_pPr().append(parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="12" w:space="4" w:color="{HEX_TEAL}"/></w:pBdr>'))

    rb.p("Quy định học phần HTTTKG-00 (tr. 3, tr. 5): trình bày cuối kỳ 10–15 phút (kết hợp hỏi đáp), nhóm 1–3 sinh viên. Kịch bản này bám đúng 12 slide tích hợp trong demo/index.html (nút Trình chiếu → F11 toàn màn hình; dùng phím ←/→/Space; Esc thoát về demo và giữ nguyên trạng thái).")

    rb.h2("1. Phân bổ thời gian 12 phút (12 slide tích hợp)")
    t_rows = [
        ["0:00 – 1:30", "Slide 1–2", "Đặt vấn đề bằng Phố Mã Mây (nút 0 → 1 dài 115,60 m). Nêu câu hỏi nghiên cứu và ranh giới dữ liệu."],
        ["1:30 – 3:30", "Slide 3–4", "Bất ngờ lớn: ô tô quay về 1 → 0 dài 864,37 m (36 cung), nhưng xe máy (oneway:motorcycle=no) chỉ 115,60 m!"],
        ["3:30 – 4:45", "Slide 5", "Chứng minh BFS (6 cung, 324,75 m) thua Dijkstra (7 cung, 221,92 m); nêu thống kê toàn mạng 46,54% cặp BFS dài hơn."],
        ["4:45 – 7:00", "Slide 6–8", "So sánh Dijkstra (409 đỉnh), A* Haversine (124 đỉnh, −69,7%) và Bi-Dijkstra (nhanh nhất: 91,3 µs Python vs DJ 115,4 vs A* 188,3)."],
        ["7:00 – 9:30", "Slide 9–11", "Điểm đắt giá GIS: cặp 500 → 127 đổi lộ trình WGS-84 vs Haversine; biển cấm rẽ (+2 km); phố đi bộ cuối tuần T6–CN (+1,3 km)."],
        ["9:30 – 10:30", "Demo trực tiếp", "Về demo tương tác: bật Voronoi vs Mạng (26,89% đổi tâm), bật Tra cứu GIS chỉ bảng cung–nút ±ID, thử chặn 1 đoạn đường."],
        ["10:30 – 12:00", "Slide 12", "Kết luận: biên cắt 150 m mất 13,00% liên thông, giới hạn học thuật (không dùng dẫn đường thật) và mời giảng viên hỏi."],
    ]
    rb.add_table("Kịch bản trình bày 12 phút bám đúng 12 slide trong demo/index.html", ["Mốc thời gian", "Slide / Phần", "Thông điệp chính cần nói"], t_rows, [2.5, 2.5, 11.2], ["C", "C", "L"], 8.5)

    rb.h2("2. Danh sách 10 câu hỏi phản biện & trả lời chuẩn theo giáo trình")
    qa_rows = [
        ["Bản đồ OSM có phải là dữ liệu GIS không?", "HTTTKG-01A tr. 12: bản đồ chỉ là biểu diễn, không phải dữ liệu. Thuật toán chạy trên CSDL số node/way/tag có tô pô, không chạy trên nét vẽ."],
        ["Sao không dùng mặt cầu hoặc Euclid trên (lon, lat)?", "HTTTKG-02A tr. 10: tỷ lệ > 1:1.000.000 phải dùng Ellipsoid. Euclid độ sai 131/20.759 cặp. Haversine lệch WGS-84 tới 0,43% và làm đổi hẳn tuyến 500 → 127. VN-2000 3° HN khớp WGS-84 tới 0,3 mm."],
        ["Hai đường cắt nhau trên màn hình có nối thông không?", "HTTTKG-04B tr. 37: phải phân biệt intersects (giao đồng mức) với crosses (cầu vượt/hầm chui 3-D, 03A tr. 17). Chỉ chia sẻ cùng OSM node ID mới nối thông."],
        ["Bảng cung–nút trong đề tài có đúng giáo trình không?", "Đúng! Tệp demo/gis_exports/node_table.csv lưu ID chuỗi kề có dấu theo đúng HTTTKG-04B tr. 23: dương (+) đi vào nút, âm (−) đi ra khỏi nút."],
        ["Sao không dùng Raster + mã xích Freeman?", "HTTTKG-04A tr. 14, 19–20: nhóm đã thực nghiệm raster hóa 20→10→5→2 m; dung lượng tăng theo bình phương (2 m = 209.174 ô), Rook 4 hướng làm đứt nối 232→404 và không mã hóa được 1 chiều."],
        ["Sao không lưu tất cả tags OSM trong một cột JSON?", "HTTTKG-03B tr. 50–53 (Codd 1970, 1NF): vi phạm tính nguyên tử. Lược đồ chuẩn phải tách WAY_TAG(way_id, tag_key, tag_value); chỉ phi chuẩn hóa ra data.js ở tầng hiển thị."],
        ["Sao A* chốt ít hơn một nửa đỉnh nhưng chạy chậm hơn DJ?", "Trong Python không cache heuristic, mỗi lần đẩy đống A* phải gọi lượng giác sin/cos/asin nên mất 188,3 µs so với DJ 115,4 µs và Bi-Dijkstra 91,3 µs. Số đỉnh chốt ≠ thời gian chạy!"],
        ["Tại sao không dùng Manhattan như nhiều hướng dẫn trên mạng?", "Phản ví dụ 3–4–5: h_Manhattan = 7 > 5 vi phạm admissible. Thực nghiệm ablation trên 1.000 cặp: Manhattan sai 17,2% (có cos φ) đến 20,0% (độ thô)!"],
        ["A* có dừng sớm khi vừa chạm đỉnh đích không?", "Không! Chỉ dừng khi đỉnh đích được LẤY RA khỏi hàng đợi ưu tiên để chốt (chứng minh qua đồ thị S–U–V–T: thấy T = 11 sớm nhưng đường tối ưu dài 6)."],
        ["Nhóm đã xử lý giới hạn cấm rẽ, đa phương tiện chưa?", "Đã tích hợp ngay từ map.osm: oneway:motorcycle=no (161 đoạn 2 chiều cho xe máy), 39 way cấm giờ phố đi bộ T6–CN và 28 quan hệ cấm rẽ (edge-based Dijkstra). Chưa có giao thông trực tiếp."],
    ]
    rb.add_table("Bộ câu hỏi phản biện sát giáo trình (kèm dẫn chứng trang PDF)", ["Câu hỏi giảng viên có thể hỏi", "Gợi ý trả lời chính xác & súc tích"], qa_rows, [5.4, 10.8], ["L", "L"], 7.9)

    rb.h2("3. Checklist kiểm tra trước giờ báo cáo (5 phút)")
    rb.bullet("Kiểm tra ngoại tuyến: ", "Tắt Wi-Fi, mở demo/index.html bằng Chrome/Edge (bấm Ctrl+F5 nếu từng mở bản cũ). Đảm bảo data.js nằm cùng thư mục.")
    rb.bullet("Kiểm tra 4 tình huống then chốt: ", "01 (232→404: 1.416,06 m), 04 (1→0: ô tô 864,37 vs xe máy 115,60 m), 07 (8→430: BFS 324,75 vs DJ 221,92 m), 08 (500→127: Haversine vs WGS-84).")
    rb.bullet("Mở sẵn dự phòng: ", "Mở tab thứ hai chứa Bao-cao.pdf tại Chương 5–6 để chiếu ngay nếu máy phòng học bị sự cố trình duyệt.")
    rb.bullet("Chú ý khi trả lời về nguồn: ", "Ghi công rõ © OpenStreetMap contributors, giấy phép ODbL 1.0, và khẳng định đây là bản trích phục vụ học tập — không dùng để dẫn đường thực tế.")

    out = ROOT / "Kich-ban-thuyet-trinh.docx"
    doc.save(out)
    print("Wrote", out)


if __name__ == "__main__":
    main()
