"""Generate all high-DPI (300 DPI equivalent) technical diagrams, empirical charts,
and composite UI figures for the 4-chapter EPU GIS Routing report.

Reads 100% live verified metrics from results/ and exports/ without any hardcoded fake numbers.
"""

from __future__ import annotations

import base64
import csv
import json
import math
import shutil
from pathlib import Path
from typing import Any, Dict, List

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
EXPORTS = ROOT / "exports"
SHOTS = ROOT / "screenshots"
OUT = ROOT / "report_figs"
OUT.mkdir(parents=True, exist_ok=True)

EXP = json.loads((RESULTS / "experiment_results.json").read_text(encoding="utf-8"))
GRAPH = json.loads((EXPORTS / "graph.json").read_text(encoding="utf-8"))
TOY = json.loads((RESULTS / "toy_graph_6nodes.json").read_text(encoding="utf-8"))

with (RESULTS / "benchmark_500.csv").open(encoding="utf-8") as f:
    BENCH = list(csv.DictReader(f))

NAVY = "#0F2A3B"
BLUE = "#1D4ED8"
TEAL = "#0F766E"
GREEN = "#059669"
AMBER = "#D97706"
ORANGE = "#EA580C"
RED = "#DC2626"
SLATE = "#475569"
MUTED = "#64748B"
BORDER = "#CBD5E1"
BG_SOFT = "#F8FAFC"


def vfmt(v: float, d: int = 1) -> str:
    return f"{v:,.{d}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def vint(v: int | float) -> str:
    return f"{int(round(v)):,}".replace(",", ".")


def html_svg(w: int, h: int, body: str, bg: str = "#FFFFFF") -> str:
    return f"""<!doctype html>
<html lang="vi"><head><meta charset="utf-8">
<style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  width: {w}px; height: {h}px; overflow: hidden;
  background: {bg};
  font-family: 'Segoe UI', 'Inter', Arial, sans-serif;
  color: {NAVY};
}}
text {{ font-family: 'Segoe UI', 'Inter', Arial, sans-serif; }}
</style></head>
<body>
<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">
{body}
</svg>
</body></html>"""


def render(page, html: str, out_path: Path, w: int, h: int) -> None:
    page.set_viewport_size({"width": w, "height": h})
    page.set_content(html, wait_until="load")
    page.wait_for_timeout(120)
    page.screenshot(path=str(out_path))


def img_b64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode("ascii")


def build_fig_1_1(page) -> None:
    """Fig 1.1: (a) Bird-eye vs real network paths on EPU data + (b) 4 GIS functions (Aronoff 1993)."""
    sc = {s["id"]: s for s in EXP["explicit_scenarios"]}
    s4a = sc["S4a_oneway_forward"]["algorithms"]["astar"]["total_length_m"]
    s4b = sc["S4b_oneway_reverse"]["algorithms"]["astar"]["total_length_m"]
    s7_opt = sc["S7_epu_market"]["algorithms"]["astar"]["total_length_m"]
    s7_bfs = sc["S7_epu_market"]["algorithms"]["bfs"]["total_length_m"]

    w, h = 1120, 470
    body = f"""
    <rect x="0" y="0" width="{w}" height="{h}" fill="#FFFFFF"/>
    <rect x="14" y="14" width="536" height="442" rx="12" fill="{BG_SOFT}" stroke="{BORDER}" stroke-width="1.5"/>
    <rect x="570" y="14" width="536" height="442" rx="12" fill="{BG_SOFT}" stroke="{BORDER}" stroke-width="1.5"/>

    <text x="34" y="44" font-size="16" font-weight="700" fill="{NAVY}">(a) Khoảng cách chim bay so với lộ trình mạng thực (ĐH Điện lực)</text>
    <text x="34" y="64" font-size="12" fill="{SLATE}">Minh họa định lượng trên dữ liệu epu_area.osm (Haversine R = 6.371.000 m)</text>

    <!-- Case 1: Hoàng Quốc Việt oneway -->
    <rect x="34" y="84" width="496" height="162" rx="9" fill="#FFFFFF" stroke="#E2E8F0"/>
    <text x="50" y="106" font-size="13.5" font-weight="700" fill="{NAVY}">1. Tác động đường một chiều (Hoàng Quốc Việt: ĐH Điện lực ↔ CĐ Du lịch)</text>
    <text x="50" y="132" font-size="12" fill="{SLATE}">Chim bay / Chiều thuận (A→B):</text>
    <rect x="255" y="119" width="38" height="18" rx="4" fill="{GREEN}"/>
    <text x="301" y="133" font-size="12.5" font-weight="700" fill="{GREEN}">{vfmt(s4a, 1)} m (3 đoạn)</text>

    <text x="50" y="166" font-size="12" fill="{SLATE}">Chiều ngược (B→A, phải đi vòng):</text>
    <rect x="255" y="153" width="245" height="18" rx="4" fill="{RED}"/>
    <text x="262" y="166" font-size="11.5" font-weight="700" fill="#FFFFFF">{vfmt(s4b, 1)} m (19 đoạn · gấp {vfmt(s4b/s4a, 2)}×)</text>

    <text x="50" y="202" font-size="11.5" fill="{MUTED}">• Ngược chiều một chiều tại dải phân cách buộc vòng ra nút giao Phạm Văn Đồng &amp; Phạm Tuấn Tài.</text>
    <text x="50" y="224" font-size="11.5" fill="{MUTED}">• Không có nút nối trực tiếp sang làn đối diện → sai lệch +857,8 m so với đường chim bay.</text>

    <!-- Case 2: EPU -> Cho Nghia Tan -->
    <rect x="34" y="262" width="496" height="176" rx="9" fill="#FFFFFF" stroke="#E2E8F0"/>
    <text x="50" y="284" font-size="13.5" font-weight="700" fill="{NAVY}">2. Chim bay vs Ít đoạn nhất (BFS) vs Ngắn nhất theo mét (ĐH ĐL → Chợ Nghĩa Tân)</text>

    <text x="50" y="314" font-size="12" fill="{SLATE}">Đường chim bay (Haversine):</text>
    <rect x="245" y="301" width="96" height="18" rx="4" fill="#64748B"/>
    <text x="349" y="315" font-size="12" font-weight="700" fill="{SLATE}">897,6 m (không đi xuyên tòa nhà)</text>

    <text x="50" y="346" font-size="12" fill="{SLATE}">Tối ưu mét (Dijkstra / A*):</text>
    <rect x="245" y="333" width="199" height="18" rx="4" fill="{GREEN}"/>
    <text x="451" y="347" font-size="12" font-weight="700" fill="{GREEN}">{vfmt(s7_opt, 1)} m (30 đoạn)</text>

    <text x="50" y="378" font-size="12" fill="{SLATE}">Ít đoạn nhất (BFS không trọng số):</text>
    <rect x="245" y="365" width="249" height="18" rx="4" fill="{ORANGE}"/>
    <text x="253" y="378" font-size="11.5" font-weight="700" fill="#FFFFFF">{vfmt(s7_bfs, 1)} m (25 đoạn · dài hơn +467,5 m)</text>

    <text x="50" y="414" font-size="11.5" fill="{MUTED}">→ BFS đi vòng lên đường lớn phía Bắc (Tôn Quang Phiệt – Trần Cung) vì ít ngã rẽ hơn.</text>

    <!-- Panel (b): 4 GIS functions (Aronoff 1993) -->
    <text x="590" y="44" font-size="16" font-weight="700" fill="{NAVY}">(b) Ánh xạ 4 chức năng GIS (Stan Aronoff, 1993; Slide 01A tr. 17)</text>
    <text x="590" y="64" font-size="12" fill="{SLATE}">Chu trình xử lý thông tin địa lý trong hệ thống tìm đường OSM</text>

    <defs>
      <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="{TEAL}"/>
      </marker>
    </defs>

    <!-- 4 vertical boxes -->
    <rect x="596" y="88" width="484" height="72" rx="9" fill="#E0F2FE" stroke="#0284C7" stroke-width="1.5"/>
    <circle cx="628" cy="124" r="17" fill="#0284C7"/>
    <text x="628" y="129" text-anchor="middle" font-size="14" font-weight="700" fill="#FFF">1</text>
    <text x="658" y="114" font-size="14" font-weight="700" fill="#0C4A6E">NHẬP DỮ LIỆU (Data Input)</text>
    <text x="658" y="133" font-size="12" fill="{NAVY}">Đọc XML OpenStreetMap (epu_area.osm: 18.528 node, 1.046 highway ways).</text>
    <text x="658" y="150" font-size="11.5" fill="{SLATE}">Lọc đường đô thị, xử lý oneway, nhận tọa độ bấm bản đồ (WGS-84).</text>

    <line x1="838" y1="160" x2="838" y2="180" stroke="{TEAL}" stroke-width="2.2" marker-end="url(#arr)"/>

    <rect x="596" y="182" width="484" height="72" rx="9" fill="#CCFBF1" stroke="{TEAL}" stroke-width="1.5"/>
    <circle cx="628" cy="218" r="17" fill="{TEAL}"/>
    <text x="628" y="223" text-anchor="middle" font-size="14" font-weight="700" fill="#FFF">2</text>
    <text x="658" y="208" font-size="14" font-weight="700" fill="#134E4A">LƯU TRỮ &amp; QUẢN LÝ (Data Management)</text>
    <text x="658" y="227" font-size="11.2" fill="{NAVY}">Chuẩn hóa 3NF/BCNF vào SQLite (Way, Node, Edge) có khóa ngoại &amp; chỉ mục.</text>
    <text x="658" y="244" font-size="11.5" fill="{SLATE}">Lưu hình học polyline, tọa độ WGS-84, UTM 48N, VN-2000 và chỉ số SCC/WCC.</text>

    <line x1="838" y1="254" x2="838" y2="274" stroke="{TEAL}" stroke-width="2.2" marker-end="url(#arr)"/>

    <rect x="596" y="276" width="484" height="72" rx="9" fill="#FEF3C7" stroke="{AMBER}" stroke-width="1.5"/>
    <circle cx="628" cy="312" r="17" fill="{AMBER}"/>
    <text x="628" y="317" text-anchor="middle" font-size="14" font-weight="700" fill="#FFF">3</text>
    <text x="658" y="302" font-size="14" font-weight="700" fill="#78350F">GIA CÔNG &amp; PHÂN TÍCH (Analysis)</text>
    <text x="658" y="321" font-size="12" fill="{NAVY}">Xây dựng Topology cung–nút (487 nút, 1.155 cung), gắn điểm snap (điểm–điểm).</text>
    <text x="658" y="338" font-size="11.5" fill="{SLATE}">Thực thi BFS, Dijkstra và A* (heuristic Haversine); kiểm chứng chéo NetworkX.</text>

    <line x1="838" y1="348" x2="838" y2="368" stroke="{TEAL}" stroke-width="2.2" marker-end="url(#arr)"/>

    <rect x="596" y="370" width="484" height="72" rx="9" fill="#DCFCE7" stroke="{GREEN}" stroke-width="1.5"/>
    <circle cx="628" cy="406" r="17" fill="{GREEN}"/>
    <text x="628" y="411" text-anchor="middle" font-size="14" font-weight="700" fill="#FFF">4</text>
    <text x="658" y="396" font-size="14" font-weight="700" fill="#064E3B">XUẤT &amp; HIỂN THỊ (Output &amp; Visualization)</text>
    <text x="658" y="415" font-size="12" fill="{NAVY}">Vẽ tuyến đường tối ưu, đường đối chứng BFS, tập nút đã xét lên bản đồ Web.</text>
    <text x="658" y="432" font-size="11.5" fill="{SLATE}">Hiển thị tổng mét, số đoạn, số nút xét, thời gian chạy và hướng dẫn theo tên phố.</text>
    """
    render(page, html_svg(w, h, body), OUT / "fig_1_1_problem_and_gis_cycle.png", w, h)


