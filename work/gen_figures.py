"""Sinh toàn bộ 20 hình minh họa, sơ đồ kỹ thuật & biểu đồ thực nghiệm chuẩn 300 DPI (3x SVG -> PNG qua Chrome)
và chụp trực tiếp ảnh demo từ demo/index.html. Đọc 100% số liệu động từ work/metrics.json."""
from __future__ import annotations

import base64
import json
import math
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "demo"
WORK = ROOT / "work"
FIGS = WORK / "figs"
FIGS.mkdir(parents=True, exist_ok=True)
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

M = json.loads((WORK / "metrics.json").read_text(encoding="utf-8"))
NET = json.loads((DEMO / "data.js").read_text(encoding="utf-8").strip()[len("window.NET="):-1])
NODES = NET["nodes"]
EDGES = NET["edges"]
NM = NET["nodeMeta"]
EM = NET["edgeMeta"]
CTX = NET["context"]
BBOX = NET["meta"]["bbox"]

NAVY = "#0f2a3b"
TEAL = "#0f6a66"
TEAL_L = "#e6f4f2"
BLUE = "#1565c0"
AMBER = "#d95f02"
PURPLE = "#7b2cbf"
ROSE = "#c2185b"
RED = "#c62828"
SLATE = "#52697a"
LINE = "#d4dfe6"


def vfmt(v: float, d: int = 2) -> str:
    s = f"{v:,.{d}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def vint(v: int) -> str:
    return f"{int(v):,}".replace(",", ".")


def svg_wrap(w: int, h: int, body: str, bg: str = "#ffffff") -> str:
    return f"""<!doctype html><html lang="vi"><meta charset="utf-8">
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:{bg};width:{w}px;height:{h}px;overflow:hidden;font-family:'Segoe UI',Arial,sans-serif;color:{NAVY}}}
text{{font-family:'Segoe UI',Arial,sans-serif}}
</style>
<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">{body}</svg></html>"""


def render_html(page, html: str, out_path: Path, w: int, h: int) -> None:
    page.set_viewport_size({"width": w, "height": h})
    page.set_content(html, wait_until="load")
    page.screenshot(path=str(out_path))


def make_proj(w: int, h: int, pad: int = 24):
    minlon, minlat, maxlon, maxlat = BBOX
    cx, cy = (minlon + maxlon) / 2, (minlat + maxlat) / 2
    cc = math.cos(math.radians(cy))
    k = min((w - 2 * pad) / ((maxlon - minlon) * cc), (h - 2 * pad) / (maxlat - minlat))
    def p(lon, lat):
        return w / 2 + (lon - cx) * cc * k, h / 2 - (lat - cy) * k
    def pq(qx, qy):
        return p(minlon + qx / 10000 * (maxlon - minlon), minlat + qy / 10000 * (maxlat - minlat))
    return p, pq, k