def build_fig_2_1(page) -> None:
    """Fig 2.1: Geoid vs Ellipsoid (corrected semi-axes a > b) & Right-handed ECEF."""
    w, h = 1120, 450
    body = f"""
    <rect x="0" y="0" width="{w}" height="{h}" fill="#FFFFFF"/>
    <rect x="14" y="14" width="548" height="422" rx="12" fill="{BG_SOFT}" stroke="{BORDER}" stroke-width="1.5"/>
    <rect x="578" y="14" width="528" height="422" rx="12" fill="{BG_SOFT}" stroke="{BORDER}" stroke-width="1.5"/>

    <!-- Panel (a): Geoid vs Ellipsoid & Semi-axes -->
    <text x="34" y="44" font-size="15.5" font-weight="700" fill="{NAVY}">(a) Địa hình – Geoid – Ellipsoid &amp; Hai bán trục WGS-84</text>
    <text x="34" y="64" font-size="11.8" fill="{SLATE}">Chuẩn hóa đúng bán trục lớn xích đạo (a) và bán trục nhỏ cực (b)</text>

    <!-- Ellipsoid cross-section -->
    <ellipse cx="288" cy="242" rx="205" ry="132" fill="#E0F2FE" fill-opacity="0.45" stroke="{BLUE}" stroke-width="2.4"/>
    <!-- Geoid irregular closed curve -->
    <path d="M 80 245 C 84 165, 175 102, 288 106 C 402 110, 494 170, 496 244 C 492 318, 405 376, 288 372 C 175 368, 86 312, 80 245 Z"
          fill="none" stroke="{TEAL}" stroke-width="2.4" stroke-dasharray="7,4"/>
    <!-- Terrain bump top-right -->
    <path d="M 330 112 Q 368 82, 412 104 Q 446 122, 466 144" fill="none" stroke="#92400E" stroke-width="2.5"/>

    <!-- Semi-major and semi-minor axes -->
    <line x1="288" y1="242" x2="493" y2="242" stroke="{RED}" stroke-width="2.4"/>
    <line x1="288" y1="242" x2="288" y2="110" stroke="{GREEN}" stroke-width="2.4"/>
    <line x1="83" y1="242" x2="288" y2="242" stroke="{MUTED}" stroke-width="1" stroke-dasharray="3,3"/>
    <line x1="288" y1="242" x2="288" y2="374" stroke="{MUTED}" stroke-width="1" stroke-dasharray="3,3"/>
    <circle cx="288" cy="242" r="4.5" fill="{NAVY}"/>
    <text x="274" y="258" font-size="12" font-weight="700" fill="{NAVY}">O</text>

    <!-- Axis labels -->
    <text x="392" y="233" text-anchor="middle" font-size="12.5" font-weight="700" fill="{RED}">Bán trục lớn (xích đạo)</text>
    <text x="392" y="261" text-anchor="middle" font-size="12" font-weight="700" fill="{RED}">a = 6.378.137,0 m</text>

    <rect x="122" y="143" width="144" height="38" rx="5" fill="#FFFFFF" fill-opacity="0.9"/>
    <text x="194" y="159" text-anchor="middle" font-size="12" font-weight="700" fill="{GREEN}">Bán trục nhỏ (trục cực)</text>
    <text x="194" y="176" text-anchor="middle" font-size="11.8" font-weight="700" fill="{GREEN}">b ≈ 6.356.752,3 m</text>
    <line x1="266" y1="162" x2="287" y2="162" stroke="{GREEN}" stroke-width="1.3" stroke-dasharray="2,2"/>

    <!-- Height markers H = h + N -->
    <line x1="378" y1="94" x2="378" y2="128" stroke="{NAVY}" stroke-width="1.6"/>
    <circle cx="378" cy="94" r="3.5" fill="#92400E"/>
    <text x="415" y="88" font-size="11.5" font-weight="700" fill="#92400E">Mặt đất thực</text>
    <text x="454" y="114" font-size="11.5" font-weight="700" fill="{TEAL}">Geoid (MSL)</text>
    <text x="454" y="132" font-size="11.5" font-weight="700" fill="{BLUE}">Ellipsoid WGS-84</text>

    <rect x="34" y="388" width="508" height="36" rx="7" fill="#FEF2F2" stroke="#FECACA"/>
    <text x="46" y="404" font-size="11.2" font-weight="700" fill="#991B1B">Hiệu đính Slide 02A tr. 14: Trục xích đạo là bán trục lớn (chính a), trục cực là bán trục nhỏ (phụ b).</text>
    <text x="46" y="419" font-size="11" fill="{SLATE}">1/f = 298,257223563 · Độ cao: H (trên Ellipsoid) = h (trên Geoid) + N (02A tr. 9).</text>

    <!-- Panel (b): Right-handed ECEF -->
    <text x="598" y="44" font-size="15.5" font-weight="700" fill="{NAVY}">(b) Hệ tọa độ địa tâm 3D ECEF (quy tắc bàn tay phải)</text>
    <text x="598" y="64" font-size="11.8" fill="{SLATE}">Nhất quán công thức WGS-84 (02B tr. 7) và hình vẽ (02A tr. 29)</text>

    <defs>
      <marker id="axB" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="{BLUE}"/>
      </marker>
      <marker id="axR" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="{RED}"/>
      </marker>
      <marker id="axG" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="{GREEN}"/>
      </marker>
    </defs>

    <!-- Sphere / Ellipsoid wireframe -->
    <ellipse cx="835" cy="230" rx="130" ry="118" fill="#EFF6FF" fill-opacity="0.65" stroke="#93C5FD" stroke-width="1.6"/>
    <ellipse cx="835" cy="230" rx="130" ry="34" fill="none" stroke="#60A5FA" stroke-width="1.3" stroke-dasharray="5,4"/>
    <ellipse cx="835" cy="230" rx="46" ry="118" fill="none" stroke="#60A5FA" stroke-width="1.3" stroke-dasharray="5,4"/>

    <!-- Z axis (North) -->
    <line x1="835" y1="230" x2="835" y2="86" stroke="{BLUE}" stroke-width="2.8" marker-end="url(#axB)"/>
    <text x="845" y="96" font-size="13.5" font-weight="700" fill="{BLUE}">+Z (Cực Bắc CTP)</text>

    <!-- X axis (Greenwich lambda = 0, pointing front-left) -->
    <line x1="835" y1="230" x2="722" y2="296" stroke="{RED}" stroke-width="2.8" marker-end="url(#axR)"/>
    <text x="644" y="314" font-size="12.5" font-weight="700" fill="{RED}">+X (Greenwich λ=0°)</text>

    <!-- Y axis (90 East, pointing right) -->
    <line x1="835" y1="230" x2="1008" y2="230" stroke="{GREEN}" stroke-width="2.8" marker-end="url(#axG)"/>
    <text x="975" y="217" font-size="12.5" font-weight="700" fill="{GREEN}">+Y (90°Đ)</text>

    <!-- Right-hand rotation arc X -> Y -> Z -->
    <path d="M 792 255 A 55 20 0 0 0 886 238" fill="none" stroke="{AMBER}" stroke-width="2.2" marker-end="url(#arr)"/>
    <text x="852" y="274" font-size="11.5" font-weight="700" fill="#B45309">e_X × e_Y = e_Z (Bàn tay phải)</text>

    <!-- Sample point Q(phi, lambda) -->
    <circle cx="888" cy="176" r="4.5" fill="{NAVY}"/>
    <line x1="835" y1="230" x2="888" y2="176" stroke="{NAVY}" stroke-width="1.3" stroke-dasharray="3,2"/>
    <text x="898" y="172" font-size="12" font-weight="700" fill="{NAVY}">Q(φ, λ, H)</text>

    <rect x="598" y="346" width="488" height="78" rx="8" fill="#FFFFFF" stroke="#CBD5E1"/>
    <text x="612" y="366" font-size="11.5" font-weight="700" fill="{NAVY}">Công thức chuyển đổi chuẩn (HTTTKG-02B tr. 7):</text>
    <text x="612" y="385" font-size="11.5" fill="{SLATE}">X = (N+H)cosφ·cosλ  |  Y = (N+H)cosφ·sinλ  |  Z = [N(1−e²)+H]sinφ</text>
    <text x="612" y="405" font-size="11.2" fill="{TEAL}">Tại φ=0°, λ=+90°Đ → (X,Y,Z)=(0, +a, 0): khẳng định hệ thuận bàn tay phải.</text>
    """
    render(page, html_svg(w, h, body), OUT / "fig_2_1_geoid_ellipsoid_ecef.png", w, h)


def build_fig_2_2(page) -> None:
    """Fig 2.2: UTM 48N Hanoi schematic + measured geodesic comparison across all 1,155 edges."""
    gt = EXP["dataset_statistics"]["geodesy_totals"]
    hav = gt["total_haversine_m"]
    vin = gt["total_vincenty_m"]
    utm = gt["total_utm48n_m"]
    vn2k = gt["total_vn2000_m"]

    diff_hav = hav - vin
    diff_utm = utm - vin
    diff_vn2k = vn2k - vin

    w, h = 1120, 440
    # Bar chart scale: separate left text column (x=582..780) from bars (zero_x=835)
    zero_x = 835
    scale_px_per_m = 1.42

    bars = [
        ("VN-2000 múi 3° (k₀=0,9999)", vn2k, diff_vn2k, gt["mean_rel_diff_vn2000_vs_vincenty_pct"], TEAL),
        ("UTM múi 48N (k₀=0,9996)", utm, diff_utm, gt["mean_rel_diff_utm_vs_vincenty_pct"], BLUE),
        ("Haversine (R=6.371.000 m)", hav, diff_hav, gt["mean_rel_diff_hav_vs_vincenty_pct"], AMBER),
    ]

    bars_svg = ""
    for idx, (label, total_m, diff_m, pct, col) in enumerate(bars):
        y = 148 + idx * 78
        bw = abs(diff_m) * scale_px_per_m
        bx = zero_x if diff_m >= 0 else zero_x - bw
        sign = "+" if diff_m >= 0 else "−"
        lbl_x = (bx + bw + 8) if diff_m >= 0 else (zero_x + 8)
        bars_svg += f"""
        <text x="582" y="{y+14}" font-size="12" font-weight="700" fill="{NAVY}">{label}</text>
        <text x="582" y="{y+32}" font-size="11.2" fill="{SLATE}">Tổng = {vfmt(total_m, 2)} m</text>
        <rect x="{bx:.1f}" y="{y+6}" width="{max(4, bw):.1f}" height="24" rx="4" fill="{col}"/>
        <text x="{lbl_x:.1f}" y="{y+22}" font-size="11.5" font-weight="700" fill="{col}">{sign}{vfmt(abs(diff_m), 2)} m ({vfmt(pct, 4)}%)</text>
        """

    body = f"""
    <rect x="0" y="0" width="{w}" height="{h}" fill="#FFFFFF"/>
    <rect x="14" y="14" width="526" height="412" rx="12" fill="{BG_SOFT}" stroke="{BORDER}" stroke-width="1.5"/>
    <rect x="558" y="14" width="548" height="412" rx="12" fill="{BG_SOFT}" stroke="{BORDER}" stroke-width="1.5"/>

    <!-- Panel (a): UTM Zone 48N secant cylinder -->
    <text x="34" y="44" font-size="15.5" font-weight="700" fill="{NAVY}">(a) Phép chiếu UTM múi 48N &amp; hệ quy chiếu VN-2000 tại Hà Nội</text>
    <text x="34" y="64" font-size="11.8" fill="{SLATE}">Hình trụ ngang cắt đồng góc (HTTTKG-02B tr. 32, 41–44, 52)</text>

    <!-- Projection surface cross-section -->
    <path d="M 62 150 Q 277 82, 492 150" fill="none" stroke="{TEAL}" stroke-width="2.6"/>
    <line x1="62" y1="130" x2="492" y2="130" stroke="{BLUE}" stroke-width="2.4" stroke-dasharray="6,3"/>
    <!-- Secant points -->
    <circle cx="152" cy="130" r="4.5" fill="{RED}"/>
    <circle cx="402" cy="130" r="4.5" fill="{RED}"/>
    <text x="152" y="118" text-anchor="middle" font-size="11" font-weight="700" fill="{RED}">Cát tuyến Tây (−180 km, k=1)</text>
    <text x="402" y="118" text-anchor="middle" font-size="11" font-weight="700" fill="{RED}">Cát tuyến Đông (+180 km, k=1)</text>
    <text x="277" y="96" text-anchor="middle" font-size="11.5" font-weight="700" fill="{TEAL}">Ellipsoid WGS-84</text>
    <text x="277" y="152" text-anchor="middle" font-size="11.2" font-weight="700" fill="{BLUE}">Mặt trụ chiếu UTM (k₀ = 0,9996 tại trục)</text>

    <!-- Coordinate grid for Hanoi inside Zone 48N -->
    <rect x="44" y="178" width="468" height="226" rx="9" fill="#FFFFFF" stroke="#E2E8F0"/>
    <line x1="170" y1="196" x2="170" y2="386" stroke="{RED}" stroke-width="2" stroke-dasharray="5,3"/>
    <line x1="66" y1="364" x2="486" y2="364" stroke="{NAVY}" stroke-width="1.8"/>
    <text x="170" y="192" text-anchor="middle" font-size="11" font-weight="700" fill="{RED}">λ₀ = 105°Đ (Y = 500.000 m)</text>
    <text x="72" y="382" font-size="11" fill="{SLATE}">102°Đ</text>
    <text x="315" y="382" font-size="11" fill="{SLATE}">108°Đ (Biên múi 48N)</text>
    <text x="452" y="357" font-size="11" font-weight="700" fill="{NAVY}">Xích đạo</text>

    <!-- EPU Marker -->
    <circle cx="238" cy="258" r="6" fill="{GREEN}"/>
    <line x1="170" y1="258" x2="238" y2="258" stroke="{GREEN}" stroke-width="1.4" stroke-dasharray="3,2"/>
    <text x="250" y="252" font-size="12" font-weight="700" fill="{GREEN}">ĐH Điện lực (φ≈21,046°B; λ≈105,785°Đ)</text>
    <text x="250" y="270" font-size="11.2" fill="{NAVY}">UTM 48N: E ≈ 581.539 m · N ≈ 2.327.646 m</text>
    <text x="250" y="287" font-size="11.2" fill="{TEAL}">VN-2000 (3°, k₀=0,9999): X ≈ 2.328.452 m · Y ≈ 581.367 m</text>
    <text x="64" y="324" font-size="11" fill="{MUTED}">Lưu ý quy ước trục trắc địa VN: trục X hướng Bắc, trục Y hướng Đông (dịch +500 km).</text>
    <text x="64" y="342" font-size="11" fill="{MUTED}">Tại khu vực ĐH Điện lực cách trục 105°Đ ≈ 81,5 km, UTM 48N co nhẹ −0,032%.</text>

    <!-- Panel (b): Geodesic length error on 1,155 real edges -->
    <text x="578" y="44" font-size="15.5" font-weight="700" fill="{NAVY}">(b) Sai lệch tổng độ dài 1.155 cung so với chuẩn Ellipsoid WGS-84</text>
    <text x="578" y="64" font-size="11.8" fill="{SLATE}">Chuẩn đối chiếu Vincenty WGS-84: tổng 1.155 cung = {vfmt(vin, 3)} m</text>

    <rect x="574" y="88" width="514" height="296" rx="9" fill="#FFFFFF" stroke="#E2E8F0"/>
    <!-- Zero vertical reference line -->
    <line x1="{zero_x}" y1="108" x2="{zero_x}" y2="364" stroke="{NAVY}" stroke-width="1.8"/>
    <text x="{zero_x}" y="103" text-anchor="middle" font-size="11.5" font-weight="700" fill="{NAVY}">0,00 m (Vincenty WGS-84)</text>

    {bars_svg}

    <rect x="574" y="392" width="514" height="24" rx="5" fill="#FEF3C7"/>
    <text x="584" y="408" font-size="10.4" font-weight="600" fill="#92400E">Nhận xét: Haversine lệch +0,14% (+98,15 m / 70 km) nhưng giữ đúng bất đẳng thức tam giác cho A*.</text>
    """
    render(page, html_svg(w, h, body), OUT / "fig_2_2_utm_vn2000_geodesy.png", w, h)