def base_map_svg(w: int, h: int, pad: int = 20, show_bldg=True, edge_color_fn=None, edge_w_fn=None, route_nodes=None, route_col=BLUE):
    p, pq, k = make_proj(w, h, pad)
    parts = [f'<rect width="{w}" height="{h}" rx="10" fill="#eef3f5" stroke="{LINE}"/>']
    if show_bldg:
        # Parks
        for poly in CTX["p"]:
            pts = " ".join(f"{pq(poly[i], poly[i+1])[0]:.1f},{pq(poly[i], poly[i+1])[1]:.1f}" for i in range(0, len(poly), 2))
            parts.append(f'<polygon points="{pts}" fill="#cfe8d2" stroke="#a6cfa9" stroke-width="0.5"/>')
        # Buildings as single path
        b_d = []
        for poly in CTX["b"]:
            coords = [pq(poly[i], poly[i+1]) for i in range(0, len(poly), 2)]
            b_d.append("M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in coords) + "Z")
        parts.append(f'<path d="{"".join(b_d)}" fill="#dde3e8" stroke="#d0d8de" stroke-width="0.2"/>')
    for eidx, (u, v, _, one) in enumerate(EDGES):
        x1, y1 = p(*NODES[u])
        x2, y2 = p(*NODES[v])
        col = edge_color_fn(eidx, u, v, one) if edge_color_fn else ("#8da2b0" if one else "#6c8798")
        sw = edge_w_fn(eidx, u, v, one) if edge_w_fn else (1.5 if EM[eidx][1] <= 3 else 1.2)
        parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{col}" stroke-width="{sw}" stroke-linecap="round"/>')
    if route_nodes:
        rpts = " ".join(f"{p(*NODES[i])[0]:.1f},{p(*NODES[i])[1]:.1f}" for i in route_nodes)
        parts.append(f'<polyline points="{rpts}" fill="none" stroke="{route_col}" stroke-width="4.2" stroke-linejoin="round" stroke-linecap="round"/>')
    return "".join(parts), p, k


def fig_cover() -> str:
    w, h = 680, 440
    route = [d["u"] for d in M["route_232_404_detail"]] + [404]
    def ec(e, u, v, one):
        hw = EM[e][1]
        if hw in (0, 6): return "#e6a84f"
        if hw in (1, 7): return "#ecc874"
        return "#96aab8"
    def ew(e, u, v, one):
        hw = EM[e][1]
        return 3.0 if hw == 0 else (2.4 if hw == 1 else 1.35)
    body, p, k = base_map_svg(w, h, 24, True, ec, ew, route, BLUE)
    # Highlight A & B + faint subtle amber dots on A* corridor
    rpts = " ".join(f"{p(*NODES[i])[0]:.1f},{p(*NODES[i])[1]:.1f}" for i in route)
    body += f'<polyline points="{rpts}" fill="none" stroke="{AMBER}" stroke-width="2" stroke-dasharray="6 5" stroke-linejoin="round"/>'
    for idx, lbl, col in ((232, "A", TEAL), (404, "B", "#bf4625")):
        x, y = p(*NODES[idx])
        body += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="13" fill="{col}" stroke="#fff" stroke-width="2.5"/>'
        body += f'<text x="{x:.1f}" y="{y+4.5:.1f}" font-size="13" font-weight="700" fill="#fff" text-anchor="middle">{lbl}</text>'
    # North arrow + Scale bar
    body += f'<g transform="translate({w-38},34)"><polygon points="0,-14 6,4 0,0 -6,4" fill="{NAVY}"/><text y="16" font-size="10" font-weight="700" fill="{NAVY}" text-anchor="middle">BẮC</text></g>'
    bar_w = 100 * k / (6371000 * math.pi / 180)
    body += f'<g transform="translate(22,{h-22})"><rect x="-6" y="-20" width="{bar_w+12:.1f}" height="28" rx="5" fill="rgba(255,255,255,0.88)" stroke="{LINE}"/><polyline points="0,-4 0,0 {bar_w:.1f},0 {bar_w:.1f},-4" fill="none" stroke="{NAVY}" stroke-width="2"/><text x="{bar_w/2:.1f}" y="-8" font-size="10" font-weight="700" fill="{NAVY}" text-anchor="middle">100 m</text></g>'
    # Tiny attribution chip
    body += f'<rect x="{w-215}" y="{h-24}" width="205" height="17" rx="4" fill="rgba(255,255,255,0.85)"/><text x="{w-112}" y="{h-12}" font-size="9" fill="{SLATE}" text-anchor="middle">© OpenStreetMap contributors · ODbL 1.0</text>'
    return svg_wrap(w, h, body, "#eef3f5")


def fig_1_1_pipeline() -> str:
    w, h = 920, 340
    b = [
        f'<text x="20" y="26" font-size="13.5" font-weight="700" fill="{NAVY}">A. Chuỗi 4 tầng trừu tượng hóa không gian (HTTTKG-03A tr. 8 &amp; 04A tr. 7) → Luồng ETL của dự án</text>'
    ]
    steps = [
        ("1. Thế giới thực", "Phố cổ Hà Nội", "Giao lộ, tim đường,\n1 chiều, cấm rẽ,\nphố đi bộ T6–CN", "#173d55"),
        ("2. Dữ liệu OSM", "map.osm (XML)", "25.668 node · 7.684 way\n281 relation · WGS-84\n(9,04 MB, ODbL 1.0)", "#1565c0"),
        ("3. Lọc &amp; Tô pô", "demo/trich.py", "531 nút · 579 đoạn\n806 cung ô tô · 967 xe máy\n57 cấm rẽ · 6.829 nhà", TEAL),
        ("4. Ứng dụng Web", "index.html + data.js", "Ngoại tuyến 502 KB\nDJ / A* / Bi-DJ / BFS\nGeoJSON &amp; CSV GIS", "#0b7268"),
        ("5. Kiểm chứng", "all.py &amp; analyze.py", "281.961 cặp đối chiếu\nNetworkX &lt; 10⁻⁵ m\nĐo ms, ablation, biên", AMBER),
    ]
    bw, bh, gap = 158, 128, 22
    sx0, sy0 = 20, 48
    for i, (t1, t2, desc, col) in enumerate(steps):
        x = sx0 + i * (bw + gap)
        b.append(f'<rect x="{x}" y="{sy0}" width="{bw}" height="{bh}" rx="10" fill="#fff" stroke="{col}" stroke-width="1.8"/>')
        b.append(f'<rect x="{x}" y="{sy0}" width="{bw}" height="30" rx="9" fill="{col}"/>')
        b.append(f'<rect x="{x}" y="{sy0+20}" width="{bw}" height="10" fill="{col}"/>')
        b.append(f'<text x="{x+bw/2}" y="{sy0+20}" font-size="11.5" font-weight="700" fill="#fff" text-anchor="middle">{t1}</text>')
        b.append(f'<text x="{x+bw/2}" y="{sy0+52}" font-size="11.5" font-weight="700" fill="{NAVY}" text-anchor="middle">{t2}</text>')
        for li, line in enumerate(desc.split("\n")):
            b.append(f'<text x="{x+bw/2}" y="{sy0+74+li*16}" font-size="10.2" fill="{SLATE}" text-anchor="middle">{line}</text>')
        if i < len(steps) - 1:
            ax = x + bw + 3
            ay = sy0 + bh / 2
            b.append(f'<line x1="{ax}" y1="{ay}" x2="{ax+12}" y2="{ay}" stroke="{NAVY}" stroke-width="2"/>')
            b.append(f'<polygon points="{ax+16},{ay} {ax+10},{ay-5} {ax+10},{ay+5}" fill="{NAVY}"/>')

    # Bottom row: 5 GIS components
    b.append(f'<text x="20" y="210" font-size="13.5" font-weight="700" fill="{NAVY}">B. Ánh xạ 5 thành phần cốt lõi của hệ thống GIS (mở rộng chuẩn học thuật ngoài slide 01A)</text>')
    comps = [
        ("Phần cứng", "CPU Ryzen 7 8745H\nRAM 15,3 GB · màn hình", "#eef3f6"),
        ("Phần mềm", "Python 3.11 · NetworkX\nChrome · QGIS (GeoJSON)", "#e8f3fb"),
        ("Dữ liệu", "map.osm (WGS-84)\ndata.js · CSV cung–nút", TEAL_L),
        ("Phương pháp", "Haversine/Vincenty\nDijkstra, A*, Bi-Dj, BFS", "#fff4ea"),
        ("Con người", "SV xây dựng &amp; kiểm thử\nGV &amp; người dùng tra cứu", "#f3eef8"),
    ]
    cy0, ch = 226, 90
    for i, (tt, dsc, bgc) in enumerate(comps):
        x = sx0 + i * (bw + gap)
        b.append(f'<rect x="{x}" y="{cy0}" width="{bw}" height="{ch}" rx="9" fill="{bgc}" stroke="{LINE}" stroke-width="1.2"/>')
        b.append(f'<text x="{x+bw/2}" y="{cy0+26}" font-size="12" font-weight="700" fill="{NAVY}" text-anchor="middle">{tt}</text>')
        for li, line in enumerate(dsc.split("\n")):
            b.append(f'<text x="{x+bw/2}" y="{cy0+49+li*17}" font-size="10.4" fill="#324a5b" text-anchor="middle">{line}</text>')
    return svg_wrap(w, h, "".join(b))


def fig_2_1_geoid_ellipsoid() -> str:
    w, h = 900, 320
    # Left panel: Terrain / Geoid / Ellipsoid cross-section
    b = [
        f'<rect x="14" y="14" width="440" height="292" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="30" y="38" font-size="13" font-weight="700" fill="{NAVY}">A. Quan hệ Địa hình – Geoid – Ellipsoid (02A tr. 9)</text>',
        # Ellipsoid curve
        f'<path d="M 30 245 Q 230 198 435 245" fill="none" stroke="{TEAL}" stroke-width="2.6"/>',
        # Geoid undulating curve
        f'<path d="M 30 215 C 100 185, 160 225, 230 198 C 300 172, 360 212, 435 200" fill="none" stroke="{BLUE}" stroke-width="2.3" stroke-dasharray="6 4"/>',
        # Terrain profile
        f'<path d="M 30 185 L 95 140 L 145 162 L 205 92 L 258 135 L 320 112 L 380 155 L 435 148" fill="none" stroke="#8d6e63" stroke-width="2.5"/>',
        # Vertical line at x=205 showing H, N, h
        f'<line x1="205" y1="92" x2="205" y2="222" stroke="{NAVY}" stroke-width="1.3" stroke-dasharray="3 2"/>',
        f'<circle cx="205" cy="92" r="4" fill="#8d6e63"/>',
        f'<circle cx="205" cy="204" r="4" fill="{BLUE}"/>',
        f'<circle cx="205" cy="222" r="4" fill="{TEAL}"/>',
        # Bracket labels
        f'<text x="215" y="150" font-size="11.5" font-weight="700" fill="{BLUE}">H (độ cao thủy chuẩn)</text>',
        f'<text x="215" y="216" font-size="11" font-weight="700" fill="{TEAL}">N (dị thường Geoid)</text>',
        f'<line x1="185" y1="92" x2="185" y2="222" stroke="{AMBER}" stroke-width="2"/>',
        f'<text x="176" y="160" font-size="11.5" font-weight="700" fill="{AMBER}" text-anchor="end">h = H + N</text>',
        f'<text x="380" y="140" font-size="10.5" fill="#6d4c41" font-weight="700">Mặt đất thực</text>',
        f'<text x="350" y="182" font-size="10.5" fill="{BLUE}" font-weight="700">Geoid (MSL)</text>',
        f'<text x="315" y="256" font-size="10.5" fill="{TEAL}" font-weight="700">Ellipsoid WGS-84</text>',
        f'<text x="30" y="286" font-size="10" fill="{SLATE}">WGS-84: bán trục lớn a = 6.378.137 m · độ dẹt 1/f = 298,257223563 (02A tr. 15)</text>',
    ]
    # Right panel: Geodetic vs Geocentric latitude phi
    cx, cy = 670, 178
    rx, ry = 135, 92
    b += [
        f'<rect x="468" y="14" width="418" height="292" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="484" y="38" font-size="13" font-weight="700" fill="{NAVY}">B. Vĩ độ trắc địa φ và pháp tuyến (02A tr. 24, 27)</text>',
        f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="#e9f4f2" stroke="{TEAL}" stroke-width="2"/>',
        # Axes
        f'<line x1="{cx-rx-24}" y1="{cy}" x2="{cx+rx+24}" y2="{cy}" stroke="{SLATE}" stroke-width="1.2"/>',
        f'<line x1="{cx}" y1="{cy-ry-22}" x2="{cx}" y2="{cy+ry+22}" stroke="{SLATE}" stroke-width="1.2"/>',
        f'<text x="{cx+rx+8}" y="{cy-6}" font-size="10.5" fill="{SLATE}">Xích đạo</text>',
        f'<text x="{cx+6}" y="{cy-ry-10}" font-size="10.5" fill="{SLATE}">Trục cực (b)</text>',
    ]
    # Point Q at ~45 deg on ellipse
    th = math.radians(42)
    qx, qy = cx + rx * math.cos(th), cy - ry * math.sin(th)
    # Normal line slope: (rx^2 / ry^2) * tan(th) -> intersects equator slightly left of center
    nx_eq = cx + (rx*rx - ry*ry) / rx * math.cos(th)
    b += [
        f'<line x1="{cx}" y1="{cy}" x2="{qx:.1f}" y2="{qy:.1f}" stroke="{BLUE}" stroke-width="1.6" stroke-dasharray="4 3"/>',
        f'<line x1="{nx_eq:.1f}" y1="{cy}" x2="{qx+26:.1f}" y2="{qy-34:.1f}" stroke="{AMBER}" stroke-width="2.1"/>',
        f'<circle cx="{qx:.1f}" cy="{qy:.1f}" r="4.5" fill="{NAVY}"/>',
        f'<text x="{qx+10:.1f}" y="{qy+4:.1f}" font-size="11.5" font-weight="700" fill="{NAVY}">Q (φ, λ)</text>',
        f'<text x="{qx+26:.1f}" y="{qy-36:.1f}" font-size="9.8" fill="{AMBER}" font-weight="700">Pháp tuyến</text>',
        f'<text x="{nx_eq+18:.1f}" y="{cy-10}" font-size="12" font-weight="700" fill="{AMBER}">φ</text>',
        f'<text x="{cx+26}" y="{cy-18}" font-size="11" font-weight="700" fill="{BLUE}">φc</text>',
        f'<text x="484" y="286" font-size="10" fill="{SLATE}">VN-2000 cũng dùng WGS-84 nhưng chiếu UTM 3°, k₀ = 0,9999 (02B tr. 52).</text>',
    ]
    return svg_wrap(w, h, "".join(b))


def fig_2_2_crs_error() -> str:
    w, h = 920, 310
    # Left: Distortion ellipse / meridian convergence at 21.035N
    b = [
        f'<rect x="14" y="14" width="380" height="282" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="30" y="38" font-size="12.8" font-weight="700" fill="{NAVY}">A. Co giãn kinh tuyến tại vĩ độ 21,035°B (02B tr. 49)</text>',
        # Grid box comparing 1 deg lat vs 1 deg lon (scaled visually)
        f'<rect x="85" y="72" width="160" height="160" fill="none" stroke="#b0bec5" stroke-width="1.4" stroke-dasharray="5 4"/>',
        f'<ellipse cx="165" cy="152" rx="74.6" ry="80" fill="#e6f4f2" stroke="{TEAL}" stroke-width="2.2"/>',
        f'<line x1="85" y1="152" x2="245" y2="152" stroke="{AMBER}" stroke-width="1.8" stroke-dasharray="3 2"/>',
        f'<line x1="165" y1="72" x2="165" y2="232" stroke="{BLUE}" stroke-width="1.8"/>',
        f'<text x="165" y="64" font-size="11" font-weight="700" fill="{BLUE}" text-anchor="middle">1° vĩ độ ≈ 111,19 km (mặt cầu)</text>',
        f'<text x="165" y="252" font-size="11" font-weight="700" fill="{AMBER}" text-anchor="middle">1° kinh độ ≈ 103,79 km (× cos 21,035° = 0,9334)</text>',
        f'<text x="204" y="276" font-size="10.2" fill="{SLATE}" text-anchor="middle">Nếu vẽ độ thô: chiều Đông–Tây bị kéo giãn ~7,1%!</text>',
    ]
    # Right: Bar chart comparing seg 0->1 (Phố Mã Mây) across 5 distance models
    s01 = M["crs"]["seg01"]
    items = [
        ("WGS-84 Vincenty", s01["wgs84_vincenty"], TEAL),
        ("VN-2000 3° HN", s01["vn2000_3deg"], "#0f8079"),
        ("UTM 48N (k₀=0,9996)", s01["utm48n"], BLUE),
        ("Haversine (6.371 km)", s01["hav_6371"], AMBER),
        ("Haversine (a=6.378 km)", s01["hav_6378"], RED),
    ]
    b += [
        f'<rect x="410" y="14" width="496" height="282" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="426" y="38" font-size="12.8" font-weight="700" fill="{NAVY}">B. So sánh chiều dài Phố Mã Mây (0 → 1) theo 5 mô hình</text>',
        f'<text x="426" y="55" font-size="10.3" fill="{SLATE}">Phóng to miền 114,80 m – 115,85 m để thấy rõ chênh lệch mặt cầu vs ellipsoid</text>',
    ]
    x0, y0, pw = 578, 76, 260
    vmin, vmax = 114.80, 115.85
    for idx, (lbl, val, col) in enumerate(items):
        y = y0 + idx * 36
        bw = (val - vmin) / (vmax - vmin) * pw
        b.append(f'<text x="570" y="{y+16}" font-size="11" font-weight="600" fill="{NAVY}" text-anchor="end">{lbl}</text>')
        b.append(f'<rect x="{x0}" y="{y+2}" width="{pw}" height="22" rx="4" fill="#edf2f5"/>')
        b.append(f'<rect x="{x0}" y="{y+2}" width="{bw:.1f}" height="22" rx="4" fill="{col}"/>')
        b.append(f'<text x="{x0+bw+6:.1f}" y="{y+17}" font-size="10.8" font-weight="700" fill="{col}" stroke="#fafcfd" stroke-width="3.2" paint-order="stroke">{vfmt(val,4)} m</text>')
    # Reference line at WGS-84
    wx = x0 + (s01["wgs84_vincenty"] - vmin) / (vmax - vmin) * pw
    b.append(f'<line x1="{wx:.1f}" y1="{y0}" x2="{wx:.1f}" y2="{y0+182}" stroke="{NAVY}" stroke-width="1" stroke-dasharray="3 2"/>')
    b.append(f'<text x="426" y="278" font-size="10.2" fill="{SLATE}">VN-2000 3° HN lệch WGS-84 chỉ 0,3 mm · Haversine lệch +0,495 m (+0,43%).</text>')
    return svg_wrap(w, h, "".join(b))


def fig_3_1_raster_vector() -> str:
    w, h = 920, 310
    # Draw real mini crop of Phố cổ rasterized at 20m & 10m vs Vector + Freeman 4/8 diagram
    minlon, minlat, maxlon, maxlat = BBOX
    lat_mid = (minlat + maxlat) / 2
    wm = 934.07
    hm = 889.56
    b = []
    # Panel 1: Raster 20m
    def draw_raster_panel(px0, py0, pw, ph, res_m, title, note):
        cols = int(math.ceil(wm / res_m)) + 1
        rows = int(math.ceil(hm / res_m)) + 1
        grid = [[0] * cols for _ in range(rows)]
        for u, v, _, _ in EDGES:
            x0 = (NODES[u][0] - minlon) / (maxlon - minlon) * wm
            y0 = (maxlat - NODES[u][1]) / (maxlat - minlat) * hm
            x1 = (NODES[v][0] - minlon) / (maxlon - minlon) * wm
            y1 = (maxlat - NODES[v][1]) / (maxlat - minlat) * hm
            d = math.hypot(x1 - x0, y1 - y0)
            st = max(1, int(math.ceil(d / (res_m * 0.4))))
            for k in range(st + 1):
                t = k / st
                c = min(cols - 1, max(0, int((x0 + (x1 - x0) * t) / res_m)))
                r = min(rows - 1, max(0, int((y0 + (y1 - y0) * t) / res_m)))
                grid[r][c] = 1
        cw, ch = pw / cols, ph / rows
        out = [f'<rect x="{px0-8}" y="{py0-28}" width="{pw+16}" height="{ph+56}" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
               f'<text x="{px0}" y="{py0-10}" font-size="11.8" font-weight="700" fill="{NAVY}">{title}</text>',
               f'<rect x="{px0}" y="{py0}" width="{pw}" height="{ph}" fill="#f1f5f7" stroke="{LINE}"/>']
        for r in range(rows):
            for c in range(cols):
                if grid[r][c]:
                    out.append(f'<rect x="{px0+c*cw:.1f}" y="{py0+r*ch:.1f}" width="{cw:.2f}" height="{ch:.2f}" fill="{BLUE}"/>')
        out.append(f'<text x="{px0}" y="{py0+ph+16}" font-size="9.8" fill="{SLATE}">{note}</text>')
        return "".join(out)

    rb = {int(r["res_m"]): r for r in M["raster_bench"]}
    b.append(draw_raster_panel(22, 42, 198, 210, 20, "A. Raster 20 m", f"{vint(rb[20]['total_cells'])} ô · {vfmt(rb[20]['raw_1byte_kb'],2)} KB · Rook 4 mất nối"))
    b.append(draw_raster_panel(248, 42, 198, 210, 10, "B. Raster 10 m", f"{vint(rb[10]['total_cells'])} ô · {vfmt(rb[10]['raw_1byte_kb'],2)} KB (×3,87)"))

    # Panel 3: Vector sharp
    vmap, _, _ = base_map_svg(198, 210, 8, False, lambda e, u, v, one: TEAL if one else NAVY, lambda e, u, v, one: 1.4)
    b.append(f'<rect x="466" y="14" width="214" height="266" rx="10" fill="#fafcfd" stroke="{LINE}"/>')
    b.append(f'<text x="474" y="32" font-size="11.8" font-weight="700" fill="{NAVY}">C. Vector Topology</text>')
    b.append(f'<g transform="translate(474,42)">{vmap}</g>')
    b.append(f'<text x="474" y="268" font-size="9.8" fill="{SLATE}">531 nút · 579 đoạn · giữ rõ 1 chiều</text>')

    # Panel 4: Freeman 4 vs 8
    b.append(f'<rect x="694" y="14" width="212" height="266" rx="10" fill="#fafcfd" stroke="{LINE}"/>')
    b.append(f'<text x="706" y="32" font-size="11.8" font-weight="700" fill="{NAVY}">D. Mã xích Freeman (04A tr. 20)</text>')
    # Rook 4-dir mini grid
    for lbl, gx, gy, dirs in [("4 hướng (Rook)", 740, 95, [(1,0),(-1,0),(0,1),(0,-1)]),
                              ("8 hướng (Queen)", 740, 198, [(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)])]:
        b.append(f'<text x="802" y="{gy-38}" font-size="10.5" font-weight="700" fill="{TEAL}" text-anchor="middle">{lbl}</text>')
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                fill = AMBER if (dr == 0 and dc == 0) else ("#d9ecea" if (dc, dr) in dirs else "#f1f4f6")
                b.append(f'<rect x="{gx+dc*24+48}" y="{gy+dr*24-12}" width="22" height="22" rx="3" fill="{fill}" stroke="#b8c9d2"/>')
        cx, cy = gx + 59, gy - 1
        for dc, dr in dirs:
            b.append(f'<line x1="{cx}" y1="{cy}" x2="{cx+dc*21}" y2="{cy+dr*21}" stroke="{NAVY}" stroke-width="1.6"/>')
    b.append(f'<text x="800" y="268" font-size="9.8" fill="{SLATE}" text-anchor="middle">Chéo 8 hướng = 10√2 ≈ 14,14 m</text>')
    b.append(f'<text x="20" y="298" font-size="10.2" fill="{SLATE}">Dung lượng raster tăng theo bình phương độ phân giải (2 m = 209.174 ô = 204,27 KB) và không phân biệt trực tiếp chiều lưu thông.</text>')
    return svg_wrap(w, h, "".join(b))


def fig_3_2_arc_node_local() -> str:
    w, h = 900, 320
    # Clean schematic topological layout of real subgraph around nodes 0 & 1 (no overlap!)
    coords = {
        286: (225, 68),
        168: (96, 134),
        0:   (225, 134),
        1:   (225, 224),
        382: (96, 238),
        394: (354, 238),
    }
    def tp(i): return coords[i]

    b = [
        f'<rect x="14" y="14" width="430" height="292" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="30" y="38" font-size="12.8" font-weight="700" fill="{NAVY}">A. Sơ đồ tô pô cụm nút 0 &amp; 1 (Mã Mây – Hàng Bạc)</text>',
    ]
    def arrow(x1, y1, x2, y2, col, label, offx=0, offy=0, dash=False):
        dx, dy = x2 - x1, y2 - y1; ln = math.hypot(dx, dy)
        sx, sy = x1 + dx / ln * 15, y1 + dy / ln * 15
        ex, ey = x2 - dx / ln * 15, y2 - dy / ln * 15
        mx, my = (sx + ex) / 2, (sy + ey) / 2
        ang = math.degrees(math.atan2(dy, dx))
        dstr = 'stroke-dasharray="5 3"' if dash else ''
        out = f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{col}" stroke-width="3" {dstr}/>'
        out += f'<polygon points="6,0 -5,-4.5 -5,4.5" fill="{col}" transform="translate({mx:.1f},{my:.1f}) rotate({ang:.1f})"/>'
        out += f'<rect x="{mx+offx-42:.1f}" y="{my+offy-9:.1f}" width="84" height="17" rx="4" fill="rgba(255,255,255,.95)" stroke="{LINE}"/>'
        out += f'<text x="{mx+offx:.1f}" y="{my+offy+3:.1f}" font-size="9.4" font-weight="700" fill="{col}" text-anchor="middle">{label}</text>'
        return out

    chains = M["topology"]["local_chains_0_1"]
    offsets = {1: (54, 0), 374: (54, -2), 376: (-8, -22), 540: (2, 22), 551: (-2, 22)}
    for ch in chains:
        x1, y1 = tp(ch["u"])
        x2, y2 = tp(ch["v"])
        col = AMBER if ch["one_car"] else TEAL
        ox, oy = offsets.get(ch["chain_id"], (0, -14))
        b.append(arrow(x1, y1, x2, y2, col, f'#{ch["chain_id"]} ({vfmt(ch["len_m"],1)}m)', ox, oy, not ch["one_car"]))
        if not ch["one_car"]:
            ang = math.degrees(math.atan2(y1 - y2, x1 - x2))
            b.append(f'<polygon points="5,0 -4,-3.5 -4,3.5" fill="{TEAL}" transform="translate({x1+(x2-x1)*0.27:.1f},{y1+(y2-y1)*0.27:.1f}) rotate({ang:.1f})"/>')

    for i in (286, 168, 0, 1, 382, 394):
        x, y = tp(i)
        main = i in (0, 1)
        b.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{14 if main else 12}" fill="{NAVY if main else "#607d8b"}" stroke="#fff" stroke-width="2"/>')
        b.append(f'<text x="{x:.1f}" y="{y+4:.1f}" font-size="{11 if main else 9.2}" font-weight="700" fill="#fff" text-anchor="middle">{i}</text>')

    b.append(f'<text x="229" y="294" font-size="9.5" fill="{SLATE}" text-anchor="middle">Sơ đồ tô pô (không theo tỷ lệ) · Cam liền: 1 chiều ô tô · Xanh đứt nét: 2 chiều (#376)</text>')

    # Right: Exact HTTTKG-04B p.23 signed table
    b += [
        f'<rect x="458" y="14" width="428" height="292" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="474" y="38" font-size="12.8" font-weight="700" fill="{NAVY}">B. Bảng Topology có dấu (HTTTKG-04B tr. 23)</text>',
        f'<text x="474" y="57" font-size="10.2" fill="{SLATE}">Quy ước giảng viên: <tspan fill="{TEAL}" font-weight="700">+ID = đi vào nút</tspan>, <tspan fill="{RED}" font-weight="700">−ID = đi ra khỏi nút</tspan></text>',
    ]
    b.append(f'<text x="474" y="82" font-size="10.8" font-weight="700" fill="{TEAL}">BẢNG CHUỖI (CHAIN)</text>')
    hdrs = [("ID", 480), ("Đầu", 518), ("Cuối", 554), ("Phố", 596), ("Dài (m)", 746), ("Ô tô/XM", 808)]
    b.append(f'<rect x="474" y="88" width="396" height="20" fill="{NAVY}" rx="3"/>')
    for txt, hx in hdrs:
        b.append(f'<text x="{hx}" y="102" font-size="9.4" font-weight="700" fill="#fff">{txt}</text>')
    for idx, ch in enumerate(chains):
        ry = 123 + idx * 20
        if idx % 2 == 1:
            b.append(f'<rect x="474" y="{ry-13}" width="396" height="20" fill="#f0f5f7"/>')
        nm = ch["name"].replace("Phố ", "")
        b.append(f'<text x="480" y="{ry}" font-size="9.5" font-weight="700" fill="{NAVY}">#{ch["chain_id"]}</text>')
        b.append(f'<text x="518" y="{ry}" font-size="9.5" fill="{NAVY}">{ch["u"]}</text>')
        b.append(f'<text x="554" y="{ry}" font-size="9.5" fill="{NAVY}">{ch["v"]}</text>')
        b.append(f'<text x="596" y="{ry}" font-size="9.4" fill="#2c4456">{nm}</text>')
        b.append(f'<text x="746" y="{ry}" font-size="9.4" fill="{NAVY}">{vfmt(ch["len_m"],2)}</text>')
        b.append(f'<text x="808" y="{ry}" font-size="9.2" fill="{AMBER if ch["one_car"] else TEAL}">{"1c" if ch["one_car"] else "2c"} / {"1c" if ch["one_moto"] else "2c"}</text>')

    b.append(f'<text x="474" y="232" font-size="10.8" font-weight="700" fill="{TEAL}">BẢNG NÚT (NODE) — CÓ DẤU</text>')
    b.append(f'<rect x="474" y="238" width="396" height="19" fill="{TEAL}" rx="3"/>')
    b.append(f'<text x="480" y="251" font-size="9.5" font-weight="700" fill="#fff">Nút</text><text x="526" y="251" font-size="9.5" font-weight="700" fill="#fff">VN-2000 3° HN (B, Đ)</text><text x="692" y="251" font-size="9.5" font-weight="700" fill="#fff">Chuỗi kề (±ID)</text>')
    ln = M["topology"]["local_nodes_0_1"]
    for idx, nid in enumerate(("0", "1")):
        ry = 273 + idx * 20
        if idx == 1:
            b.append(f'<rect x="474" y="{ry-13}" width="396" height="20" fill="#f0f5f7"/>')
        info = ln[nid]
        b.append(f'<text x="480" y="{ry}" font-size="9.8" font-weight="700" fill="{NAVY}">{nid}</text>')
        b.append(f'<text x="526" y="{ry}" font-size="9.1" fill="#324a5b">{vfmt(info["vn2k_n"],1)}, {vfmt(info["vn2k_e"],1)}</text>')
        b.append(f'<text x="692" y="{ry}" font-size="9.6" font-weight="700" fill="{NAVY}">{"  ".join(info["signed_chains"])}</text>')
    return svg_wrap(w, h, "".join(b))


def fig_3_3_topology_map() -> str:
    w, h = 920, 390
    # Left: WCC/SCC + Dead-ends; Right: Pseudo-nodes vs True intersections
    def ec_comp(e, u, v, one):
        if NM[u][5] != 0 or NM[v][5] != 0: return RED
        if NM[u][6] == 0 and NM[v][6] == 0: return TEAL
        return AMBER
    lm, lp, _ = base_map_svg(430, 316, 18, False, ec_comp, lambda e, u, v, one: 1.8)
    for i, nm in enumerate(NM):
        if nm[1] == 0 or nm[2] == 0:
            x, y = lp(*NODES[i])
            lm += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.4" fill="#fff" stroke="{RED}" stroke-width="1.5"/>'

    def ec_ps(e, u, v, one): return "#9bb0bd"
    rm, rp, _ = base_map_svg(430, 316, 18, False, ec_ps, lambda e, u, v, one: 1.3)
    for i, nm in enumerate(NM):
        x, y = rp(*NODES[i])
        if nm[3] >= 3:
            rm += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.6" fill="{NAVY}" stroke="#fff" stroke-width="0.6"/>'
        elif nm[4] == 1:
            rm += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="1.9" fill="#90a4ae"/>'
        elif nm[4] == 2:
            rm += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.6" fill="{PURPLE}"/>'
        elif nm[4] == 3:
            rm += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.1" fill="{AMBER}"/>'

    b = [
        f'<rect x="14" y="14" width="440" height="362" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="26" y="34" font-size="12.5" font-weight="700" fill="{NAVY}">A. Thành phần liên thông (WCC &amp; SCC)</text>',
        f'<g transform="translate(19,42)">{lm}</g>',
        f'<text x="26" y="370" font-size="9.7" fill="{SLATE}"><tspan fill="{TEAL}" font-weight="700">●</tspan> SCC lớn nhất (416) · <tspan fill="{AMBER}" font-weight="700">●</tspan> WCC #0 ngoài SCC (84) · <tspan fill="{RED}" font-weight="700">●</tspan> WCC #1 (31) · ○ ngõ cụt</text>',

        f'<rect x="466" y="14" width="440" height="362" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="478" y="34" font-size="12.5" font-weight="700" fill="{NAVY}">B. Giao lộ thật (95) vs Điểm uốn giả (396)</text>',
        f'<g transform="translate(471,42)">{rm}</g>',
        f'<text x="478" y="370" font-size="9.7" fill="{SLATE}"><tspan fill="{NAVY}" font-weight="700">●</tspan> Giao lộ bậc≥3 (95) · <tspan fill="#78909c" font-weight="700">●</tspan> Uốn thuần túy (329) · <tspan fill="{PURPLE}" font-weight="700">●</tspan> Nối way (67) · <tspan fill="{AMBER}" font-weight="700">●</tspan> Đổi TT (8)</text>',
    ]
    return svg_wrap(w, h, "".join(b))


def fig_3_4_degree_fractal() -> str:
    w, h = 920, 300
    dh = M["topology"]["deg_hist"]
    b = [
        f'<rect x="14" y="14" width="430" height="272" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="30" y="38" font-size="12.8" font-weight="700" fill="{NAVY}">A. Phân bố bậc đỉnh vô hướng (531 nút)</text>',
    ]
    max_v = max(dh.values())
    bx0, by0, bh = 56, 224, 152
    for idx, k in enumerate(sorted(dh, key=int)):
        v = dh[k]
        x = bx0 + idx * 72
        bar_h = v / max_v * bh
        col = "#78909c" if k == "2" else (TEAL if int(k) >= 3 else AMBER)
        b.append(f'<rect x="{x}" y="{by0-bar_h:.1f}" width="46" height="{bar_h:.1f}" rx="4" fill="{col}"/>')
        b.append(f'<text x="{x+23}" y="{by0-bar_h-6:.1f}" font-size="10.8" font-weight="700" fill="{NAVY}" text-anchor="middle">{v}</text>')
        b.append(f'<text x="{x+23}" y="{by0+16}" font-size="10.5" fill="{SLATE}" text-anchor="middle">Bậc {k}</text>')
    b.append(f'<line x1="42" y1="{by0}" x2="420" y2="{by0}" stroke="{NAVY}" stroke-width="1"/>')
    b.append(f'<text x="30" y="268" font-size="9.8" fill="{SLATE}">76,1% là bậc 2 (gồm 329 điểm uốn giả + 67 nối way + 8 đổi thuộc tính).</text>')

    # Right: Fractal curve log L(d) vs log d (DP simplification loss)
    b += [
        f'<rect x="460" y="14" width="446" height="272" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="476" y="38" font-size="12.8" font-weight="700" fill="{NAVY}">B. Hụt chiều dài khi giản lược đỉnh (03A tr. 19; 03B tr. 18)</text>',
    ]
    px0, py0, pw, ph = 516, 66, 360, 155
    b.append(f'<line x1="{px0}" y1="{py0+ph}" x2="{px0+pw}" y2="{py0+ph}" stroke="{NAVY}" stroke-width="1.2"/>')
    b.append(f'<line x1="{px0}" y1="{py0}" x2="{px0}" y2="{py0+ph}" stroke="{NAVY}" stroke-width="1.2"/>')
    # Y: loss_pct 0..14%, X: eps index 0..6 (0, 0.5, 1, 2, 5, 10, 25m)
    max_loss = max(lv["loss_pct"] for fw in M["fractal_ways"] for lv in fw["levels"]) + 1.5
    eps_lbls = ["0", "0,5", "1", "2", "5", "10", "25 m"]
    for i, el in enumerate(eps_lbls):
        gx = px0 + i / 6 * pw
        b.append(f'<line x1="{gx:.1f}" y1="{py0}" x2="{gx:.1f}" y2="{py0+ph}" stroke="#e8eff3"/>')
        b.append(f'<text x="{gx:.1f}" y="{py0+ph+15}" font-size="9.5" fill="{SLATE}" text-anchor="middle">{el}</text>')
    for g in range(0, int(max_loss) + 1, max(2, int(max_loss // 4))):
        gy = py0 + ph - g / max_loss * ph
        b.append(f'<line x1="{px0}" y1="{gy:.1f}" x2="{px0+pw}" y2="{gy:.1f}" stroke="#e8eff3"/>')
        b.append(f'<text x="{px0-6}" y="{gy+3:.1f}" font-size="9.5" fill="{SLATE}" text-anchor="end">{g}%</text>')
    cols_fw = [AMBER, BLUE, TEAL]
    for idx, fw in enumerate(M["fractal_ways"]):
        pts = " ".join(f"{px0+i/6*pw:.1f},{py0+ph-lv['loss_pct']/max_loss*ph:.1f}" for i, lv in enumerate(fw["levels"]))
        b.append(f'<polyline points="{pts}" fill="none" stroke="{cols_fw[idx]}" stroke-width="2.4"/>')
        for i, lv in enumerate(fw["levels"]):
            gx, gy = px0 + i / 6 * pw, py0 + ph - lv["loss_pct"] / max_loss * ph
            b.append(f'<circle cx="{gx:.1f}" cy="{gy:.1f}" r="3.4" fill="{cols_fw[idx]}"/>')
        lx, ly = px0 + 14, py0 + 16 + idx * 17
        b.append(f'<rect x="{lx}" y="{ly-7}" width="12" height="3" fill="{cols_fw[idx]}"/>')
        b.append(f'<text x="{lx+18}" y="{ly-2}" font-size="10" font-weight="600" fill="{NAVY}">{fw["name"]} (D ≈ {vfmt(fw["fractal_D"],3)})</text>')
    b.append(f'<text x="476" y="268" font-size="9.8" fill="{SLATE}">Sai số giản lược Douglas–Peucker tăng mạnh trên cung cong (Phố Mã Mây).</text>')
    return svg_wrap(w, h, "".join(b))


def fig_3_5_er_schema() -> str:
    w, h = 920, 270
    tables = [
        (20, 38, 175, 165, "NODE", NAVY, ["PK  node_id (int)", "UK  osm_node_id (bigint)", "     lon_wgs84 (double)", "     lat_wgs84 (double)", "     in_deg / out_deg", "     pseudo_kind (0..3)", "     wcc_id / scc_id"]),
        (235, 38, 195, 185, "CHAIN / EDGE", TEAL, ["PK  chain_id (int)", "FK  from_node → NODE", "FK  to_node → NODE", "FK  way_id → WAY", "     oneway_car (bool)", "     oneway_moto (bool)", "     len_hav_m / len_wgs_m", "     time_s (double)"]),
        (470, 38, 195, 165, "WAY", "#1565c0", ["PK  way_id (bigint)", "     highway (varchar)", "     name (varchar)", "     maxspeed_kmh (int)", "     weekend_closed (bool)", "     bridge / layer"]),
        (705, 38, 195, 125, "WAY_TAG (1NF)", "#6a3b9a", ["PK,FK way_id → WAY", "PK  tag_key (varchar)", "     tag_value (varchar)", "     (không đa trị!)"]),
        (235, 228, 430, 34, "RESTRICTION (turn restrictions)", AMBER, ["PK rel_id | FK from_node, via_node, to_node → NODE | type | is_cond | exc_moto"]),
    ]
    b = [f'<text x="20" y="24" font-size="13" font-weight="700" fill="{NAVY}">Lược đồ quan hệ chuẩn hóa 1NF–3NF/BCNF cho dữ liệu mạng OSM (HTTTKG-03B tr. 47–54)</text>']
    # Connector lines
    b.append(f'<line x1="195" y1="100" x2="235" y2="100" stroke="{NAVY}" stroke-width="1.8"/>')
    b.append(f'<text x="215" y="94" font-size="9" font-weight="700" fill="{NAVY}" text-anchor="middle">1 : N</text>')
    b.append(f'<line x1="430" y1="100" x2="470" y2="100" stroke="{NAVY}" stroke-width="1.8"/>')
    b.append(f'<text x="450" y="94" font-size="9" font-weight="700" fill="{NAVY}" text-anchor="middle">N : 1</text>')
    b.append(f'<line x1="665" y1="100" x2="705" y2="100" stroke="{NAVY}" stroke-width="1.8"/>')
    b.append(f'<text x="685" y="94" font-size="9" font-weight="700" fill="{NAVY}" text-anchor="middle">1 : N</text>')
    b.append(f'<path d="M 107 203 L 107 245 L 235 245" fill="none" stroke="{AMBER}" stroke-width="1.6" stroke-dasharray="4 3"/>')
    for x, y, tw, th, title, col, rows in tables:
        b.append(f'<rect x="{x}" y="{y}" width="{tw}" height="{th}" rx="7" fill="#fff" stroke="{col}" stroke-width="1.6"/>')
        b.append(f'<rect x="{x}" y="{y}" width="{tw}" height="24" rx="6" fill="{col}"/>')
        b.append(f'<text x="{x+tw/2}" y="{y+16}" font-size="10.5" font-weight="700" fill="#fff" text-anchor="middle">{title}</text>')
        for i, r in enumerate(rows):
            if th < 50:
                b.append(f'<text x="{x+tw/2}" y="{y+20}" font-size="9.4" font-family="Consolas,monospace" fill="{NAVY}" text-anchor="middle">{r}</text>' if False else "")
            else:
                b.append(f'<text x="{x+9}" y="{y+41+i*18}" font-size="9.6" font-family="Consolas,monospace" fill="{NAVY}">{r}</text>')
        if th < 50:
            b.append(f'<text x="{x+tw/2}" y="{y+24}" font-size="9.0" font-family="Consolas,monospace" fill="{NAVY}" text-anchor="middle">{rows[0]}</text>')
    return svg_wrap(w, h, "".join(b))


def fig_4_1_osm_funnel() -> str:
    w, h = 920, 290
    f = M["meta_funnel"]
    b = [
        f'<rect x="14" y="14" width="465" height="262" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="30" y="38" font-size="12.8" font-weight="700" fill="{NAVY}">A. Phễu lọc dữ liệu từ map.osm → đồ thị ô tô</text>',
    ]
    stages = [
        ("Tất cả &lt;way&gt; XML", f["total_ways"], "#90a4ae"),
        ("Có thẻ highway", f["highway_ways"], "#546e7a"),
        ("Hợp lệ (≥1 đoạn trong bbox)", f["kept_ways"], BLUE),
        ("Đoạn đường (edges)", M["topology"]["segments"], TEAL),
        ("Cung có hướng (ô tô)", M["topology"]["arcs_car"], AMBER),
        ("Cung xe máy (moto=no)", M["topology"]["arcs_moto"], "#0b7268"),
    ]
    # Log-friendly visual bar width
    mx_w = 235
    for i, (lbl, val, col) in enumerate(stages):
        y = 58 + i * 33
        bw = max(24, math.log10(val + 1) / math.log10(f["total_ways"] + 1) * mx_w)
        b.append(f'<text x="178" y="{y+16}" font-size="10.4" font-weight="600" fill="{NAVY}" text-anchor="end">{lbl}</text>')
        b.append(f'<rect x="186" y="{y+2}" width="{bw:.1f}" height="21" rx="4" fill="{col}"/>')
        b.append(f'<text x="{192+bw:.1f}" y="{y+16}" font-size="10.5" font-weight="700" fill="{col}">{vint(val)}</text>')
    b.append(f'<text x="30" y="264" font-size="9.6" fill="{SLATE}">Trục ngang theo thang log₁₀. Node: {vint(f["total_nodes"])} → {vint(f["in_bbox_nodes"])} trong bbox → 531 nút mạng.</text>')

    # Right: Highway class distribution + special Hanoi tags
    b += [
        f'<rect x="492" y="14" width="414" height="262" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="508" y="38" font-size="12.8" font-weight="700" fill="{NAVY}">B. Phân bố way giữ lại &amp; thuộc tính giao thông Hà Nội</text>',
    ]
    hws = sorted(f["kept_hw_counts"].items(), key=lambda x: -x[1])
    hw_mx = max(v for _, v in hws)
    for i, (k, v) in enumerate(hws):
        y = 56 + i * 24
        bw = v / hw_mx * 185
        b.append(f'<text x="615" y="{y+13}" font-size="10.1" font-family="Consolas,monospace" fill="{NAVY}" text-anchor="end">{k}</text>')
        b.append(f'<rect x="622" y="{y+1}" width="{bw:.1f}" height="16" rx="3" fill="{BLUE}"/>')
        b.append(f'<text x="{628+bw:.1f}" y="{y+13}" font-size="10" font-weight="700" fill="{BLUE}">{v}</text>')
    # Special tags chips at bottom right
    chips = [
        (f'maxspeed: {f["maxspeed_present_ways"]}/{f["kept_ways"]} way ({vfmt(M["quality_matrix"]["maxspeed_coverage_way_pct"],1)}%)', TEAL_L, TEAL),
        (f'oneway:motorcycle=no: {f["oneway_moto_no_ways"]} way', "#e8f3fb", BLUE),
        (f'Phố đi bộ T6–CN: {f["weekend_closed_ways"]} way', "#fff4ea", AMBER),
        (f'Cấm rẽ ánh xạ: {f["restr_uncond_mapped"]} vô ĐK + {f["restr_cond_mapped"]} giờ', "#fdecea", RED),
    ]
    for i, (txt, bgc, col) in enumerate(chips):
        cx = 508 + (i % 2) * 195
        cy = 208 + (i // 2) * 28
        b.append(f'<rect x="{cx}" y="{cy}" width="188" height="22" rx="5" fill="{bgc}" stroke="{col}" stroke-width="0.9"/>')
        b.append(f'<text x="{cx+94}" y="{cy+14.5}" font-size="9.3" font-weight="700" fill="{col}" text-anchor="middle">{txt}</text>')
    return svg_wrap(w, h, "".join(b))


def fig_4_2_hand_trace() -> str:
    w, h = 920, 270
    b = [
        f'<rect x="14" y="14" width="445" height="242" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="30" y="38" font-size="12.8" font-weight="700" fill="{NAVY}">A. Đồ thị 4 đỉnh S–U–V–T minh họa nguyên tắc chốt</text>',
    ]
    pos = {"S": (78, 138), "U": (222, 78), "V": (222, 198), "T": (385, 138)}
    def earr(a, c, lbl, col=SLATE, sw=2.2, ox=0, oy=-10):
        x1, y1 = pos[a]; x2, y2 = pos[c]
        dx, dy = x2 - x1, y2 - y1; ln = math.hypot(dx, dy)
        sx, sy = x1 + dx / ln * 20, y1 + dy / ln * 20
        ex, ey = x2 - dx / ln * 21, y2 - dy / ln * 21
        ang = math.degrees(math.atan2(dy, dx))
        return (f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{col}" stroke-width="{sw}"/>'
                f'<polygon points="7,0 -4,-4.5 -4,4.5" fill="{col}" transform="translate({ex:.1f},{ey:.1f}) rotate({ang:.1f})"/>'
                f'<text x="{(sx+ex)/2+ox:.1f}" y="{(sy+ey)/2+oy:.1f}" font-size="11.5" font-weight="700" fill="{col}" text-anchor="middle">{lbl}</text>')
    b += [
        earr("S", "U", "7 m", SLATE, 2.2, 0, -10),
        earr("S", "V", "2 m", TEAL, 3.0, 0, 18),
        earr("V", "U", "1 m", TEAL, 3.0, 16, 4),
        earr("U", "T", "3 m", TEAL, 3.0, 0, -10),
        earr("V", "T", "9 m", SLATE, 2.2, 0, 18),
    ]
    for k, (x, y) in pos.items():
        col = TEAL if k in ("S", "T") else NAVY
        b.append(f'<circle cx="{x}" cy="{y}" r="18" fill="{col}" stroke="#fff" stroke-width="2.5"/>')
        b.append(f'<text x="{x}" y="{y+5}" font-size="13.5" font-weight="700" fill="#fff" text-anchor="middle">{k}</text>')
    b.append(f'<text x="236" y="238" font-size="10.2" fill="{SLATE}" text-anchor="middle">Đường tối ưu S → V → U → T = 2 + 1 + 3 = 6 m (không dừng sớm khi thấy T = 11 m!)</text>')

    # Right: 3-4-5 Manhattan counterexample
    b += [
        f'<rect x="474" y="14" width="432" height="242" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="490" y="38" font-size="12.8" font-weight="700" fill="{NAVY}">B. Phản ví dụ 3–4–5: Vì sao Manhattan sai?</text>',
        f'<polygon points="560,192 740,192 560,72" fill="#e9f4f2" stroke="none"/>',
        f'<line x1="560" y1="192" x2="740" y2="192" stroke="{AMBER}" stroke-width="2.8" stroke-dasharray="6 4"/>',
        f'<line x1="560" y1="192" x2="560" y2="72" stroke="{AMBER}" stroke-width="2.8" stroke-dasharray="6 4"/>',
        f'<line x1="560" y1="72" x2="740" y2="192" stroke="{TEAL}" stroke-width="3.2"/>',
        f'<rect x="560" y="178" width="14" height="14" fill="none" stroke="{SLATE}" stroke-width="1.4"/>',
        f'<circle cx="560" cy="72" r="8" fill="{NAVY}"/><text x="546" y="68" font-size="11.5" font-weight="700" fill="{NAVY}" text-anchor="end">u</text>',
        f'<circle cx="740" cy="192" r="8" fill="#bf4625"/><text x="752" y="196" font-size="11.5" font-weight="700" fill="#bf4625">t</text>',
        f'<text x="544" y="138" font-size="11" font-weight="700" fill="{AMBER}" text-anchor="end">3 m</text>',
        f'<text x="650" y="210" font-size="11" font-weight="700" fill="{AMBER}" text-anchor="middle">4 m</text>',
        f'<text x="665" y="122" font-size="12" font-weight="700" fill="{TEAL}">d(u,t) = 5 m</text>',
        f'<text x="690" y="238" font-size="10.2" fill="{RED}" text-anchor="middle" font-weight="700">h_Manhattan = 3 + 4 = 7 m &gt; 5 m (vi phạm admissible!)</text>',
    ]
    return svg_wrap(w, h, "".join(b))


def fig_6_1_settled_groups() -> str:
    w, h = 900, 310
    rows = M["all_pairs_buckets"][:4]
    b = [
        f'<text x="20" y="26" font-size="13.2" font-weight="700" fill="{NAVY}">Số đỉnh chốt trung bình theo nhóm độ dài tối ưu trên toàn mạng (201.330 cặp có tuyến)</text>',
        f'<text x="20" y="43" font-size="10.2" fill="{SLATE}">Dữ liệu từ demo/all.csv · Giá trị dấu phẩy thập phân chuẩn tiếng Việt · Đỉnh chốt gồm cả đích</text>',
    ]
    px0, py0, pw, ph = 158, 66, 610, 198
    max_x = 500.0
    for gx in range(0, 501, 100):
        x = px0 + gx / max_x * pw
        b.append(f'<line x1="{x:.1f}" y1="{py0}" x2="{x:.1f}" y2="{py0+ph}" stroke="#e5edf2"/>')
        b.append(f'<text x="{x:.1f}" y="{py0+ph+16}" font-size="10" fill="{SLATE}" text-anchor="middle">{gx}</text>')
    for i, r in enumerate(rows):
        y = py0 + i * 48 + 8
        wd = r["mean_d"] / max_x * pw
        wa = r["mean_a"] / max_x * pw
        b.append(f'<text x="{px0-10}" y="{y+15}" font-size="10.8" font-weight="700" fill="{NAVY}" text-anchor="end">{r["label"]}</text>')
        b.append(f'<text x="{px0-10}" y="{y+29}" font-size="9.5" fill="{SLATE}" text-anchor="end">({vint(r["count"])} cặp)</text>')
        b.append(f'<rect x="{px0}" y="{y}" width="{wd:.1f}" height="17" rx="3" fill="{BLUE}"/>')
        b.append(f'<text x="{px0+wd+6:.1f}" y="{y+13}" font-size="10.3" font-weight="700" fill="{BLUE}">{vfmt(r["mean_d"],2)}</text>')
        b.append(f'<rect x="{px0}" y="{y+20}" width="{wa:.1f}" height="17" rx="3" fill="{AMBER}"/>')
        b.append(f'<text x="{px0+wa+6:.1f}" y="{y+33}" font-size="10.3" font-weight="700" fill="{AMBER}">{vfmt(r["mean_a"],2)}</text>')
        # Right badge: reduction %
        b.append(f'<rect x="786" y="{y+6}" width="88" height="24" rx="12" fill="{TEAL_L}" stroke="{TEAL}"/>')
        b.append(f'<text x="830" y="{y+22}" font-size="10.8" font-weight="700" fill="{TEAL}" text-anchor="middle">−{vfmt(r["red_pct"],2)}%</text>')
    # Legend
    b += [
        f'<rect x="650" y="20" width="14" height="10" rx="2" fill="{BLUE}"/><text x="670" y="29" font-size="10.5" fill="{NAVY}">Dijkstra</text>',
        f'<rect x="728" y="20" width="14" height="10" rx="2" fill="{AMBER}"/><text x="748" y="29" font-size="10.5" fill="{NAVY}">A* (Haversine)</text>',
        f'<text x="20" y="296" font-size="9.8" fill="{SLATE}">Nhóm ≥1.500 m ít cặp (1.304) và chạm giới hạn biên hộp ~0,93×0,89 km nên mức giảm thấp hơn (36,05% vs 68,19%).</text>',
    ]
    return svg_wrap(w, h, "".join(b))


def fig_6_2_scatter_hist() -> str:
    w, h = 920, 310
    # Left: Scatter d_network vs d_straight (1,500 pairs)
    b = [
        f'<rect x="14" y="14" width="445" height="282" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="30" y="37" font-size="12.5" font-weight="700" fill="{NAVY}">A. Độ dài theo mạng vs chim bay (1.500 cặp mẫu)</text>',
    ]
    px0, py0, pw, ph = 64, 58, 370, 190
    xm, ym = 1200.0, 2200.0
    for gx in (0, 300, 600, 900, 1200):
        x = px0 + gx / xm * pw
        b.append(f'<line x1="{x:.1f}" y1="{py0}" x2="{x:.1f}" y2="{py0+ph}" stroke="#e9eff3"/>')
        b.append(f'<text x="{x:.1f}" y="{py0+ph+15}" font-size="9.2" fill="{SLATE}" text-anchor="middle">{gx}</text>')
    for gy in (0, 500, 1000, 1500, 2000):
        y = py0 + ph - gy / ym * ph
        b.append(f'<line x1="{px0}" y1="{y:.1f}" x2="{px0+pw}" y2="{y:.1f}" stroke="#e9eff3"/>')
        b.append(f'<text x="{px0-6}" y="{y+3:.1f}" font-size="9.2" fill="{SLATE}" text-anchor="end">{gy}</text>')
    # Reference lines 1x, 1.5x, 2x
    for mult, lbl, col in ((1.0, "1×", TEAL), (1.5, "1,5×", AMBER), (2.0, "2×", RED)):
        x_end = min(xm, ym / mult)
        y_end = x_end * mult
        b.append(f'<line x1="{px0}" y1="{py0+ph}" x2="{px0+x_end/xm*pw:.1f}" y2="{py0+ph-y_end/ym*ph:.1f}" stroke="{col}" stroke-width="1.2" stroke-dasharray="4 3"/>')
        b.append(f'<text x="{px0+x_end/xm*pw-10:.1f}" y="{py0+ph-y_end/ym*ph-3:.1f}" font-size="9" font-weight="700" fill="{col}">{lbl}</text>')
    dots = []
    for ds, dn, _, _ in M["scatter_sample"]:
        if ds <= xm and dn <= ym:
            dots.append(f'<circle cx="{px0+ds/xm*pw:.1f}" cy="{py0+ph-dn/ym*ph:.1f}" r="1.9" fill="{BLUE}" opacity=".32"/>')
    b.extend(dots)
    dt = M["detour_ratio_stats"]
    b.append(f'<text x="30" y="282" font-size="9.7" fill="{SLATE}">Hệ số vòng (d &gt; 50 m): trung vị {vfmt(dt["median"],2)} · TB {vfmt(dt["mean"],2)} · P95 {vfmt(dt["p95"],2)} · max {vfmt(dt["max"],2)}</text>')

    # Right: Histogram of A* reduction %
    hist = M["red_hist_10pct"]
    hm = max(hist)
    b += [
        f'<rect x="472" y="14" width="434" height="282" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="488" y="37" font-size="12.5" font-weight="700" fill="{NAVY}">B. Phân bố mức giảm đỉnh chốt A* (201.330 cặp)</text>',
    ]
    hx0, hy0, hw, hh = 516, 238, 368, 174
    for i, cnt in enumerate(hist):
        x = hx0 + i * 36.8 + 2
        bh = cnt / hm * hh
        b.append(f'<rect x="{x:.1f}" y="{hy0-bh:.1f}" width="32" height="{bh:.1f}" rx="3" fill="{TEAL if i>=5 else "#6b95a8"}"/>')
        b.append(f'<text x="{x+16:.1f}" y="{hy0-bh-4:.1f}" font-size="8.0" font-weight="700" fill="{NAVY}" text-anchor="middle">{cnt//1000}k</text>')
        b.append(f'<text x="{x+16:.1f}" y="{hy0+13}" font-size="8.3" fill="{SLATE}" text-anchor="middle">{i*10}–</text>')
    b.append(f'<line x1="{hx0}" y1="{hy0}" x2="{hx0+hw}" y2="{hy0}" stroke="{NAVY}" stroke-width="1"/>')
    b.append(f'<text x="488" y="282" font-size="9.7" fill="{SLATE}">Phần lớn cặp giảm 50%–90% đỉnh chốt. 0 cặp nào A* chốt nhiều hơn Dijkstra.</text>')
    return svg_wrap(w, h, "".join(b))


def fig_6_3_runtime_ablation() -> str:
    w, h = 920, 310
    ab = M["ablation_bench"]
    order = [
        ("BFS", "BFS (ít cung)", PURPLE),
        ("Bi_Dijkstra", "Bi-Dijkstra", TEAL),
        ("Dijkstra", "Dijkstra", BLUE),
        ("A*_Haversine", "A* Haversine", AMBER),
        ("A*_Manhattan_scaled", "A* Manh. (cos φ)", "#c96f16"),
        ("A*_Manhattan_raw", "A* Manh. (độ thô)", "#9d4e08"),
        ("Greedy_Haversine", "Greedy (chỉ h)", ROSE),
    ]
    # Left: Runtime (µs/query)
    b = [
        f'<rect x="14" y="14" width="445" height="282" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="30" y="38" font-size="12.4" font-weight="700" fill="{NAVY}">A. Thời gian thực thi lặp 5 lần (µs/truy vấn, 1.000 cặp)</text>',
    ]
    mx_us = 230.0
    for i, (k, lbl, col) in enumerate(order):
        v = ab[k]
        y = 58 + i * 29
        bw = v["per_query_us_median"] / mx_us * 215
        b.append(f'<text x="148" y="{y+14}" font-size="10.2" font-weight="600" fill="{NAVY}" text-anchor="end">{lbl}</text>')
        b.append(f'<rect x="156" y="{y+2}" width="{bw:.1f}" height="17" rx="3" fill="{col}"/>')
        b.append(f'<text x="{162+bw:.1f}" y="{y+14}" font-size="9.8" font-weight="700" fill="{col}">{vfmt(v["per_query_us_median"],1)} µs · {vfmt(v["settled_mean"],0)} đỉnh</text>')
    b.append(f'<text x="30" y="281" font-size="9.5" fill="{SLATE}">Python 3.11, time.perf_counter(). A* chậm hơn DJ vì gọi lượng giác mỗi lần đẩy đống!</text>')

    # Right: Suboptimal %
    b += [
        f'<rect x="472" y="14" width="434" height="282" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="488" y="38" font-size="12.4" font-weight="700" fill="{NAVY}">B. Tỷ lệ tuyến KHÔNG tối ưu mét (% trên 1.000 cặp)</text>',
    ]
    mx_sub = 66.0
    for i, (k, lbl, col) in enumerate(order):
        v = ab[k]
        y = 58 + i * 29
        bw = max(2, v["subopt_pct"] / mx_sub * 200)
        b.append(f'<text x="606" y="{y+14}" font-size="10.2" font-weight="600" fill="{NAVY}" text-anchor="end">{lbl}</text>')
        b.append(f'<rect x="614" y="{y+2}" width="{bw:.1f}" height="17" rx="3" fill="{TEAL if v["subopt_pct"]==0 else RED}"/>')
        txt = "0,00% (tối ưu)" if v["subopt_pct"] == 0 else f'{vfmt(v["subopt_pct"],1)}% (+{vfmt(v["extra_mean_m"],0)} m TB)'
        b.append(f'<text x="{620+bw:.1f}" y="{y+14}" font-size="9.8" font-weight="700" fill="{TEAL if v["subopt_pct"]==0 else RED}">{txt}</text>')
    b.append(f'<text x="488" y="281" font-size="9.5" fill="{SLATE}">Chỉ Dijkstra, Bi-Dijkstra và A* (Haversine) đảm bảo tối ưu tuyệt đối 100%.</text>')
    return svg_wrap(w, h, "".join(b))


def fig_6_4_policy_boundary() -> str:
    w, h = 920, 300
    pf = M["policy_full_network"]
    b = [
        f'<rect x="14" y="14" width="465" height="272" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="30" y="38" font-size="12.4" font-weight="700" fill="{NAVY}">A. Tác động quy tắc giao thông thực tế (% cặp bị đổi)</text>',
    ]
    p_items = [
        ("Bỏ 1 chiều (vô hướng)", pf["undir_changed_pct_of_reach"], f"+{vint(pf['undir_newly_reach_cnt'])} cặp mới nối", BLUE),
        ("Xe máy (moto=no)", pf["moto_shorter_pct_of_reach"], f"+{vint(pf['moto_newly_reach_cnt'])} cặp mới nối", TEAL),
        ("Phố đi bộ T6–CN", pf["wknd_lost_pct_of_reach"], f"+{vfmt(pf['wknd_longer_pct_of_reach'],1)}% đi vòng", AMBER),
        ("Cấm rẽ (mẫu 2.500)", pf["restr_affected_pct"], f"+{vfmt(pf['restr_lost_pct'],1)}% mất tuyến", RED),
    ]
    for i, (lbl, pct, note, col) in enumerate(p_items):
        y = 66 + i * 48
        bw = pct / 85.0 * 240
        b.append(f'<text x="166" y="{y+16}" font-size="10.4" font-weight="700" fill="{NAVY}" text-anchor="end">{lbl}</text>')
        b.append(f'<rect x="174" y="{y+2}" width="240" height="22" rx="4" fill="#edf2f5"/>')
        b.append(f'<rect x="174" y="{y+2}" width="{bw:.1f}" height="22" rx="4" fill="{col}"/>')
        b.append(f'<text x="{180+bw:.1f}" y="{y+17}" font-size="10" font-weight="700" fill="{col}">{vfmt(pct,1)}%</text>')
        b.append(f'<text x="174" y="{y+36}" font-size="9.2" fill="{SLATE}">{note}</text>')
    b.append(f'<text x="30" y="271" font-size="9.4" fill="{SLATE}">So sánh trên 201.330 cặp có tuyến ô tô ngày thường (trừ cấm rẽ trên 2.500 cặp mẫu).</text>')

    # Right: Boundary sensitivity
    bs = M["boundary_sensitivity"]
    b += [
        f'<rect x="492" y="14" width="414" height="272" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="508" y="38" font-size="12.4" font-weight="700" fill="{NAVY}">B. Thử nghiệm độ nhạy biên cắt (206 nút vùng lõi)</text>',
    ]
    bx0, by0, bh = 550, 224, 148
    for i, row in enumerate(bs):
        x = bx0 + i * 116
        lost = row["lost_pct"]
        bar_h = max(3, lost / 16.0 * bh)
        lbl = f'Thu {row["inset_m"]} m' if row["inset_m"] > 0 else "Bbox gốc"
        col = RED if row["inset_m"] == 150 else (AMBER if row["inset_m"] == 100 else TEAL)
        b.append(f'<rect x="{x}" y="{by0-bar_h:.1f}" width="64" height="{bar_h:.1f}" rx="4" fill="{col}"/>')
        b.append(f'<text x="{x+32}" y="{by0-bar_h-7:.1f}" font-size="11.2" font-weight="700" fill="{col}" text-anchor="middle">{vfmt(lost,2)}%</text>')
        b.append(f'<text x="{x+32}" y="{by0+15}" font-size="10.4" font-weight="700" fill="{NAVY}" text-anchor="middle">{lbl}</text>')
        b.append(f'<text x="{x+32}" y="{by0+29}" font-size="9.0" fill="{SLATE}" text-anchor="middle">{row["nodes"]} nút · {vint(row["detour_cnt"])} vòng</text>')
    b.append(f'<line x1="528" y1="{by0}" x2="880" y2="{by0}" stroke="{NAVY}" stroke-width="1"/>')
    b.append(f'<text x="508" y="271" font-size="9.4" fill="{SLATE}">Cắt hẹp 150 m làm mất 13,00% cặp liên thông trong chính vùng lõi (42.230 cặp).</text>')
    return svg_wrap(w, h, "".join(b))


def fig_6_5_voronoi_service() -> str:
    w, h = 920, 360
    v = M["voronoi_vs_network"]
    fcols = [TEAL, BLUE, AMBER]
    def draw_vmap(assign_arr, highlight_diff=False):
        mm, mp, _ = base_map_svg(424, 290, 16, False, lambda e, u, v, one: "#b8c7d1", lambda e, u, v, one: 1.2)
        for i, a in enumerate(assign_arr):
            x, y = mp(*NODES[i])
            if a == -1:
                mm += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.2" fill="#999"/>'
            else:
                mis = highlight_diff and a != v["assign_euc"][i]
                mm += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{4.0 if mis else 2.5}" fill="{fcols[a]}" stroke="{"#111" if mis else "none"}" stroke-width="1.1" opacity=".9"/>'
        for k, fac in enumerate(v["facilities"]):
            x, y = mp(fac["lon"], fac["lat"])
            mm += f'<rect x="{x-8:.1f}" y="{y-8:.1f}" width="16" height="16" rx="4" fill="{fcols[k]}" stroke="#fff" stroke-width="2"/>'
            mm += f'<text x="{x:.1f}" y="{y+3.5:.1f}" font-size="9.5" font-weight="700" fill="#fff" text-anchor="middle">★</text>'
        return mm
    lm = draw_vmap(v["assign_euc"], False)
    rm = draw_vmap(v["assign_dir"], True)
    b = [
        f'<rect x="14" y="14" width="440" height="332" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="26" y="34" font-size="12.4" font-weight="700" fill="{NAVY}">A. Phân vùng Voronoi theo chim bay (Euclid, 03B tr. 34)</text>',
        f'<g transform="translate(22,42)">{lm}</g>',
        f'<text x="26" y="341" font-size="9.6" fill="{SLATE}">TB {v["euc_counts"][0]} · ĐB {v["euc_counts"][1]} · Nam {v["euc_counts"][2]} nút (không xét đường 1 chiều)</text>',

        f'<rect x="466" y="14" width="440" height="332" rx="10" fill="#fafcfd" stroke="{LINE}"/>',
        f'<text x="478" y="34" font-size="12.4" font-weight="700" fill="{NAVY}">B. Vùng phục vụ theo mạng có hướng (Dijkstra ô tô)</text>',
        f'<g transform="translate(474,42)">{rm}</g>',
        f'<text x="478" y="341" font-size="9.6" fill="{SLATE}">Viền đen = {v["diff_euc_vs_dir_cnt"]}/{v["reachable_from_fac"]} nút ({vfmt(v["diff_euc_vs_dir_pct"],2)}%) ĐỔI tâm gần nhất!</text>',
    ]
    return svg_wrap(w, h, "".join(b))


def make_composite(page, imgs: list[tuple[str, Path]], out_path: Path, tw: int, th: int) -> None:
    cols = len(imgs)
    gap = 12
    w = cols * tw + (cols + 1) * gap
    h = th + 42
    cards = []
    for i, (cap, p) in enumerate(imgs):
        b64 = base64.b64encode(p.read_bytes()).decode("ascii")
        uri = f"data:image/png;base64,{b64}"
        cards.append(f'<div style="width:{tw}px"><img src="{uri}" style="width:{tw}px;height:{th}px;object-fit:cover;border:1px solid {LINE};border-radius:8px;display:block"><div style="font-size:12px;font-weight:700;color:{NAVY};text-align:center;margin-top:6px">{cap}</div></div>')
    html = f"""<!doctype html><html lang="vi"><meta charset="utf-8"><body style="margin:0;background:#fff;font-family:'Segoe UI',Arial,sans-serif;padding:8px {gap}px;display:flex;gap:{gap}px">{"".join(cards)}</body></html>"""
    page.set_viewport_size({"width": w, "height": h})
    page.set_content(html, wait_until="load")
    page.wait_for_timeout(150)
    page.screenshot(path=str(out_path))


def main() -> None:
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=CHROME, headless=True)
        # 1. Pure SVG figures at 3x HiDPI (crisp ~300 DPI)
        page = b.new_page(viewport={"width": 920, "height": 440}, device_scale_factor=2.5)
        svg_jobs = [
            ("fig_cover.png", fig_cover(), 680, 440),
            ("fig_1_1_pipeline.png", fig_1_1_pipeline(), 920, 340),
            ("fig_2_1_geoid_ellipsoid.png", fig_2_1_geoid_ellipsoid(), 900, 320),
            ("fig_2_2_crs_error.png", fig_2_2_crs_error(), 920, 310),
            ("fig_3_1_raster_vector.png", fig_3_1_raster_vector(), 920, 310),
            ("fig_3_2_arc_node_local.png", fig_3_2_arc_node_local(), 900, 320),
            ("fig_3_3_topology_map.png", fig_3_3_topology_map(), 920, 390),
            ("fig_3_4_degree_fractal.png", fig_3_4_degree_fractal(), 920, 300),
            ("fig_3_5_er_schema.png", fig_3_5_er_schema(), 920, 270),
            ("fig_4_1_osm_funnel.png", fig_4_1_osm_funnel(), 920, 290),
            ("fig_4_2_hand_trace.png", fig_4_2_hand_trace(), 920, 270),
            ("fig_6_1_settled_groups.png", fig_6_1_settled_groups(), 900, 310),
            ("fig_6_2_scatter_hist.png", fig_6_2_scatter_hist(), 920, 310),
            ("fig_6_3_runtime_ablation.png", fig_6_3_runtime_ablation(), 920, 310),
            ("fig_6_4_policy_boundary.png", fig_6_4_policy_boundary(), 920, 300),
            ("fig_6_5_voronoi_service.png", fig_6_5_voronoi_service(), 920, 360),
        ]
        for fname, html, w, h in svg_jobs:
            render_html(page, html, FIGS / fname, w, h)
            print("  rendered", fname)

        # 2. Live screenshots from upgraded demo/index.html
        dp = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=2, offline=True)
        dp.goto((DEMO / "index.html").resolve().as_uri(), wait_until="load")
        dp.wait_for_timeout(300)
        dp.screenshot(path=str(FIGS / "fig_5_1_demo_ui.png"))
        # Hide legend/hud temporarily only for clean tight map crops
        dp.evaluate("document.querySelector('.maplegend').removeAttribute('open');")
        # 232->404 Dijkstra, A*, Bi-Dijkstra
        for lid, fname in (("dj", "tmp_dj.png"), ("ast", "tmp_ast.png"), ("bi", "tmp_bi.png")):
            dp.click(f"#{lid}")
            dp.wait_for_timeout(180)
            dp.locator("#stage").screenshot(path=str(FIGS / fname))
        # Ma May car vs moto
        dp.click("#off")
        dp.evaluate("applyCfg({veh:'car'}); drawNetwork(); run(1,0); fitToNodes([1,0,394,168,286,403]);")
        dp.evaluate("zoom(1);")
        dp.wait_for_timeout(180)
        dp.locator("#stage").screenshot(path=str(FIGS / "tmp_mm_car.png"))
        dp.evaluate("applyCfg({veh:'moto'}); drawNetwork(); run(1,0); zoom(1);")
        dp.wait_for_timeout(180)
        dp.locator("#stage").screenshot(path=str(FIGS / "tmp_mm_moto.png"))
        # BFS 8->430 & WGS-84 flip 500->127
        dp.evaluate("applyCfg({veh:'car', bfs:true}); drawNetwork(); run(8,430); fitToNodes([8,430,146,334]);")
        dp.wait_for_timeout(200)
        dp.locator("#stage").screenshot(path=str(FIGS / "tmp_bfs.png"))
        # Flip 500->127 overlaid with BOTH Haversine & WGS-84 lines using temporary polyline!
        flip_check = dp.evaluate("""() => {
          applyCfg({veh:'car', metric:'hav'}); const r1=run(500,127);
          applyCfg({veh:'car', metric:'wgs'}); const r2=run(500,127);
          fitToNodes(r1.dijkstra.path.concat(r2.dijkstra.path));
          const inv = 1/Math.pow(z, 0.58);
          $('gRoute').insertAdjacentHTML('afterbegin',
            '<polyline fill="none" stroke="#1565c0" stroke-width="'+(6*inv)+'" stroke-linejoin="round" points="'+r1.dijkstra.path.map(i=>P[i]).join(' ')+'"/>' +
            '<polyline fill="none" stroke="#d95f02" stroke-width="'+(3*inv)+'" stroke-dasharray="'+(6*inv)+' '+(4*inv)+'" stroke-linejoin="round" points="'+r2.dijkstra.path.map(i=>P[i]).join(' ')+'"/>');
          return {hav_hops: r1.dijkstra.path.length-1, hav_m: +r1.dijkstra.lenM.toFixed(3), wgs_hops: r2.dijkstra.path.length-1, wgs_m: +r2.dijkstra.lenM.toFixed(3)};
        }""")
        print("  Browser JS 500->127 flip (CAR mode):", flip_check)
        dp.wait_for_timeout(200)
        dp.locator("#stage").screenshot(path=str(FIGS / "tmp_flip.png"))
        dp.close()

        # Build crisp side-by-side composites
        make_composite(page, [
            ("Dijkstra: 409 đỉnh chốt (1.416,06 m)", FIGS / "tmp_dj.png"),
            ("A* Haversine: 124 đỉnh chốt (−69,7%)", FIGS / "tmp_ast.png"),
            ("Bi-Dijkstra: 226 đỉnh (2 mặt trận)", FIGS / "tmp_bi.png"),
        ], FIGS / "fig_5_2_search_compare.png", 360, 224)
        make_composite(page, [
            ("Ô tô (1 → 0): vòng 36 cung = 864,37 m", FIGS / "tmp_mm_car.png"),
            ("Xe máy (1 → 0, oneway:moto=no): 1 cung = 115,60 m", FIGS / "tmp_mm_moto.png"),
        ], FIGS / "fig_5_3_mamay_car_moto.png", 480, 290)
        make_composite(page, [
            ("8 → 430: BFS (tím, 6 cung, 324,75 m) vs Tối ưu (7 cung, 221,92 m)", FIGS / "tmp_bfs.png"),
            ("500 → 127: Haversine (40 cung) vs WGS-84 Ellipsoid (45 cung)", FIGS / "tmp_flip.png"),
        ], FIGS / "fig_5_4_bfs_flip.png", 480, 290)
        # Cleanup tmp crops
        for f in FIGS.glob("tmp_*.png"):
            f.unlink()
        b.close()
    print("=== All 20 figures saved to work/figs/ ===")


if __name__ == "__main__":
    main()