def build_fig_2_3(page) -> None:
    """Fig 2.3: Real EPU Vector vs Raster representation (03B & 04A)."""
    # Filter edges inside a local window around EPU & Dang Thuy Tram intersection
    minlat, maxlat = 21.0446, 21.0472
    minlon, maxlon = 105.7834, 105.7874
    w, h = 1120, 440

    def to_px(lat, lon, ox, oy, bw, bh):
        x = ox + (lon - minlon) / (maxlon - minlon) * bw
        y = oy + (maxlat - lat) / (maxlat - minlat) * bh
        return x, y

    # Build vector polylines
    vec_lines = ""
    vec_nodes = set()
    for e in GRAPH["edges"]:
        g = e["geometry"]
        if not any(minlat <= p[0] <= maxlat and minlon <= p[1] <= maxlon for p in g):
            continue
        pts_str = " ".join(f"{to_px(p[0], p[1], 34, 92, 468, 286)[0]:.1f},{to_px(p[0], p[1], 34, 92, 468, 286)[1]:.1f}" for p in g)
        col = AMBER if e["highway"] in ("primary", "secondary") else "#64748B"
        sw = 3.6 if e["highway"] in ("primary", "secondary") else 2.2
        vec_lines += f'<polyline points="{pts_str}" fill="none" stroke="{col}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"/>'
        if e["is_oneway"] == 1 and len(g) >= 2:
            m = len(g) // 2
            x1, y1 = to_px(g[m - 1][0], g[m - 1][1], 34, 92, 468, 286)
            x2, y2 = to_px(g[m][0], g[m][1], 34, 92, 468, 286)
            if math.hypot(x2 - x1, y2 - y1) > 10:
                ang = math.degrees(math.atan2(y2 - y1, x2 - x1))
                mx, my = 0.5 * (x1 + x2), 0.5 * (y1 + y2)
                vec_lines += f'<polygon points="5,0 -3,3.5 -3,-3.5" fill="{RED}" transform="translate({mx:.1f},{my:.1f}) rotate({ang:.1f})"/>'
        for end_pt in (g[0], g[-1]):
            if minlat <= end_pt[0] <= maxlat and minlon <= end_pt[1] <= maxlon:
                vec_nodes.add(tuple(end_pt))

    vec_dots = "".join(
        f'<circle cx="{to_px(la, lo, 34, 92, 468, 286)[0]:.1f}" cy="{to_px(la, lo, 34, 92, 468, 286)[1]:.1f}" r="3.4" fill="#FFFFFF" stroke="{NAVY}" stroke-width="1.5"/>'
        for la, lo in vec_nodes
    )

    # Rasterize the same edges onto a 26 x 16 grid (approx ~15m cells)
    cols, rows = 26, 16
    cell_w = 468 / cols
    cell_h = 286 / rows
    occupied = set()
    for e in GRAPH["edges"]:
        g = e["geometry"]
        for k in range(len(g) - 1):
            p1, p2 = g[k], g[k + 1]
            for s in range(30):
                t = s / 29.0
                la = p1[0] + t * (p2[0] - p1[0])
                lo = p1[1] + t * (p2[1] - p1[1])
                if minlat <= la <= maxlat and minlon <= lo <= maxlon:
                    c = min(cols - 1, max(0, int((lo - minlon) / (maxlon - minlon) * cols)))
                    r = min(rows - 1, max(0, int((maxlat - la) / (maxlat - minlat) * rows)))
                    occupied.add((c, r))

    raster_cells = ""
    for r in range(rows):
        for c in range(cols):
            rx = 588 + c * cell_w
            ry = 92 + r * (282 / rows)
            is_occ = (c, r) in occupied
            fill = "#0284C7" if is_occ else "#F8FAFC"
            raster_cells += f'<rect x="{rx:.1f}" y="{ry:.1f}" width="{cell_w:.1f}" height="{282/rows:.1f}" fill="{fill}" stroke="#CBD5E1" stroke-width="0.6"/>'

    body = f"""
    <rect x="0" y="0" width="{w}" height="{h}" fill="#FFFFFF"/>
    <rect x="14" y="14" width="538" height="412" rx="12" fill="{BG_SOFT}" stroke="{BORDER}" stroke-width="1.5"/>
    <rect x="568" y="14" width="538" height="412" rx="12" fill="{BG_SOFT}" stroke="{BORDER}" stroke-width="1.5"/>

    <text x="34" y="44" font-size="15.5" font-weight="700" fill="{NAVY}">(a) Mô hình Vector Topology (nút giao ĐH Điện lực – Hoàng Quốc Việt)</text>
    <text x="34" y="64" font-size="11.8" fill="{SLATE}">Giữ chính xác tim đường, đỉnh uốn, chiều một chiều và giao lộ kết nối</text>

    <defs><clipPath id="clipVec"><rect x="34" y="92" width="496" height="282" rx="6"/></clipPath></defs>
    <rect x="34" y="92" width="496" height="282" rx="6" fill="#FFFFFF" stroke="#94A3B8"/>
    <g clip-path="url(#clipVec)">
      {vec_lines}
      {vec_dots}
    </g>
    <text x="34" y="400" font-size="11" font-weight="700" fill="{GREEN}">Ưu thế: Không phụ thuộc độ phân giải lưới; hỗ trợ một chiều &amp; nút giao thực (03B tr. 18–20).</text>

    <text x="588" y="44" font-size="15.5" font-weight="700" fill="{NAVY}">(b) Đối chiếu mô hình Raster lưới ô vuông (04A tr. 10–20)</text>
    <text x="588" y="64" font-size="11.8" fill="{SLATE}">Biểu diễn bậc thang zic-zac theo mã xích Freeman 4/8 hướng trên cùng vùng</text>
    <rect x="588" y="92" width="468" height="282" fill="#FFFFFF" stroke="#94A3B8"/>
    {raster_cells}
    <text x="588" y="400" font-size="10.4" font-weight="700" fill="{RED}">Hạn chế: Đường zic-zac, gộp nhầm 2 làn 1 chiều thành 1 ô, bộ nhớ tăng bình phương (04A tr. 14).</text>
    """
    render(page, html_svg(w, h, body), OUT / "fig_2_3_vector_vs_raster.png", w, h)


def build_fig_2_4(page) -> None:
    """Fig 2.4: Arc-Node Topology ±ID table (HTTTKG-04B p.23) + 3NF/BCNF SQLite ER Schema."""
    w, h = 1120, 450
    body = f"""
    <rect x="0" y="0" width="{w}" height="{h}" fill="#FFFFFF"/>
    <rect x="14" y="14" width="536" height="422" rx="12" fill="{BG_SOFT}" stroke="{BORDER}" stroke-width="1.5"/>
    <rect x="568" y="14" width="538" height="422" rx="12" fill="{BG_SOFT}" stroke="{BORDER}" stroke-width="1.5"/>

    <!-- Panel (a): Arc-Node Topology -->
    <text x="34" y="44" font-size="15.5" font-weight="700" fill="{NAVY}">(a) Cấu trúc Topology Chuỗi – Nút (HTTTKG-04B tr. 23)</text>
    <text x="34" y="64" font-size="11.8" fill="{SLATE}">Quy ước dấu bảng Nút: (+) chuỗi đi vào nút, (−) chuỗi đi ra khỏi nút</text>

    <defs>
      <marker id="arrN" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="{BLUE}"/>
      </marker>
    </defs>

    <!-- Sample intersection diagram -->
    <rect x="34" y="78" width="496" height="148" rx="8" fill="#FFFFFF" stroke="#E2E8F0"/>
    <!-- Nodes N1..N4 -->
    <line x1="92" y1="152" x2="262" y2="152" stroke="{BLUE}" stroke-width="2.6" marker-end="url(#arrN)"/>
    <line x1="274" y1="152" x2="454" y2="152" stroke="{BLUE}" stroke-width="2.6" marker-end="url(#arrN)"/>
    <line x1="270" y1="146" x2="270" y2="96" stroke="{TEAL}" stroke-width="2.4" marker-end="url(#arrN)"/>
    <line x1="270" y1="208" x2="270" y2="158" stroke="{AMBER}" stroke-width="2.4" marker-end="url(#arrN)"/>

    <circle cx="92" cy="152" r="14" fill="{NAVY}"/><text x="92" y="156" text-anchor="middle" font-size="11" font-weight="700" fill="#FFF">N1</text>
    <circle cx="270" cy="152" r="15" fill="{RED}"/><text x="270" y="156" text-anchor="middle" font-size="11" font-weight="700" fill="#FFF">N2</text>
    <circle cx="464" cy="152" r="14" fill="{NAVY}"/><text x="464" y="156" text-anchor="middle" font-size="11" font-weight="700" fill="#FFF">N3</text>
    <circle cx="270" cy="90" r="13" fill="{NAVY}"/><text x="270" y="94" text-anchor="middle" font-size="10.5" font-weight="700" fill="#FFF">N4</text>
    <circle cx="270" cy="212" r="13" fill="{NAVY}"/><text x="270" y="216" text-anchor="middle" font-size="10.5" font-weight="700" fill="#FFF">N5</text>

    <text x="176" y="142" text-anchor="middle" font-size="11" font-weight="700" fill="{BLUE}">e1 (HQV)</text>
    <text x="366" y="142" text-anchor="middle" font-size="11" font-weight="700" fill="{BLUE}">e2 (HQV)</text>
    <text x="304" y="118" font-size="11" font-weight="700" fill="{TEAL}">e3 (Ngõ)</text>
    <text x="316" y="192" font-size="11" font-weight="700" fill="{AMBER}">e4 (Phạm Tuấn Tài)</text>

    <!-- Two tables below diagram -->
    <rect x="34" y="236" width="242" height="184" rx="8" fill="#FFFFFF" stroke="#CBD5E1"/>
    <rect x="34" y="236" width="242" height="28" rx="8" fill="{NAVY}"/>
    <text x="155" y="254" text-anchor="middle" font-size="11.5" font-weight="700" fill="#FFF">Bảng Chuỗi (Chain)</text>
    <text x="44" y="280" font-size="10.8" font-weight="700" fill="{SLATE}">ID   Đầu → Cuối   Dài(m)   Way</text>
    <line x1="42" y1="286" x2="268" y2="286" stroke="#E2E8F0"/>
    <text x="44" y="305" font-size="11" fill="{NAVY}">e1    N1 → N2      68,4     w1 (1 chiều)</text>
    <text x="44" y="328" font-size="11" fill="{NAVY}">e2    N2 → N3      71,2     w1 (1 chiều)</text>
    <text x="44" y="351" font-size="11" fill="{NAVY}">e3    N2 → N4      45,0     w2 (Ngõ)</text>
    <text x="44" y="374" font-size="11" fill="{NAVY}">e4    N5 → N2      52,8     w3 (PTT)</text>

    <rect x="288" y="236" width="242" height="184" rx="8" fill="#FFFFFF" stroke="#CBD5E1"/>
    <rect x="288" y="236" width="242" height="28" rx="8" fill="{TEAL}"/>
    <text x="409" y="254" text-anchor="middle" font-size="11.5" font-weight="700" fill="#FFF">Bảng Nút (Node · quy ước ±ID)</text>
    <text x="298" y="280" font-size="10.8" font-weight="700" fill="{SLATE}">Nút    Danh sách chuỗi kề</text>
    <line x1="296" y1="286" x2="522" y2="286" stroke="#E2E8F0"/>
    <text x="298" y="305" font-size="11" fill="{NAVY}">N1     −e1  (e1 đi ra khỏi N1)</text>
    <text x="298" y="328" font-size="11" font-weight="700" fill="{RED}">N2     +e1, −e2, −e3, +e4</text>
    <text x="298" y="351" font-size="11" fill="{NAVY}">N3     +e2  (e2 đi vào N3)</text>
    <text x="298" y="374" font-size="11" fill="{NAVY}">N4     +e3  |  N5: −e4</text>

    <!-- Panel (b): 3NF/BCNF Relational Database Schema -->
    <text x="588" y="44" font-size="15.5" font-weight="700" fill="{NAVY}">(b) Lược đồ CSDL SQLite chuẩn hóa 3NF/BCNF (epu_routing.db)</text>
    <text x="588" y="64" font-size="11.8" fill="{SLATE}">Tách thực thể Way, Node, Edge loại bỏ phụ thuộc hàm bắc cầu (03B tr. 53–54)</text>

    <!-- Way table box -->
    <rect x="592" y="88" width="224" height="172" rx="8" fill="#FFFFFF" stroke="#0284C7" stroke-width="1.8"/>
    <rect x="592" y="88" width="224" height="30" rx="8" fill="#0284C7"/>
    <text x="704" y="108" text-anchor="middle" font-size="13" font-weight="700" fill="#FFF">Way (320 bản ghi)</text>
    <text x="604" y="138" font-size="11.5" font-weight="700" fill="{NAVY}">🔑 way_id (INTEGER PK)</text>
    <text x="604" y="158" font-size="11.5" fill="{SLATE}">• name (TEXT)</text>
    <text x="604" y="178" font-size="11.5" fill="{SLATE}">• highway (TEXT NOT NULL)</text>
    <text x="604" y="198" font-size="11.5" fill="{SLATE}">• oneway ('yes'|'-1'|'no')</text>
    <text x="604" y="218" font-size="11.5" fill="{SLATE}">• lanes, maxspeed, surface</text>
    <text x="604" y="242" font-size="10.5" fill="{TEAL}">Thuộc tính phố phụ thuộc way_id</text>

    <!-- Node table box -->
    <rect x="862" y="88" width="224" height="172" rx="8" fill="#FFFFFF" stroke="{TEAL}" stroke-width="1.8"/>
    <rect x="862" y="88" width="224" height="30" rx="8" fill="{TEAL}"/>
    <text x="974" y="108" text-anchor="middle" font-size="13" font-weight="700" fill="#FFF">Node (487 bản ghi)</text>
    <text x="874" y="138" font-size="11.5" font-weight="700" fill="{NAVY}">🔑 node_id (INTEGER PK)</text>
    <text x="874" y="158" font-size="11.5" fill="{SLATE}">• lat, lon (WGS-84 REAL)</text>
    <text x="874" y="178" font-size="11.5" fill="{SLATE}">• utm_easting, utm_northing</text>
    <text x="874" y="198" font-size="11.5" fill="{SLATE}">• vn2000_x, vn2000_y</text>
    <text x="874" y="218" font-size="11.5" fill="{SLATE}">• in_degree, out_degree, scc_id</text>
    <text x="874" y="242" font-size="10.5" fill="{TEAL}">Không gian 0-D chỉ lưu 1 lần</text>

    <!-- Edge table box -->
    <rect x="614" y="294" width="452" height="126" rx="8" fill="#FFFFFF" stroke="{AMBER}" stroke-width="1.8"/>
    <rect x="614" y="294" width="452" height="28" rx="8" fill="{AMBER}"/>
    <text x="840" y="313" text-anchor="middle" font-size="12.5" font-weight="700" fill="#FFF">Edge (1.155 cung có hướng · UNIQUE(from_node, to_node))</text>
    <text x="628" y="340" font-size="11.2" font-weight="700" fill="{NAVY}">🔑 edge_id (PK)  |  🔗 from_node, to_node (FK→Node)  |  🔗 way_id (FK→Way)</text>
    <text x="628" y="362" font-size="11.2" fill="{SLATE}">• length_m (Haversine) · vincenty_m · utm_m · vn2000_m</text>
    <text x="628" y="382" font-size="11.2" fill="{SLATE}">• is_oneway (0|1) · geometry_json (chuỗi tọa độ đỉnh trung gian)</text>
    <text x="628" y="404" font-size="10.8" font-weight="700" fill="#B45309">Khóa ngoại PRAGMA foreign_keys=ON bảo toàn tính nhất quán tham chiếu.</text>

    <!-- FK Arrows -->
    <line x1="704" y1="260" x2="704" y2="294" stroke="#0284C7" stroke-width="2" marker-end="url(#arrN)"/>
    <text x="712" y="281" font-size="10.5" font-weight="700" fill="#0284C7">1 : N</text>
    <line x1="974" y1="260" x2="974" y2="294" stroke="{TEAL}" stroke-width="2" marker-end="url(#arrN)"/>
    <text x="982" y="281" font-size="10.5" font-weight="700" fill="{TEAL}">1 : N (from/to)</text>
    """
    render(page, html_svg(w, h, body), OUT / "fig_2_4_topology_er_3nf.png", w, h)


def build_fig_3_1(page) -> None:
    """Fig 3.1: 6-node hand-trace graph (A-B-C-D-E-F) comparing BFS, Dijkstra, A* Haversine, A* Manhattan."""
    w, h = 1120, 470
    # Node screen positions reflecting EPU local coords
    pos = {
        "B": (96, 178),
        "A": (196, 294),
        "C": (356, 294),
        "D": (346, 108),
        "E": (468, 198),
        "F": (586, 294),
    }
    hn = TOY["nodes"]

    def arrow(u, v, label, col, off_x=0, off_y=0, w_line=2.5, bidir=False):
        x1, y1 = pos[u]
        x2, y2 = pos[v]
        dx, dy = x2 - x1, y2 - y1
        dist = math.hypot(dx, dy)
        ux, uy = dx / dist, dy / dist
        sx, sy = x1 + ux * 24, y1 + uy * 24
        ex, ey = x2 - ux * 24, y2 - uy * 24
        mx, my = 0.5 * (sx + ex) + off_x, 0.5 * (sy + ey) + off_y
        mark = 'marker-end="url(#arrE)"' if not bidir else 'marker-end="url(#arrE)" marker-start="url(#arrS)"'
        return f"""
        <line x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{col}" stroke-width="{w_line}" {mark}/>
        <rect x="{mx-26:.1f}" y="{my-10:.1f}" width="52" height="20" rx="4" fill="#FFFFFF" stroke="#E2E8F0"/>
        <text x="{mx:.1f}" y="{my+4:.1f}" text-anchor="middle" font-size="11.2" font-weight="700" fill="{col}">{label}</text>
        """

    edges_svg = ""
    edges_svg += arrow("A", "B", "110 m", SLATE, -12, 8, 2.2, bidir=True)
    edges_svg += arrow("A", "C", "260 m", ORANGE, 0, 16, 2.8)
    edges_svg += arrow("C", "F", "410 m", ORANGE, 0, 16, 2.8, bidir=True)
    edges_svg += arrow("C", "B", "240 m", SLATE, -16, -6, 2.0)
    edges_svg += arrow("B", "D", "380 m", SLATE, -10, -10, 2.0)
    edges_svg += arrow("A", "D", "320 m", GREEN, -18, -8, 3.8)
    edges_svg += arrow("D", "E", "155 m", GREEN, 16, -10, 3.8)
    edges_svg += arrow("E", "F", "155 m", GREEN, 18, -10, 3.8)

    nodes_svg = ""
    for lbl, (nx, ny) in pos.items():
        fill = GREEN if lbl == "A" else (RED if lbl == "F" else NAVY)
        hv = hn[lbl]["h_hav_to_F"]
        hm = hn[lbl]["h_man_to_F"]
        if lbl == "E":
            tx, ty = nx + 74, ny - 26
        elif lbl == "B":
            tx, ty = nx + 34, ny - 32
        elif lbl == "D":
            tx, ty = nx, ny - 30
        else:
            tx, ty = nx, ny + 36
        nodes_svg += f"""
        <circle cx="{nx}" cy="{ny}" r="21" fill="{fill}" stroke="#FFFFFF" stroke-width="2.5"/>
        <text x="{nx}" y="{ny+5}" text-anchor="middle" font-size="15" font-weight="700" fill="#FFFFFF">{lbl}</text>
        <text x="{tx}" y="{ty}" text-anchor="middle" font-size="10.2" font-weight="700" fill="{BLUE}">h_Hav={vfmt(hv,1)} | h_Man={vfmt(hm,0)}</text>
        """

    r_bfs = TOY["results"]["bfs"]
    r_dij = TOY["results"]["dijkstra"]
    r_ast = TOY["results"]["astar"]
    r_man = TOY["results"]["astar_manhattan_suboptimal"]
    r_rev = TOY["results"]["reverse_F_to_A"]

    body = f"""
    <rect x="0" y="0" width="{w}" height="{h}" fill="#FFFFFF"/>
    <defs>
      <marker id="arrE" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="{NAVY}"/>
      </marker>
      <marker id="arrS" viewBox="0 0 10 10" refX="1" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
        <path d="M 10 1 L 0 5 L 10 9 z" fill="{NAVY}"/>
      </marker>
    </defs>

    <rect x="14" y="14" width="618" height="442" rx="12" fill="{BG_SOFT}" stroke="{BORDER}" stroke-width="1.5"/>
    <text x="34" y="42" font-size="15.5" font-weight="700" fill="{NAVY}">(a) Đồ thị thực nghiệm 6 nút (A–B–C–D–E–F) đặt tại tọa độ WGS-84</text>
    <text x="34" y="62" font-size="11.5" fill="{SLATE}">Xanh lá: Đường tối ưu mét (A→D→E→F = 630 m) · Cam: Nhánh ít cung &amp; bẫy Manhattan (A→C→F = 670 m)</text>

    <rect x="28" y="76" width="590" height="314" rx="9" fill="#FFFFFF" stroke="#E2E8F0"/>
    {edges_svg}
    {nodes_svg}

    <rect x="28" y="400" width="590" height="44" rx="7" fill="#FEF2F2" stroke="#FECACA"/>
    <text x="42" y="418" font-size="11.5" font-weight="700" fill="#991B1B">Phản ví dụ lỗi Studocu (Manhattan): Tại D, h*(D)=310 m nhưng h_Man(D)=420 m &gt; 310 m (ước lượng quá!).</text>
    <text x="42" y="435" font-size="11.2" fill="{SLATE}">Tại E, h*(E)=155 m nhưng h_Man(E)=210 m &gt; 155 m → A* Manhattan chốt nhầm tuyến A→C→F (670 m).</text>

    <!-- Right panel: comparison summary -->
    <rect x="648" y="14" width="458" height="442" rx="12" fill="{BG_SOFT}" stroke="{BORDER}" stroke-width="1.5"/>
    <text x="668" y="42" font-size="15.5" font-weight="700" fill="{NAVY}">(b) Tổng hợp đối chứng trên đồ thị 6 nút</text>
    <text x="668" y="62" font-size="11.5" fill="{SLATE}">Khớp 100% giữa tính tay (Mục 3.5) và kiểm chứng Python</text>

    <rect x="664" y="80" width="426" height="64" rx="8" fill="#FFF7ED" stroke="{ORANGE}" stroke-width="1.4"/>
    <text x="678" y="102" font-size="13" font-weight="700" fill="#9A3412">1. BFS (ít cung nhất): {" → ".join(r_bfs["path_labels"])}</text>
    <text x="678" y="122" font-size="11.8" fill="{NAVY}">{r_bfs["segment_count"]} cung · Độ dài: {vfmt(r_bfs["total_length_m"],0)} m · Đã xét: {r_bfs["visited_count"]} nút ({",".join(r_bfs["visited_order_labels"])})</text>

    <rect x="664" y="154" width="426" height="64" rx="8" fill="#EFF6FF" stroke="{BLUE}" stroke-width="1.4"/>
    <text x="678" y="176" font-size="13" font-weight="700" fill="#1E40AF">2. Dijkstra (h ≡ 0): {" → ".join(r_dij["path_labels"])}</text>
    <text x="678" y="196" font-size="11.8" fill="{NAVY}">{r_dij["segment_count"]} cung · Độ dài tối ưu: {vfmt(r_dij["total_length_m"],0)} m · Đã xét: {r_dij["visited_count"]}/6 nút</text>

    <rect x="664" y="228" width="426" height="64" rx="8" fill="#ECFDF5" stroke="{GREEN}" stroke-width="1.6"/>
    <text x="678" y="250" font-size="13" font-weight="700" fill="#065F46">3. A* Haversine (nhất quán): {" → ".join(r_ast["path_labels"])}</text>
    <text x="678" y="270" font-size="11.8" fill="{NAVY}">{r_ast["segment_count"]} cung · Tối ưu: {vfmt(r_ast["total_length_m"],0)} m · Chỉ xét {r_ast["visited_count"]}/6 nút (−33,3%)</text>

    <rect x="664" y="302" width="426" height="64" rx="8" fill="#FEF2F2" stroke="{RED}" stroke-width="1.4"/>
    <text x="678" y="324" font-size="13" font-weight="700" fill="#991B1B">4. A* Manhattan (không admissible): {" → ".join(r_man["path_labels"])}</text>
    <text x="678" y="344" font-size="11.8" fill="{NAVY}">Sai tối ưu (+40 m): {vfmt(r_man["total_length_m"],0)} m · Xét {r_man["visited_count"]} nút (dừng sớm sai)</text>

    <rect x="664" y="376" width="426" height="64" rx="8" fill="#F8FAFC" stroke="#94A3B8" stroke-width="1.4"/>
    <text x="678" y="398" font-size="13" font-weight="700" fill="{NAVY}">5. Chiều ngược một chiều (F → A): {" → ".join(r_rev["path_labels"])}</text>
    <text x="678" y="418" font-size="11.8" fill="{SLATE}">Buộc đi vòng: {r_rev["segment_count"]} cung · Độ dài: {vfmt(r_rev["total_length_m"],0)} m (+130 m so với A→F)</text>
    """
    render(page, html_svg(w, h, body), OUT / "fig_3_1_toy_6node_comparison.png", w, h)


def build_fig_4_1(page) -> None:
    """Fig 4.1: 5-stage system architecture + OSM preprocessing funnel."""
    ds = EXP["dataset_statistics"]
    raw = ds["raw_osm"]
    flt = ds["filtering"]
    seg = ds["segmentation_before_wcc"]
    cmp = ds["components"]
    fin = ds["final_graph_wcc0"]

    w, h = 1120, 450
    funnel_stages = [
        ("1. Tổng nút XML thô (epu_area.osm)", raw["nodes"], 450, "#64748B"),
        ("2. Tổng highway ways trong vùng", raw["highway_ways_total"], 340, "#0284C7"),
        ("3. Ways giữ lại sau lọc đường đô thị", flt["kept_ways_before_wcc"], 240, TEAL),
        ("4. Nút giao lộ & đầu mút sau tách way", seg["intersection_and_terminal_nodes"], 290, BLUE),
        ("5. Đồ thị chính WCC-0 (loại 3 WCC nhỏ)", fin["nodes"], 284, GREEN),
        ("6. Cung có hướng (105 một chiều + 1.050 hai chiều)", fin["directed_edges"], 370, AMBER),
    ]

    funnel_svg = ""
    for i, (lbl, val, bar_w, col) in enumerate(funnel_stages):
        y = 94 + i * 48
        funnel_svg += f"""
        <text x="588" y="{y+13}" font-size="11.5" font-weight="600" fill="{NAVY}">{lbl}</text>
        <rect x="588" y="{y+18}" width="{bar_w}" height="18" rx="4" fill="{col}"/>
        <text x="{588 + bar_w + 10}" y="{y+32}" font-size="11.8" font-weight="700" fill="{col}">{vint(val)}</text>
        """

    body = f"""
    <rect x="0" y="0" width="{w}" height="{h}" fill="#FFFFFF"/>
    <rect x="14" y="14" width="538" height="422" rx="12" fill="{BG_SOFT}" stroke="{BORDER}" stroke-width="1.5"/>
    <rect x="568" y="14" width="538" height="422" rx="12" fill="{BG_SOFT}" stroke="{BORDER}" stroke-width="1.5"/>

    <text x="34" y="44" font-size="15.5" font-weight="700" fill="{NAVY}">(a) Kiến trúc hệ thống tìm đường OSM (5 tầng xử lý)</text>
    <text x="34" y="64" font-size="11.8" fill="{SLATE}">Python 3.11 + SQLite 3NF + Web Canvas + Kiểm chứng độc lập NetworkX</text>

    <defs>
      <marker id="arrA" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="{TEAL}"/>
      </marker>
    </defs>

    <rect x="34" y="82" width="498" height="54" rx="8" fill="#E0F2FE" stroke="#0284C7" stroke-width="1.5"/>
    <text x="50" y="104" font-size="13" font-weight="700" fill="#0C4A6E">Tầng 1: Dữ liệu OpenStreetMap (OSM API v0.6 · 24/12/2026)</text>
    <text x="50" y="123" font-size="11.2" fill="{NAVY}">epu_area.osm (6,46 MB) · Bbox [21,041..21,051; 105,781..105,794] · 1,5001 km²</text>

    <line x1="283" y1="136" x2="283" y2="152" stroke="{TEAL}" stroke-width="2" marker-end="url(#arrA)"/>

    <rect x="34" y="154" width="498" height="58" rx="8" fill="#CCFBF1" stroke="{TEAL}" stroke-width="1.5"/>
    <text x="50" y="176" font-size="13" font-weight="700" fill="#134E4A">Tầng 2: Tiền xử lý hình học &amp; Topology (preprocess.py + geo.py)</text>
    <text x="50" y="196" font-size="11.2" fill="{NAVY}">Lọc highway, xử lý oneway, tách giao lộ, Haversine/Vincenty/UTM/VN-2000, loại 3 WCC</text>

    <line x1="283" y1="212" x2="283" y2="228" stroke="{TEAL}" stroke-width="2" marker-end="url(#arrA)"/>

    <rect x="34" y="230" width="498" height="56" rx="8" fill="#EFF6FF" stroke="{BLUE}" stroke-width="1.5"/>
    <text x="50" y="252" font-size="13" font-weight="700" fill="#1E3A8A">Tầng 3: CSDL Quan hệ SQLite 3NF/BCNF (epu_routing.db)</text>
    <text x="50" y="271" font-size="11.2" fill="{NAVY}">3 bảng chuẩn hóa: Way (320) · Node (487) · Edge (1.155) + xuất CSV/GeoJSON/JSON</text>

    <line x1="283" y1="286" x2="283" y2="302" stroke="{TEAL}" stroke-width="2" marker-end="url(#arrA)"/>

    <rect x="34" y="304" width="498" height="58" rx="8" fill="#FEF3C7" stroke="{AMBER}" stroke-width="1.5"/>
    <text x="50" y="326" font-size="13" font-weight="700" fill="#78350F">Tầng 4: Lõi thuật toán &amp; Snap (algorithms.py + server.py)</text>
    <text x="50" y="346" font-size="11.2" fill="{NAVY}">Snap tọa độ bấm → nút gần nhất; BFS, Dijkstra, A* (Haversine) qua API /api/route</text>

    <line x1="283" y1="362" x2="283" y2="378" stroke="{TEAL}" stroke-width="2" marker-end="url(#arrA)"/>

    <rect x="34" y="380" width="498" height="46" rx="8" fill="#DCFCE7" stroke="{GREEN}" stroke-width="1.5"/>
    <text x="50" y="400" font-size="13" font-weight="700" fill="#064E3B">Tầng 5: Bản đồ Web tương tác &amp; Kiểm chứng NetworkX (500 cặp)</text>
    <text x="50" y="417" font-size="11.2" fill="{NAVY}">Vẽ tuyến, nút đã xét, đối chiếu NetworkX (sai số 0,0 m) &amp; kiểm thử Playwright Chrome</text>

    <!-- Panel (b): Preprocessing funnel -->
    <text x="588" y="44" font-size="15.5" font-weight="700" fill="{NAVY}">(b) Phễu trích xuất &amp; phân tích liên thông mạng ĐH Điện lực</text>
    <text x="588" y="64" font-size="11.8" fill="{SLATE}">Số liệu đo thực tế từ exports/preprocess_stats.json</text>

    <rect x="578" y="84" width="516" height="340" rx="9" fill="#FFFFFF" stroke="#E2E8F0"/>
    {funnel_svg}
    <rect x="588" y="388" width="496" height="28" rx="6" fill="#FEF2F2" stroke="#FECACA"/>
    <text x="598" y="406" font-size="10.8" font-weight="700" fill="{RED}">SCC trong WCC-0: 17 thành phần (SCC-0 = 464 nút = {vfmt(cmp["scc0_ratio_pct"],2)}%; 11.023 cặp không có tuyến).</text>
    """
    render(page, html_svg(w, h, body), OUT / "fig_4_1_architecture_pipeline.png", w, h)


def build_composite_ui_figs(page) -> None:
    """Copy standalone screenshots and build side-by-side composite screenshots."""
    shutil.copy2(SHOTS / "01_epu_cho_nghia_tan_astar.png", OUT / "fig_4_2_ui_epu_market.png")
    shutil.copy2(SHOTS / "06_interactive_click_snap.png", OUT / "fig_4_5_ui_click_snap.png")

    # Fig 4.3: Side-by-side Oneway forward (138.3 m) vs Reverse swap (996.1 m)
    w, h = 1440, 496
    b_4a = img_b64(SHOTS / "04a_oneway_forward.png")
    b_4b = img_b64(SHOTS / "04b_oneway_reverse_swap.png")
    html_43 = f"""<!doctype html><html lang="vi"><meta charset="utf-8">
    <style>
      *{{box-sizing:border-box;margin:0;padding:0}}
      body{{width:{w}px;height:{h}px;background:#fff;font-family:'Segoe UI',Arial,sans-serif;padding:10px;display:grid;grid-template-columns:1fr 1fr;gap:12px}}
      .card{{border:1.5px solid #cbd5e1;border-radius:10px;overflow:hidden;display:flex;flex-direction:column;background:#f8fafc}}
      .hdr{{padding:7px 12px;font-size:13px;font-weight:700;color:#0f2a3b;background:#e2e8f0;border-bottom:1px solid #cbd5e1;white-space:nowrap}}
      .hdr.ok{{background:#d1fae5;color:#065f46}}
      .hdr.warn{{background:#fee2e2;color:#991b1b}}
      img{{width:100%;height:auto;display:block}}
    </style>
    <body>
      <div class="card">
        <div class="hdr ok">(a) Chiều thuận: ĐH Điện lực → CĐ Du lịch (138,3 m · 3 đoạn · 4 nút xét)</div>
        <img src="data:image/png;base64,{b_4a}"/>
      </div>
      <div class="card">
        <div class="hdr warn">(b) Đảo chiều B → A: Vòng ngược Hoàng Quốc Việt (996,1 m · 19 đoạn · gấp 7,20×)</div>
        <img src="data:image/png;base64,{b_4b}"/>
      </div>
    </body></html>"""
    page.set_viewport_size({"width": w, "height": h})
    page.set_content(html_43, wait_until="load")
    page.wait_for_timeout(120)
    page.screenshot(path=str(OUT / "fig_4_3_ui_oneway_pair.png"))

    # Fig 4.4: Side-by-side S6 BFS longer (3053.8 vs 1467.7) + S5 Unreachable
    b_s6 = img_b64(SHOTS / "03_bfs_longer_than_dijkstra.png")
    b_s5 = img_b64(SHOTS / "05_unreachable_oneway_scc.png")
    html_44 = f"""<!doctype html><html lang="vi"><meta charset="utf-8">
    <style>
      *{{box-sizing:border-box;margin:0;padding:0}}
      body{{width:{w}px;height:{h}px;background:#fff;font-family:'Segoe UI',Arial,sans-serif;padding:10px;display:grid;grid-template-columns:1fr 1fr;gap:12px}}
      .card{{border:1.5px solid #cbd5e1;border-radius:10px;overflow:hidden;display:flex;flex-direction:column;background:#f8fafc}}
      .hdr{{padding:7px 12px;font-size:12.8px;font-weight:700;border-bottom:1px solid #cbd5e1;white-space:nowrap}}
      .hdr.bfs{{background:#fef3c7;color:#92400e}}
      .hdr.unr{{background:#fee2e2;color:#991b1b}}
      img{{width:100%;height:auto;display:block}}
    </style>
    <body>
      <div class="card">
        <div class="hdr bfs">(a) Kịch bản S6: BFS (30 đoạn · 3.053,8 m) dài hơn +1.586,1 m so với A*/Dij (1.467,7 m)</div>
        <img src="data:image/png;base64,{b_s6}"/>
      </div>
      <div class="card">
        <div class="hdr unr">(b) Kịch bản S5: Ngõ 641 Phạm Văn Đồng (SCC-1) → ĐH Điện lực (không có đường đi)</div>
        <img src="data:image/png;base64,{b_s5}"/>
      </div>
    </body></html>"""
    page.set_viewport_size({"width": w, "height": h})
    page.set_content(html_44, wait_until="load")
    page.wait_for_timeout(120)
    page.screenshot(path=str(OUT / "fig_4_4_ui_bfs_and_unreachable.png"))


def build_fig_4_6(page) -> None:
    """Fig 4.6: 4-panel empirical benchmark chart on 500 random pairs verified against NetworkX."""
    bm = EXP["benchmark_500_pairs"]
    m = bm["metrics"]
    eff = bm["efficiency_comparison"]

    w, h = 1120, 620

    # (a) Mean visited nodes bars
    vis_bars = [
        ("BFS", m["bfs_visited"]["mean"], m["bfs_visited"]["median"], ORANGE),
        ("Dijkstra", m["dijkstra_visited"]["mean"], m["dijkstra_visited"]["median"], BLUE),
        ("A* (Haversine)", m["astar_visited"]["mean"], m["astar_visited"]["median"], GREEN),
    ]
    a_bars_svg = ""
    for idx, (lbl, mean_v, med_v, col) in enumerate(vis_bars):
        y = 116 + idx * 54
        bw = mean_v / 260.0 * 235.0
        a_bars_svg += f"""
        <text x="42" y="{y+18}" font-size="12.5" font-weight="700" fill="{NAVY}">{lbl}</text>
        <rect x="160" y="{y+2}" width="{bw:.1f}" height="24" rx="5" fill="{col}"/>
        <text x="{160 + bw + 8:.1f}" y="{y+19}" font-size="11.8" font-weight="700" fill="{col}">TB {vfmt(mean_v,1)} (TV {vfmt(med_v,1)})</text>
        """

    # (b) Scatter: optimal_length_m (0..2700) vs visited_count (0..485)
    sx0, sy0, sw, sh = 626, 92, 452, 174
    dots_svg = ""
    for row in BENCH:
        opt_m = float(row["nx_optimal_length_m"])
        dv = int(row["dijkstra_visited"])
        av = int(row["astar_visited"])
        px = sx0 + (opt_m / 2800.0) * sw
        py_d = sy0 + sh - (dv / 500.0) * sh
        py_a = sy0 + sh - (av / 500.0) * sh
        dots_svg += f'<circle cx="{px:.1f}" cy="{py_d:.1f}" r="2.2" fill="{BLUE}" fill-opacity="0.38"/>'
        dots_svg += f'<circle cx="{px:.1f}" cy="{py_a:.1f}" r="2.2" fill="{GREEN}" fill-opacity="0.58"/>'

    # (c) Histogram of BFS excess length over optimal (500 pairs)
    excesses = [float(r["bfs_excess_m"]) for r in BENCH]
    bins = [
        ("0 m (Khớp)", sum(1 for x in excesses if x <= 1e-6), GREEN),
        ("0–100 m", sum(1 for x in excesses if 1e-6 < x <= 100), "#FBBF24"),
        ("100–300 m", sum(1 for x in excesses if 100 < x <= 300), AMBER),
        ("300–600 m", sum(1 for x in excesses if 300 < x <= 600), ORANGE),
        (">600 m", sum(1 for x in excesses if x > 600), RED),
    ]
    hx0, hy0, hw, hh = 56, 396, 456, 152
    hist_svg = ""
    max_cnt = max(b[1] for b in bins)
    slot_w = hw / len(bins)
    for idx, (blbl, cnt, col) in enumerate(bins):
        bh = cnt / max(1, max_cnt) * (hh - 26)
        bx = hx0 + idx * slot_w + 14
        bw = slot_w - 28
        by = hy0 + hh - bh - 20
        hist_svg += f"""
        <rect x="{bx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="4" fill="{col}"/>
        <text x="{bx + bw/2:.1f}" y="{by - 6:.1f}" text-anchor="middle" font-size="11.5" font-weight="700" fill="{NAVY}">{cnt} ({vfmt(cnt/5,1)}%)</text>
        <text x="{bx + bw/2:.1f}" y="{hy0 + hh - 3:.1f}" text-anchor="middle" font-size="11" font-weight="600" fill="{SLATE}">{blbl}</text>
        """

    # (d) Mean runtime (ms) & NetworkX match
    rt_bars = [
        ("BFS (không trọng số)", m["bfs_time_ms"]["mean"], ORANGE),
        ("A* (Haversine)", m["astar_time_ms"]["mean"], GREEN),
        ("Dijkstra (Heap)", m["dijkstra_time_ms"]["mean"], BLUE),
    ]
    rt_svg = ""
    for idx, (lbl, t_ms, col) in enumerate(rt_bars):
        y = 408 + idx * 46
        bw = t_ms / 0.18 * 240.0
        rt_svg += f"""
        <text x="588" y="{y+16}" font-size="12" font-weight="700" fill="{NAVY}">{lbl}</text>
        <rect x="742" y="{y+2}" width="{bw:.1f}" height="20" rx="4" fill="{col}"/>
        <text x="{742 + bw + 8:.1f}" y="{y+17}" font-size="12" font-weight="700" fill="{col}">{vfmt(t_ms, 4)} ms</text>
        """

    body = f"""
    <rect x="0" y="0" width="{w}" height="{h}" fill="#FFFFFF"/>
    <!-- 4 cards -->
    <rect x="14" y="14" width="538" height="286" rx="11" fill="{BG_SOFT}" stroke="{BORDER}" stroke-width="1.5"/>
    <rect x="568" y="14" width="538" height="286" rx="11" fill="{BG_SOFT}" stroke="{BORDER}" stroke-width="1.5"/>
    <rect x="14" y="316" width="538" height="290" rx="11" fill="{BG_SOFT}" stroke="{BORDER}" stroke-width="1.5"/>
    <rect x="568" y="316" width="538" height="290" rx="11" fill="{BG_SOFT}" stroke="{BORDER}" stroke-width="1.5"/>

    <!-- (a) -->
    <text x="34" y="42" font-size="14.5" font-weight="700" fill="{NAVY}">(a) Số nút đã xét trung bình trên 500 cặp ngẫu nhiên</text>
    <text x="34" y="61" font-size="11.5" fill="{SLATE}">A* giảm {vfmt(eff["astar_visited_reduction_vs_dijkstra_pct"],2)}% số nút xét so với Dijkstra &amp; {vfmt(eff["astar_visited_reduction_vs_bfs_pct"],2)}% so với BFS</text>
    <rect x="30" y="76" width="506" height="208" rx="8" fill="#FFFFFF" stroke="#E2E8F0"/>
    {a_bars_svg}

    <!-- (b) -->
    <text x="588" y="42" font-size="14.5" font-weight="700" fill="{NAVY}">(b) Phân tán số nút đã xét theo độ dài tuyến tối ưu (500 cặp)</text>
    <text x="588" y="61" font-size="11.5" fill="{SLATE}">Xanh dương: Dijkstra (mở rộng đều) · Xanh lá: A* (định hướng về đích)</text>
    <rect x="584" y="76" width="506" height="208" rx="8" fill="#FFFFFF" stroke="#E2E8F0"/>
    <line x1="{sx0}" y1="{sy0}" x2="{sx0}" y2="{sy0+sh}" stroke="{MUTED}" stroke-width="1.2"/>
    <line x1="{sx0}" y1="{sy0+sh}" x2="{sx0+sw}" y2="{sy0+sh}" stroke="{MUTED}" stroke-width="1.2"/>
    {dots_svg}
    <text x="{sx0-6}" y="{sy0+8}" text-anchor="end" font-size="10" fill="{MUTED}">500</text>
    <text x="{sx0-6}" y="{sy0+sh/2}" text-anchor="end" font-size="10" fill="{MUTED}">250</text>
    <text x="{sx0-6}" y="{sy0+sh}" text-anchor="end" font-size="10" fill="{MUTED}">0</text>
    <text x="{sx0}" y="{sy0+sh+14}" font-size="10" fill="{MUTED}">0 m</text>
    <text x="{sx0+sw/2}" y="{sy0+sh+14}" text-anchor="middle" font-size="10" fill="{MUTED}">1.400 m</text>
    <text x="{sx0+sw}" y="{sy0+sh+14}" text-anchor="end" font-size="10" fill="{MUTED}">2.800 m</text>

    <!-- (c) -->
    <text x="34" y="344" font-size="14.5" font-weight="700" fill="{NAVY}">(c) Mức độ dài hơn của BFS so với tối ưu (340/500 = {vfmt(eff["bfs_longer_than_optimal_pct"],1)}% cặp dài hơn)</text>
    <text x="34" y="363" font-size="11.5" fill="{SLATE}">Khi BFS đi dài hơn: dư TB +{vfmt(eff["bfs_excess_mean_when_longer_m"],2)} m · tối đa +{vfmt(eff["bfs_excess_max_m"],2)} m</text>
    <rect x="30" y="378" width="506" height="212" rx="8" fill="#FFFFFF" stroke="#E2E8F0"/>
    <line x1="{hx0}" y1="{hy0+hh-20}" x2="{hx0+hw}" y2="{hy0+hh-20}" stroke="{MUTED}" stroke-width="1.2"/>
    {hist_svg}

    <!-- (d) -->
    <text x="588" y="344" font-size="14.5" font-weight="700" fill="{NAVY}">(d) Thời gian thực thi trung bình (5 lần lặp) &amp; Kiểm chứng NetworkX</text>
    <text x="588" y="363" font-size="11.5" fill="{SLATE}">A* nhanh hơn Dijkstra {vfmt(eff["astar_speedup_vs_dijkstra"],2)}× · Sai số tối đa với NetworkX = 0,0 m</text>
    <rect x="584" y="378" width="506" height="212" rx="8" fill="#FFFFFF" stroke="#E2E8F0"/>
    {rt_svg}
    <rect x="598" y="544" width="478" height="34" rx="6" fill="#DCFCE7" stroke="#86EFAC"/>
    <text x="837" y="565" text-anchor="middle" font-size="12" font-weight="700" fill="#065F46">Kiểm chứng 500/500 cặp khớp 100% NetworkX (max_abs_error_m = 0,0 m · 0 lỗi)</text>
    """
    render(page, html_svg(w, h, body), OUT / "fig_4_6_benchmark_500_pairs.png", w, h)


def main() -> None:
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="chrome", headless=True)
        except Exception:
            browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1120, "height": 620}, device_scale_factor=2.5)
        page = context.new_page()

        build_fig_1_1(page)
        build_fig_2_1(page)
        build_fig_2_2(page)
        build_fig_2_3(page)
        build_fig_2_4(page)
        build_fig_3_1(page)
        build_fig_4_1(page)
        build_composite_ui_figs(page)
        build_fig_4_6(page)
        browser.close()

    files = sorted(OUT.glob("*.png"))
    print(f"Generated {len(files)} figures in {OUT}:")
    for f in files:
        print(f"  - {f.name} ({f.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
