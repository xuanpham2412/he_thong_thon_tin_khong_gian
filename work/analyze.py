"""Phân tích định lượng toàn diện mạng đường Phố cổ Hà Nội (single source of truth -> work/metrics.json).

Tái lập hoàn toàn ngoại tuyến từ demo/map.osm và demo/data.js (không dùng exec(), không hardcode số liệu).
"""
from __future__ import annotations

import csv
import hashlib
import heapq
import json
import math
import os
import platform
import random
import statistics as st
import sys
import time
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "demo"
WORK = ROOT / "work"
sys.path.insert(0, str(DEMO))
import trich  # noqa: E402
import networkx as nx  # noqa: E402


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def wgs84_to_tm(lon_deg: float, lat_deg: float, lon0_deg: float = 105.0, k0: float = 0.9996, fe: float = 500000.0) -> tuple[float, float]:
    """Chuyển đổi (lon, lat) WGS-84 sang tọa độ phẳng Transverse Mercator (UTM 48N / VN-2000 3°)."""
    a = trich.WGS84_A
    f = trich.WGS84_F
    e2 = 2 * f - f * f
    ep2 = e2 / (1 - e2)
    phi = math.radians(lat_deg)
    lam = math.radians(lon_deg - lon0_deg)
    sinp, cosp, tanp = math.sin(phi), math.cos(phi), math.tan(phi)
    N = a / math.sqrt(1 - e2 * sinp * sinp)
    T = tanp * tanp
    C = ep2 * cosp * cosp
    A = cosp * lam
    M = a * (
        (1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256) * phi
        - (3 * e2 / 8 + 3 * e2 ** 2 / 32 + 45 * e2 ** 3 / 1024) * math.sin(2 * phi)
        + (15 * e2 ** 2 / 256 + 45 * e2 ** 3 / 1024) * math.sin(4 * phi)
        - (35 * e2 ** 3 / 3072) * math.sin(6 * phi)
    )
    E = fe + k0 * N * (A + (1 - T + C) * A ** 3 / 6 + (5 - 18 * T + T * T + 72 * C - 58 * ep2) * A ** 5 / 120)
    North = k0 * (M + N * tanp * (A ** 2 / 2 + (5 - T + 9 * C + 4 * C * C) * A ** 4 / 24 + (61 - 58 * T + T * T + 600 * C - 330 * ep2) * A ** 6 / 720))
    return E, North


def equirect_m(p1, p2, lat0_deg=21.035) -> float:
    dx = (p2[0] - p1[0]) * 111319.49079327357 * math.cos(math.radians(lat0_deg))
    dy = (p2[1] - p1[1]) * 110716.0  # local meridional ~110.716 km/deg at 21 deg
    return math.hypot(dx, dy)


def manhattan_scaled_m(p1, p2, lat0_deg=21.035) -> float:
    r = trich.R_EARTH
    dy = abs(math.radians(p2[1] - p1[1])) * r
    dx = abs(math.radians(p2[0] - p1[0])) * r * math.cos(math.radians(lat0_deg))
    return dx + dy


def manhattan_raw_m(p1, p2) -> float:
    r = trich.R_EARTH
    return (abs(math.radians(p2[1] - p1[1])) + abs(math.radians(p2[0] - p1[0]))) * r


def euclid_deg(p1, p2) -> float:
    return math.hypot(p2[0] - p1[0], p2[1] - p1[1])


def dp_simplify_idx(pts_xy: list[tuple[float, float]], eps: float) -> list[int]:
    if len(pts_xy) <= 2 or eps <= 0:
        return list(range(len(pts_xy)))
    keep = [False] * len(pts_xy)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts_xy) - 1)]
    while stack:
        a, b = stack.pop()
        x1, y1 = pts_xy[a]
        x2, y2 = pts_xy[b]
        dx, dy = x2 - x1, y2 - y1
        denom = math.hypot(dx, dy)
        max_d = -1.0
        idx = -1
        for k in range(a + 1, b):
            px, py = pts_xy[k]
            if denom == 0:
                d = math.hypot(px - x1, py - y1)
            else:
                d = abs(dy * px - dx * py + x2 * y1 - y2 * x1) / denom
            if d > max_d:
                max_d = d
                idx = k
        if max_d > eps and idx != -1:
            keep[idx] = True
            stack.append((a, idx))
            stack.append((idx, b))
    return [i for i, v in enumerate(keep) if v]


def solve_graph(adj, n, s, t, h_fn=None, mode="dijkstra"):
    """mode: 'dijkstra', 'astar', 'greedy'"""
    if s == t:
        return 0.0, [s], 1, 1, 1, 0, 0
    done = [False] * n
    dist = [math.inf] * n
    prev = [-1] * n
    dist[s] = 0.0
    h0 = h_fn(s, t) if (h_fn and mode != "dijkstra") else 0.0
    pq = [(h0, s)]
    pushes = 1
    pops = 0
    stale = 0
    relax_ok = 0
    settled = 0
    while pq:
        _, u = heapq.heappop(pq)
        pops += 1
        if done[u]:
            stale += 1
            continue
        done[u] = True
        settled += 1
        if u == t:
            break
        du = dist[u]
        for v, w in adj[u]:
            if done[v]:
                continue
            nd = du + w
            if nd < dist[v]:
                dist[v] = nd
                prev[v] = u
                relax_ok += 1
                if mode == "dijkstra":
                    prio = nd
                elif mode == "astar":
                    prio = nd + h_fn(v, t)
                else:
                    prio = h_fn(v, t)
                heapq.heappush(pq, (prio, v))
                pushes += 1
    if not done[t]:
        return math.inf, [], settled, pushes, pops, stale, relax_ok
    path = []
    cur = t
    while cur != -1:
        path.append(cur)
        cur = prev[cur]
    path.reverse()
    return dist[t], path, settled, pushes, pops, stale, relax_ok


def solve_bidijkstra(adj, radj, n, s, t):
    if s == t:
        return 0.0, [s], 1, 1, 1, 0, 0
    df = [math.inf] * n
    db = [math.inf] * n
    pf = [-1] * n
    pb = [-1] * n
    cf = [False] * n
    cb = [False] * n
    df[s] = 0.0
    db[t] = 0.0
    qf = [(0.0, s)]
    qb = [(0.0, t)]
    pushes = 2
    pops = 0
    stale = 0
    relax_ok = 0
    settled = 0
    best = math.inf
    meet = -1
    while qf and qb:
        if qf[0][0] + qb[0][0] >= best:
            break
        if qf[0][0] <= qb[0][0]:
            du, u = heapq.heappop(qf)
            pops += 1
            if cf[u]:
                stale += 1
                continue
            cf[u] = True
            settled += 1
            if cb[u] and df[u] + db[u] < best:
                best = df[u] + db[u]
                meet = u
            for v, w in adj[u]:
                nd = du + w
                if nd < df[v]:
                    df[v] = nd
                    pf[v] = u
                    relax_ok += 1
                    heapq.heappush(qf, (nd, v))
                    pushes += 1
                    if cb[v] and nd + db[v] < best:
                        best = nd + db[v]
                        meet = v
        else:
            du, u = heapq.heappop(qb)
            pops += 1
            if cb[u]:
                stale += 1
                continue
            cb[u] = True
            settled += 1
            if cf[u] and df[u] + db[u] < best:
                best = df[u] + db[u]
                meet = u
            for v, w in radj[u]:
                nd = du + w
                if nd < db[v]:
                    db[v] = nd
                    pb[v] = u
                    relax_ok += 1
                    heapq.heappush(qb, (nd, v))
                    pushes += 1
                    if cf[v] and df[v] + nd < best:
                        best = df[v] + nd
                        meet = v
    if meet == -1 or math.isinf(best):
        return math.inf, [], settled, pushes, pops, stale, relax_ok
    p1 = []
    cur = meet
    while cur != -1:
        p1.append(cur)
        cur = pf[cur]
    p1.reverse()
    p2 = []
    cur = pb[meet]
    while cur != -1:
        p2.append(cur)
        cur = pb[cur]
    return best, p1 + p2, settled, pushes, pops, stale, relax_ok


def solve_bfs(adj, n, s, t):
    if s == t:
        return 0.0, [s], 1, 0
    seen = [False] * n
    prev = [-1] * n
    seen[s] = True
    q = deque([s])
    settled = 0
    found = False
    while q:
        u = q.popleft()
        settled += 1
        if u == t:
            found = True
            break
        for v, _ in adj[u]:
            if not seen[v]:
                seen[v] = True
                prev[v] = u
                q.append(v)
    if not found:
        return math.inf, [], settled, 0
    path = []
    cur = t
    while cur != -1:
        path.append(cur)
        cur = prev[cur]
    path.reverse()
    wmap = {}
    for i in range(len(path) - 1):
        u, v = path[i], path[i + 1]
        w = min(wt for x, wt in adj[u] if x == v)
        wmap[i] = w
    return sum(wmap.values()), path, settled, len(path) - 1


def solve_edge_based_restr(adj_car, n, s, t, forbid_triples):
    """Dijkstra trên cặp trạng thái (u_prev, v) để áp dụng đúng cấm rẽ 3 nút (from, via, to)."""
    if s == t:
        return 0.0, [s], 1
    # State = (prev_node, cur_node); start = (-1, s)
    dist = {(-1, s): 0.0}
    prev = {}
    done = set()
    pq = [(0.0, -1, s)]
    settled = 0
    end_state = None
    while pq:
        d, pu, u = heapq.heappop(pq)
        st_k = (pu, u)
        if st_k in done:
            continue
        done.add(st_k)
        settled += 1
        if u == t:
            end_state = st_k
            break
        for v, w in adj_car[u]:
            if pu != -1 and (pu, u, v) in forbid_triples:
                continue
            nst = (u, v)
            nd = d + w
            if nd < dist.get(nst, math.inf):
                dist[nst] = nd
                prev[nst] = st_k
                heapq.heappush(pq, (nd, u, v))
    if end_state is None:
        return math.inf, [], settled
    path = []
    cur = end_state
    while cur in prev:
        path.append(cur[1])
        cur = prev[cur]
    path.append(s)
    path.reverse()
    return dist[end_state], path, settled


def rasterize_benchmark(nodes, edges, bbox, res_list=(20.0, 10.0, 5.0, 2.0), pairs=((232, 404), (0, 1), (8, 430))):
    """Raster hóa mạng đường thật của Phố cổ Hà Nội để đối chứng Freeman 4 vs 8 hướng (HTTTKG-04A tr.14, 19-22)."""
    minlon, minlat, maxlon, maxlat = bbox
    lat_mid = (minlat + maxlat) / 2.0
    w_m = trich.haversine_m((minlon, lat_mid), (maxlon, lat_mid))
    h_m = trich.haversine_m(((minlon + maxlon) / 2.0, minlat), ((minlon + maxlon) / 2.0, maxlat))

    def to_xy(p):
        return (
            (p[0] - minlon) / (maxlon - minlon) * w_m,
            (maxlat - p[1]) / (maxlat - minlat) * h_m,
        )

    pts_xy = [to_xy(p) for p in nodes]
    results = []
    for res in res_list:
        cols = int(math.ceil(w_m / res)) + 1
        rows = int(math.ceil(h_m / res)) + 1
        grid = bytearray(rows * cols)
        for u, v, _, _ in edges:
            x0, y0 = pts_xy[u]
            x1, y1 = pts_xy[v]
            dist = math.hypot(x1 - x0, y1 - y0)
            steps = max(1, int(math.ceil(dist / (res * 0.4))))
            for k in range(steps + 1):
                t = k / steps
                x = x0 + (x1 - x0) * t
                y = y0 + (y1 - y0) * t
                c = min(cols - 1, max(0, int(x / res)))
                r = min(rows - 1, max(0, int(y / res)))
                grid[r * cols + c] = 1
        road_cells = sum(grid)
        total_cells = rows * cols
        # Dijkstra on raster for pair 232->404 (4-dir vs 8-dir)
        pair_metrics = {}
        if res >= 5.0:
            for (s, t) in pairs:
                sx, sy = pts_xy[s]
                tx, ty = pts_xy[t]
                sr, sc = min(rows - 1, max(0, int(sy / res))), min(cols - 1, max(0, int(sx / res)))
                tr, tc = min(rows - 1, max(0, int(ty / res))), min(cols - 1, max(0, int(tx / res)))
                for mode, nbrs in (
                    ("rook4", [(-1, 0, res), (1, 0, res), (0, -1, res), (0, 1, res)]),
                    ("queen8", [(-1, 0, res), (1, 0, res), (0, -1, res), (0, 1, res), (-1, -1, res * math.sqrt(2)), (-1, 1, res * math.sqrt(2)), (1, -1, res * math.sqrt(2)), (1, 1, res * math.sqrt(2))]),
                ):
                    sid = sr * cols + sc
                    tid = tr * cols + tc
                    dmap = {sid: 0.0}
                    pq = [(0.0, sr, sc)]
                    ans = math.inf
                    while pq:
                        du, r, c = heapq.heappop(pq)
                        uid = r * cols + c
                        if du > dmap.get(uid, math.inf):
                            continue
                        if uid == tid:
                            ans = du
                            break
                        for dr, dc, w in nbrs:
                            nr, nc = r + dr, c + dc
                            if 0 <= nr < rows and 0 <= nc < cols:
                                nid = nr * cols + nc
                                if grid[nid] == 1:
                                    nd = du + w
                                    if nd < dmap.get(nid, math.inf):
                                        dmap[nid] = nd
                                        heapq.heappush(pq, (nd, nr, nc))
                    pair_metrics[f"{s}->{t}_{mode}"] = round(ans, 2) if not math.isinf(ans) else None
        results.append({
            "res_m": res,
            "cols": cols,
            "rows": rows,
            "total_cells": total_cells,
            "road_cells": road_cells,
            "raw_1byte_kb": round(total_cells / 1024.0, 2),
            "pair_lengths": pair_metrics,
        })
    return results


def main() -> None:
    t0 = time.perf_counter()
    print("=== Running comprehensive GIS analysis ===")

    # 1. Load data.js (ground truth produced by trich.py)
    raw_js = (DEMO / "data.js").read_text(encoding="utf-8").strip()
    net = json.loads(raw_js[len("window.NET="):-1])
    nodes = [tuple(p) for p in net["nodes"]]
    edges = net["edges"]
    node_meta = net["nodeMeta"]
    edge_meta = net["edgeMeta"]
    restrs = net["restrictions"]
    meta = net["meta"]
    bbox = tuple(meta["bbox"])
    n = len(nodes)
    m = len(edges)

    # Hardware/software environment
    env = {
        "os": platform.platform(),
        "machine": platform.machine(),
        "cpu_count": os.cpu_count(),
        "python": platform.python_version(),
        "networkx": nx.__version__,
        "map_osm_sha256": sha256_file(DEMO / "map.osm"),
        "map_osm_bytes": (DEMO / "map.osm").stat().st_size,
        "data_js_sha256": sha256_file(DEMO / "data.js"),
        "data_js_bytes": (DEMO / "data.js").stat().st_size,
    }
    try:
        import subprocess
        cpu_name = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty Name)"],
            text=True, timeout=8,
        ).strip()
        ram_gb = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", "[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB,1)"],
            text=True, timeout=8,
        ).strip()
        env["cpu_name"] = cpu_name
        env["ram_gb"] = float(ram_gb)
    except Exception:
        pass

    # Build adjacency lists
    adj_car_hav = [[] for _ in range(n)]
    radj_car_hav = [[] for _ in range(n)]
    adj_car_wgs = [[] for _ in range(n)]
    adj_car_utm = [[] for _ in range(n)]
    adj_car_vn2k = [[] for _ in range(n)]
    adj_car_deg = [[] for _ in range(n)]
    adj_car_time = [[] for _ in range(n)]
    adj_moto_hav = [[] for _ in range(n)]
    adj_wknd_hav = [[] for _ in range(n)]
    adj_undir_hav = [[] for _ in range(n)]

    nodes_utm = [wgs84_to_tm(p[0], p[1], 105.0, 0.9996, 500000.0) for p in nodes]
    nodes_vn2k = [wgs84_to_tm(p[0], p[1], 105.0, 0.9999, 500000.0) for p in nodes]

    g_car = nx.DiGraph()
    g_undir = nx.Graph()
    g_moto = nx.DiGraph()
    g_wknd = nx.DiGraph()
    g_time = nx.DiGraph()

    seg_diffs_hav_wgs = []
    seg_diffs_hav_utm = []
    seg_diffs_hav_vn2k = []
    seg_diffs_hav_eq = []
    seg_diffs_rel_wgs = []

    for eidx, (u, v, name, one_car) in enumerate(edges):
        em = edge_meta[eidx]
        w_hav = em[9]
        w_wgs = em[10]
        w_utm = math.hypot(nodes_utm[v][0] - nodes_utm[u][0], nodes_utm[v][1] - nodes_utm[u][1])
        w_vn2k = math.hypot(nodes_vn2k[v][0] - nodes_vn2k[u][0], nodes_vn2k[v][1] - nodes_vn2k[u][1])
        w_eq = equirect_m(nodes[u], nodes[v])
        w_deg = euclid_deg(nodes[u], nodes[v])
        spd_mps = em[2] / 3.6
        w_time = w_hav / spd_mps
        one_moto = em[4] == 1
        wk_closed = em[6] == 1

        seg_diffs_hav_wgs.append(w_hav - w_wgs)
        seg_diffs_hav_utm.append(w_hav - w_utm)
        seg_diffs_hav_vn2k.append(w_hav - w_vn2k)
        seg_diffs_hav_eq.append(w_hav - w_eq)
        if w_wgs > 0:
            seg_diffs_rel_wgs.append(abs(w_hav - w_wgs) / w_wgs * 100.0)

        for du, dv in ((u, v),) if one_car else ((u, v), (v, u)):
            adj_car_hav[du].append((dv, w_hav))
            radj_car_hav[dv].append((du, w_hav))
            adj_car_wgs[du].append((dv, w_wgs))
            adj_car_utm[du].append((dv, w_utm))
            adj_car_vn2k[du].append((dv, w_vn2k))
            adj_car_deg[du].append((dv, w_deg))
            adj_car_time[du].append((dv, w_time))
            g_car.add_edge(du, dv, weight=w_hav)
            g_time.add_edge(du, dv, weight=w_time)
            if not wk_closed:
                adj_wknd_hav[du].append((dv, w_hav))
                g_wknd.add_edge(du, dv, weight=w_hav)

        for du, dv in ((u, v),) if one_moto else ((u, v), (v, u)):
            adj_moto_hav[du].append((dv, w_hav))
            g_moto.add_edge(du, dv, weight=w_hav)

        adj_undir_hav[u].append((v, w_hav))
        adj_undir_hav[v].append((u, w_hav))
        g_undir.add_edge(u, v, weight=w_hav)

    # 2. Graph topology summary
    deg_hist = Counter(nm[3] for nm in node_meta)
    wcc_sizes = sorted((len(c) for c in nx.weakly_connected_components(g_car)), reverse=True)
    scc_sizes = sorted((len(c) for c in nx.strongly_connected_components(g_car)), reverse=True)
    in_zero = sum(1 for nm in node_meta if nm[1] == 0)
    out_zero = sum(1 for nm in node_meta if nm[2] == 0)
    seg_lens = [em[9] for em in edge_meta]

    # Sample signed Arc-Node table around nodes 0 and 1 (HTTTKG-04B p.23)
    local_chains = []
    for eidx, (u, v, name, one) in enumerate(edges):
        if u in (0, 1) or v in (0, 1):
            local_chains.append({
                "chain_id": eidx + 1,
                "way_id": edge_meta[eidx][0],
                "u": u, "v": v, "name": name,
                "one_car": one, "one_moto": edge_meta[eidx][4] == 1,
                "len_m": round(edge_meta[eidx][9], 2),
                "spd_kmh": edge_meta[eidx][2],
            })
    local_nodes_signed = {}
    for nid in (0, 1):
        inc = []
        for eidx, (u, v, _, one) in enumerate(edges):
            cid = eidx + 1
            if u == nid:
                inc.append(f"-{cid}")
            if v == nid:
                inc.append(f"+{cid}")
            if not one:
                if v == nid:
                    inc.append(f"-{cid}")
                if u == nid:
                    inc.append(f"+{cid}")
        local_nodes_signed[str(nid)] = {
            "osm_id": node_meta[nid][0],
            "lon": nodes[nid][0], "lat": nodes[nid][1],
            "utm_e": round(nodes_utm[nid][0], 2), "utm_n": round(nodes_utm[nid][1], 2),
            "vn2k_e": round(nodes_vn2k[nid][0], 2), "vn2k_n": round(nodes_vn2k[nid][1], 2),
            "signed_chains": inc,
        }

    # Check simplified topology graph count (contracting degree-2 pure shape + same-attr joins)
    kept_topo_nodes = sum(1 for nm in node_meta if nm[4] not in (1, 2))
    kept_topo_strict = sum(1 for nm in node_meta if nm[4] != 1)

    topology = {
        "nodes": n,
        "segments": m,
        "one_car": sum(1 for e in edges if e[3]),
        "two_car": sum(1 for e in edges if not e[3]),
        "arcs_car": g_car.size(),
        "one_moto": sum(1 for em in edge_meta if em[4] == 1),
        "two_moto": sum(1 for em in edge_meta if em[4] == 0),
        "arcs_moto": g_moto.size(),
        "wknd_closed_segs": sum(1 for em in edge_meta if em[6] == 1),
        "arcs_wknd": g_wknd.size(),
        "unique_names_incl_unnamed": len({e[2] for e in edges}),
        "unnamed_segs": sum(1 for e in edges if e[2] == "Đường chưa có tên"),
        "deg_hist": {str(k): deg_hist[k] for k in sorted(deg_hist)},
        "true_intersections_deg3p": sum(cnt for d, cnt in deg_hist.items() if d >= 3),
        "pseudo_pure": meta["funnel"]["pseudo_pure"],
        "pseudo_way_join": meta["funnel"]["pseudo_way_join"],
        "attr_change_deg2": meta["funnel"]["attr_change_deg2"],
        "simplified_nodes_no_pure": kept_topo_strict,
        "simplified_nodes_no_pseudo": kept_topo_nodes,
        "in_zero": in_zero,
        "out_zero": out_zero,
        "wcc_sizes": wcc_sizes,
        "scc_count": len(scc_sizes),
        "scc_top5": scc_sizes[:5],
        "seg_len_min": round(min(seg_lens), 3),
        "seg_len_max": round(max(seg_lens), 3),
        "seg_len_mean": round(st.mean(seg_lens), 2),
        "seg_len_total": round(sum(seg_lens), 2),
        "local_chains_0_1": local_chains,
        "local_nodes_0_1": local_nodes_signed,
    }

    # 3. Distance / CRS comparison & optimal route flips
    def hav_fn(u, v):
        return trich.haversine_m(nodes[u], nodes[v])

    def wgs_fn(u, v):
        return trich.vincenty_wgs84_m(nodes[u], nodes[v])

    # Precompute all-pairs shortest path lengths on car Haversine (531 sources -> super fast in NX!)
    print("  Computing all-pairs Dijkstra (car, undir, moto, wknd, time, BFS)...")
    all_car = dict(nx.all_pairs_dijkstra_path_length(g_car))
    all_undir = dict(nx.all_pairs_dijkstra_path_length(g_undir))
    all_moto = dict(nx.all_pairs_dijkstra_path_length(g_moto))
    all_wknd = dict(nx.all_pairs_dijkstra_path_length(g_wknd))
    all_time = dict(nx.all_pairs_dijkstra_path_length(g_time))
    all_bfs_paths = dict(nx.all_pairs_shortest_path(g_car))

    # Full-network BFS vs Dijkstra comparison across ALL 201,330 reachable pairs
    bfs_longer_cnt = 0
    bfs_same_cnt = 0
    bfs_extra_m = []
    bfs_extra_pct = []
    bfs_max_ex = (0.0, -1, -1, 0, 0, 0.0, 0.0)
    # Also compute edge weight lookup for fast BFS weight sum
    w_car_map = {(u, v): d["weight"] for u, v, d in g_car.edges(data=True)}

    for s in range(n):
        d_s = all_car[s]
        b_s = all_bfs_paths[s]
        for t, opt_d in d_s.items():
            if s == t:
                continue
            bp = b_s[t]
            bw = sum(w_car_map[(bp[k], bp[k + 1])] for k in range(len(bp) - 1))
            diff = bw - opt_d
            if diff > 1e-5:
                bfs_longer_cnt += 1
                bfs_extra_m.append(diff)
                pct = diff / opt_d * 100.0
                bfs_extra_pct.append(pct)
                if diff > bfs_max_ex[0]:
                    bfs_max_ex = (diff, s, t, len(bp) - 1, -1, bw, opt_d)
            else:
                bfs_same_cnt += 1

    # Add opt hops for bfs_max_ex
    if bfs_max_ex[1] != -1:
        _, bs, bt, bhops, _, bw, bd = bfs_max_ex
        opt_p = nx.dijkstra_path(g_car, bs, bt, weight="weight")
        bfs_max_ex = {
            "s": bs, "t": bt,
            "bfs_hops": bhops, "opt_hops": len(opt_p) - 1,
            "bfs_m": round(bw, 2), "opt_m": round(bd, 2), "extra_m": round(bw - bd, 2),
            "extra_pct": round((bw - bd) / bd * 100.0, 2),
        }

    # Verify full 281,961 pairs from existing all.csv OR re-verify counts?
    # Note: we'll re-run demo/all.py AFTER upgrading demo/index.html too! Here we compute exact undir/moto/wknd/time stats directly.
    undir_changed = 0
    undir_newly_reach = 0
    undir_penalties_m = []
    undir_penalties_ratio = []
    moto_shorter = 0
    moto_newly_reach = 0
    moto_savings_m = []
    wknd_lost = 0
    wknd_longer = 0
    wknd_extra_m = []
    wknd_best_ex = (0.0, -1, -1, 0.0, 0.0)
    time_diff_route_cnt = 0
    time_best_ex = (0.0, -1, -1, 0.0, 0.0, 0.0, 0.0)

    # Precompute shortest path by time vs distance on a deterministic 60-source sample for route diff check
    sampled_src = list(range(0, n, 9))  # 59 sources -> ~22k reachable pairs
    for s in sampled_src:
        tp_s = nx.single_source_dijkstra_path(g_time, s, weight="weight")
        for t, tp in tp_s.items():
            if s == t:
                continue
            d_opt = all_car[s][t]
            d_of_tp = sum(w_car_map[(tp[k], tp[k + 1])] for k in range(len(tp) - 1))
            if d_of_tp - d_opt > 1.0:
                time_diff_route_cnt += 1
                t_opt_p = nx.dijkstra_path(g_car, s, t, weight="weight")
                tm_of_dist = nx.path_weight(g_time, t_opt_p, "weight")
                tm_of_time = all_time[s][t]
                save_s = tm_of_dist - tm_of_time
                if save_s > time_best_ex[0]:
                    time_best_ex = (save_s, s, t, d_opt, d_of_tp, tm_of_dist, tm_of_time)

    # Full-network policy comparisons (all 281,430 distinct pairs)
    for s in range(n):
        c_s = all_car[s]
        u_s = all_undir[s]
        m_s = all_moto[s]
        w_s = all_wknd.get(s, {})
        for t in range(n):
            if s == t:
                continue
            dc = c_s.get(t)
            du = u_s.get(t)
            dm = m_s.get(t)
            dw = w_s.get(t)
            if dc is None:
                if du is not None:
                    undir_newly_reach += 1
                if dm is not None:
                    moto_newly_reach += 1
            else:
                if du is not None and dc - du > 1e-3:
                    undir_changed += 1
                    undir_penalties_m.append(dc - du)
                    if du > 0:
                        undir_penalties_ratio.append(dc / du)
                if dm is not None and dc - dm > 1e-3:
                    moto_shorter += 1
                    moto_savings_m.append(dc - dm)
                if dw is None:
                    wknd_lost += 1
                elif dw - dc > 1e-3:
                    wknd_longer += 1
                    wknd_extra_m.append(dw - dc)
                    if dw - dc > wknd_best_ex[0] and dc < 600:
                        wknd_best_ex = (dw - dc, s, t, dc, dw)

    # Turn restrictions (edge-based Dijkstra on 59 sampled sources; fast!)
    print("  Evaluating turn restrictions (edge-based)...")
    forbid_uncond = {(r[0], r[1], r[2]) for r in restrs if r[4] == 0}
    restr_affected_pairs = 0
    restr_lost_pairs = 0
    restr_total_tested = 0
    restr_extra_m = []
    restr_best_ex = (0.0, -1, -1, 0.0, 0.0)
    # Build quick dict of shortest path WITHOUT restriction for sampled pairs
    rng_restr = random.Random(42)
    restr_sample_pairs = []
    all_reach_list = [(s, t) for s in sampled_src for t in all_car[s] if s != t]
    for s, t in rng_restr.sample(all_reach_list, min(2500, len(all_reach_list))):
        restr_total_tested += 1
        d_no = all_car[s][t]
        d_yes, p_yes, _ = solve_edge_based_restr(adj_car_hav, n, s, t, forbid_uncond)
        if math.isinf(d_yes):
            restr_lost_pairs += 1
        elif d_yes - d_no > 1e-3:
            restr_affected_pairs += 1
            restr_extra_m.append(d_yes - d_no)
            if d_yes - d_no > restr_best_ex[0]:
                restr_best_ex = (d_yes - d_no, s, t, d_no, d_yes)

    # Check if there is a clean showcase pair for restrictions directly touching a via node
    if restr_best_ex[1] == -1 or restr_best_ex[0] < 10:
        for (fu, vu, tu) in sorted(forbid_uncond):
            if tu in all_car.get(fu, {}):
                d_no = all_car[fu][tu]
                d_yes, _, _ = solve_edge_based_restr(adj_car_hav, n, fu, tu, forbid_uncond)
                if not math.isinf(d_yes) and d_yes - d_no > restr_best_ex[0]:
                    restr_best_ex = (d_yes - d_no, fu, tu, d_no, d_yes)
    # Also scan direct (fu -> tu) for ALL unconditional restrictions
    restr_direct_ex = []
    for (fu, vu, tu) in sorted(forbid_uncond):
        if vu in all_car.get(fu, {}) and tu in all_car.get(vu, {}):
            # Confirm edge (fu,vu) and (vu,tu) exist
            if (fu, vu) in w_car_map and (vu, tu) in w_car_map:
                d_no = all_car[fu][tu]
                d_yes, p_yes, _ = solve_edge_based_restr(adj_car_hav, n, fu, tu, forbid_uncond)
                if not math.isinf(d_yes) and d_yes - d_no > 1.0:
                    restr_direct_ex.append((d_yes - d_no, fu, vu, tu, d_no, d_yes))
    restr_direct_ex.sort(reverse=True)
    if restr_direct_ex:
        de, fu, vu, tu, dn, dy = restr_direct_ex[0]
        if de > 5.0:
            restr_best_ex = (de, fu, tu, dn, dy)

    # CRS route-flip check (54 sources: range(0, 531, 10))
    print("  Checking CRS distance flips (Haversine vs WGS-84 vs UTM vs VN-2000 vs Euclid-deg)...")
    flip_srcs = list(range(0, n, 10))
    flips_wgs = []
    flips_utm = []
    flips_vn2k = []
    flips_deg = 0
    total_crs_pairs = 0
    g_wgs = nx.DiGraph()
    g_utm = nx.DiGraph()
    g_vn2k = nx.DiGraph()
    g_deg = nx.DiGraph()
    for eidx, (u, v, _, one_car) in enumerate(edges):
        em = edge_meta[eidx]
        w_utm = math.hypot(nodes_utm[v][0] - nodes_utm[u][0], nodes_utm[v][1] - nodes_utm[u][1])
        w_vn2k = math.hypot(nodes_vn2k[v][0] - nodes_vn2k[u][0], nodes_vn2k[v][1] - nodes_vn2k[u][1])
        w_deg = euclid_deg(nodes[u], nodes[v])
        for du, dv in ((u, v),) if one_car else ((u, v), (v, u)):
            g_wgs.add_edge(du, dv, weight=em[10])
            g_utm.add_edge(du, dv, weight=w_utm)
            g_vn2k.add_edge(du, dv, weight=w_vn2k)
            g_deg.add_edge(du, dv, weight=w_deg)
    w_wgs_map = {(u, v): d["weight"] for u, v, d in g_wgs.edges(data=True)}
    w_utm_map = {(u, v): d["weight"] for u, v, d in g_utm.edges(data=True)}

    for s in flip_srcs:
        p_hav = nx.single_source_dijkstra_path(g_car, s, weight="weight")
        p_wgs = nx.single_source_dijkstra_path(g_wgs, s, weight="weight")
        p_utm = nx.single_source_dijkstra_path(g_utm, s, weight="weight")
        p_vn2k = nx.single_source_dijkstra_path(g_vn2k, s, weight="weight")
        p_deg = nx.single_source_dijkstra_path(g_deg, s, weight="weight")
        for t, ph in p_hav.items():
            if s == t:
                continue
            total_crs_pairs += 1
            pw = p_wgs[t]
            if ph != pw:
                dh_wgs = sum(w_wgs_map[(ph[k], ph[k + 1])] for k in range(len(ph) - 1))
                dw_wgs = sum(w_wgs_map[(pw[k], pw[k + 1])] for k in range(len(pw) - 1))
                dh_hav = all_car[s][t]
                dw_hav = sum(w_car_map[(pw[k], pw[k + 1])] for k in range(len(pw) - 1))
                if dh_wgs - dw_wgs > 1e-4:
                    flips_wgs.append({
                        "s": s, "t": t,
                        "hav_hops": len(ph) - 1, "wgs_hops": len(pw) - 1,
                        "hav_path_hav_m": round(dh_hav, 3), "hav_path_wgs_m": round(dh_wgs, 3),
                        "wgs_path_hav_m": round(dw_hav, 3), "wgs_path_wgs_m": round(dw_wgs, 3),
                        "wgs_gain_m": round(dh_wgs - dw_wgs, 4),
                    })
            pu = p_utm[t]
            if ph != pu:
                flips_utm.append((s, t))
            pv = p_vn2k[t]
            if ph != pv:
                flips_vn2k.append((s, t))
            pd = p_deg[t]
            if ph != pd:
                d_pd_hav = sum(w_car_map[(pd[k], pd[k + 1])] for k in range(len(pd) - 1))
                if d_pd_hav - all_car[s][t] > 1e-3:
                    flips_deg += 1

    # Segment 0->1 and route 232->404 across 4 models
    p232 = nx.dijkstra_path(g_car, 232, 404, weight="weight")
    hav_232 = all_car[232][404]
    wgs_232 = sum(w_wgs_map[(p232[k], p232[k + 1])] for k in range(len(p232) - 1))
    utm_232 = sum(w_utm_map[(p232[k], p232[k + 1])] for k in range(len(p232) - 1))
    vn2k_232 = sum(math.hypot(nodes_vn2k[p232[k + 1]][0] - nodes_vn2k[p232[k]][0], nodes_vn2k[p232[k + 1]][1] - nodes_vn2k[p232[k]][1]) for k in range(len(p232) - 1))

    # Also compute Haversine using R=a (WGS84 semi-major 6378137) vs R=6371000
    seg01_hav_6371 = trich.haversine_m(nodes[0], nodes[1])
    seg01_hav_6378 = seg01_hav_6371 * (trich.WGS84_A / trich.R_EARTH)
    seg01_wgs = trich.vincenty_wgs84_m(nodes[0], nodes[1])
    seg01_utm = math.hypot(nodes_utm[1][0] - nodes_utm[0][0], nodes_utm[1][1] - nodes_utm[0][1])
    seg01_vn2k = math.hypot(nodes_vn2k[1][0] - nodes_vn2k[0][0], nodes_vn2k[1][1] - nodes_vn2k[0][1])

    # Meridian curvature radius M & N at 21.035N
    phi0 = math.radians(21.035)
    e2 = 2 * trich.WGS84_F - trich.WGS84_F ** 2
    N_rad = trich.WGS84_A / math.sqrt(1 - e2 * math.sin(phi0) ** 2)
    M_rad = trich.WGS84_A * (1 - e2) / ((1 - e2 * math.sin(phi0) ** 2) ** 1.5)

    crs_summary = {
        "lat_mid": 21.035,
        "cos_lat_mid": round(math.cos(phi0), 6),
        "M_meridional_m": round(M_rad, 2),
        "N_prime_vertical_m": round(N_rad, 2),
        "R_sphere_m": trich.R_EARTH,
        "a_wgs84_m": trich.WGS84_A,
        "deg_lat_km_hav": round(math.radians(1.0) * trich.R_EARTH / 1000.0, 3),
        "deg_lon_km_hav": round(math.radians(1.0) * trich.R_EARTH * math.cos(phi0) / 1000.0, 3),
        "seg01": {
            "hav_6371": round(seg01_hav_6371, 4),
            "hav_6378": round(seg01_hav_6378, 4),
            "wgs84_vincenty": round(seg01_wgs, 4),
            "utm48n": round(seg01_utm, 4),
            "vn2000_3deg": round(seg01_vn2k, 4),
            "eq_cos": round(equirect_m(nodes[0], nodes[1]), 4),
        },
        "route_232_404": {
            "hav_6371": round(hav_232, 2),
            "wgs84_vincenty": round(wgs_232, 2),
            "utm48n": round(utm_232, 2),
            "vn2000_3deg": round(vn2k_232, 2),
        },
        "all_579_segs": {
            "max_abs_hav_wgs_m": round(max(abs(x) for x in seg_diffs_hav_wgs), 4),
            "mean_abs_hav_wgs_m": round(st.mean(abs(x) for x in seg_diffs_hav_wgs), 4),
            "max_rel_hav_wgs_pct": round(max(seg_diffs_rel_wgs), 4),
            "max_abs_hav_utm_m": round(max(abs(x) for x in seg_diffs_hav_utm), 4),
            "max_abs_hav_vn2k_m": round(max(abs(x) for x in seg_diffs_hav_vn2k), 4),
            "max_abs_hav_eq_m": round(max(abs(x) for x in seg_diffs_hav_eq), 4),
        },
        "flip_test": {
            "sources": len(flip_srcs),
            "pairs_tested": total_crs_pairs,
            "wgs84_flips_cnt": len(flips_wgs),
            "wgs84_flips": flips_wgs[:5],
            "utm_diff_cnt": len(flips_utm),
            "vn2k_diff_cnt": len(flips_vn2k),
            "euclid_deg_suboptimal_cnt": flips_deg,
            "euclid_deg_suboptimal_pct": round(flips_deg / total_crs_pairs * 100.0, 2),
        },
    }

    # 4. IEEE-754 triangle-inequality consistency check on ALL 806 arcs × 531 targets
    max_violation = -math.inf
    violation_cnt = 0
    for u, v, d in g_car.edges(data=True):
        w = d["weight"]
        for t in range(n):
            val = hav_fn(u, t) - hav_fn(v, t) - w
            if val > max_violation:
                max_violation = val
            if val > 0:
                violation_cnt += 1

    # 5. Heuristic Ablation & Repeated Runtime Benchmark (1,000 fixed stratified reachable pairs)
    print("  Running heuristic ablation & repeated runtime benchmark...")
    # Group all reachable pairs (from 200 evenly spaced sources -> fast) into 4 distance bins
    bins_pairs = {"<500": [], "500-1000": [], "1000-1500": [], ">=1500": []}
    for s in range(0, n, 3):
        for t, d in all_car[s].items():
            if s == t:
                continue
            if d < 500:
                bins_pairs["<500"].append((s, t, d))
            elif d < 1000:
                bins_pairs["500-1000"].append((s, t, d))
            elif d < 1500:
                bins_pairs["1000-1500"].append((s, t, d))
            else:
                bins_pairs[">=1500"].append((s, t, d))
    rng = random.Random(2026)
    bench_pairs = []
    for k, lst in bins_pairs.items():
        take = min(250, len(lst))
        bench_pairs.extend(rng.sample(lst, take))
    rng.shuffle(bench_pairs)

    def man_s_fn(u, v):
        return manhattan_scaled_m(nodes[u], nodes[v])

    def man_r_fn(u, v):
        return manhattan_raw_m(nodes[u], nodes[v])

    ablation = {}
    algo_specs = [
        ("Dijkstra", lambda s, t: solve_graph(adj_car_hav, n, s, t, None, "dijkstra")),
        ("A*_Haversine", lambda s, t: solve_graph(adj_car_hav, n, s, t, hav_fn, "astar")),
        ("Bi_Dijkstra", lambda s, t: solve_bidijkstra(adj_car_hav, radj_car_hav, n, s, t)),
        ("A*_Manhattan_scaled", lambda s, t: solve_graph(adj_car_hav, n, s, t, man_s_fn, "astar")),
        ("A*_Manhattan_raw", lambda s, t: solve_graph(adj_car_hav, n, s, t, man_r_fn, "astar")),
        ("Greedy_Haversine", lambda s, t: solve_graph(adj_car_hav, n, s, t, hav_fn, "greedy")),
    ]
    for name, fn in algo_specs:
        # Correctness & work metrics (single pass)
        subopt = 0
        extra_m = []
        extra_pct = []
        settled_list = []
        pushes_list = []
        pops_list = []
        stale_list = []
        relax_list = []
        for s, t, opt_d in bench_pairs:
            dist_got, _, settled, pushes, pops, stale, relax_ok = fn(s, t)
            settled_list.append(settled)
            pushes_list.append(pushes)
            pops_list.append(pops)
            stale_list.append(stale)
            relax_list.append(relax_ok)
            diff = dist_got - opt_d
            if diff > 1e-4:
                subopt += 1
                extra_m.append(diff)
                extra_pct.append(diff / opt_d * 100.0)
        # Runtime benchmark: 5 repetitions of the full bench_pairs batch
        run_ms = []
        for _ in range(5):
            ts = time.perf_counter()
            for s, t, _ in bench_pairs:
                fn(s, t)
            run_ms.append((time.perf_counter() - ts) * 1000.0)
        ablation[name] = {
            "pairs": len(bench_pairs),
            "subopt_cnt": subopt,
            "subopt_pct": round(subopt / len(bench_pairs) * 100.0, 2),
            "extra_mean_m": round(st.mean(extra_m), 2) if extra_m else 0.0,
            "extra_max_m": round(max(extra_m), 2) if extra_m else 0.0,
            "extra_mean_pct": round(st.mean(extra_pct), 2) if extra_pct else 0.0,
            "extra_max_pct": round(max(extra_pct), 2) if extra_pct else 0.0,
            "settled_mean": round(st.mean(settled_list), 2),
            "settled_median": round(st.median(settled_list), 1),
            "pushes_mean": round(st.mean(pushes_list), 2),
            "pops_mean": round(st.mean(pops_list), 2),
            "stale_mean": round(st.mean(stale_list), 2),
            "relax_mean": round(st.mean(relax_list), 2),
            "batch_ms_median": round(st.median(run_ms), 2),
            "batch_ms_min": round(min(run_ms), 2),
            "batch_ms_max": round(max(run_ms), 2),
            "per_query_us_median": round(st.median(run_ms) * 1000.0 / len(bench_pairs), 1),
        }

    # Add BFS to ablation table on the exact same bench_pairs!
    bfs_sub = 0
    bfs_ex_m = []
    bfs_ex_p = []
    bfs_set = []
    for s, t, opt_d in bench_pairs:
        bw, _, settled, _ = solve_bfs(adj_car_hav, n, s, t)
        bfs_set.append(settled)
        if bw - opt_d > 1e-4:
            bfs_sub += 1
            bfs_ex_m.append(bw - opt_d)
            bfs_ex_p.append((bw - opt_d) / opt_d * 100.0)
    bfs_ms = []
    for _ in range(5):
        ts = time.perf_counter()
        for s, t, _ in bench_pairs:
            solve_bfs(adj_car_hav, n, s, t)
        bfs_ms.append((time.perf_counter() - ts) * 1000.0)
    ablation["BFS"] = {
        "pairs": len(bench_pairs),
        "subopt_cnt": bfs_sub,
        "subopt_pct": round(bfs_sub / len(bench_pairs) * 100.0, 2),
        "extra_mean_m": round(st.mean(bfs_ex_m), 2) if bfs_ex_m else 0.0,
        "extra_max_m": round(max(bfs_ex_m), 2) if bfs_ex_m else 0.0,
        "extra_mean_pct": round(st.mean(bfs_ex_p), 2) if bfs_ex_p else 0.0,
        "extra_max_pct": round(max(bfs_ex_p), 2) if bfs_ex_p else 0.0,
        "settled_mean": round(st.mean(bfs_set), 2),
        "settled_median": round(st.median(bfs_set), 1),
        "pushes_mean": 0, "pops_mean": 0, "stale_mean": 0, "relax_mean": 0,
        "batch_ms_median": round(st.median(bfs_ms), 2),
        "batch_ms_min": round(min(bfs_ms), 2),
        "batch_ms_max": round(max(bfs_ms), 2),
        "per_query_us_median": round(st.median(bfs_ms) * 1000.0 / len(bench_pairs), 1),
    }

    # 6. Vertex Density / Fractal analysis on 3 curved ways in map.osm (HTTTKG-03A p.19)
    print("  Computing fractal vertex-density analysis...")
    root_xml = ET.parse(DEMO / "map.osm").getroot()
    xml_nodes = {nd.attrib["id"]: (float(nd.attrib["lon"]), float(nd.attrib["lat"])) for nd in root_xml.findall("node")}
    way_candidates = []
    for w in root_xml.findall("way"):
        tags = {t.attrib["k"]: t.attrib["v"] for t in w.findall("tag")}
        if tags.get("highway") not in trich.KEEP_HIGHWAYS:
            continue
        refs = [nd.attrib["ref"] for nd in w.findall("nd")]
        pts = [xml_nodes[r] for r in refs if r in xml_nodes and bbox[0] <= xml_nodes[r][0] <= bbox[2] and bbox[1] <= xml_nodes[r][1] <= bbox[3]]
        if len(pts) >= 8:
            full_len = sum(trich.haversine_m(pts[k], pts[k + 1]) for k in range(len(pts) - 1))
            straight = trich.haversine_m(pts[0], pts[-1])
            sinu = full_len / straight if straight > 10 else 1.0
            way_candidates.append((sinu, len(pts), w.attrib["id"], tags.get("name", "Đường chưa có tên"), pts, full_len))
    way_candidates.sort(key=lambda x: (-round(x[0], 2), -x[1]))
    fractal_ways = []
    for sinu, npts, wid, wname, pts, full_len in way_candidates[:3]:
        # Convert to local meters for Douglas-Peucker
        xy = [wgs84_to_tm(p[0], p[1], 105.0, 0.9996, 500000.0) for p in pts]
        levels = []
        for eps in (0.0, 0.5, 1.0, 2.0, 5.0, 10.0, 25.0):
            idxs = dp_simplify_idx(xy, eps)
            sub_pts = [pts[k] for k in idxs]
            l_m = sum(trich.haversine_m(sub_pts[k], sub_pts[k + 1]) for k in range(len(sub_pts) - 1))
            seg_d = l_m / max(1, len(sub_pts) - 1)
            levels.append({
                "eps_m": eps,
                "vertices": len(sub_pts),
                "length_m": round(l_m, 2),
                "loss_pct": round((full_len - l_m) / full_len * 100.0, 2),
                "mean_step_m": round(seg_d, 2),
            })
        straight = trich.haversine_m(pts[0], pts[-1])
        # Compute simple log-log slope (1 - D) using unique step sizes
        xs = [math.log(lv["mean_step_m"]) for lv in levels if lv["mean_step_m"] > 0]
        ys = [math.log(lv["length_m"]) for lv in levels if lv["mean_step_m"] > 0]
        xm, ym = st.mean(xs), st.mean(ys)
        denom = sum((x - xm) ** 2 for x in xs)
        slope = sum((x - xm) * (y - ym) for x, y in zip(xs, ys)) / denom if denom > 0 else 0.0
        fractal_ways.append({
            "way_id": wid, "name": wname, "vertices_full": npts,
            "full_length_m": round(full_len, 2), "straight_m": round(straight, 2),
            "sinuosity": round(sinu, 3), "fractal_D": round(1.0 - slope, 4),
            "levels": levels,
        })

    # 7. Vector vs Raster Freeman 4/8 benchmark
    print("  Running Vector vs Raster Freeman 4/8 benchmark...")
    raster_bench = rasterize_benchmark(nodes, edges, bbox, res_list=(20.0, 10.0, 5.0, 2.0), pairs=((232, 404), (0, 1), (8, 430)))

    # 8. Internal Boundary-Cut Sensitivity Experiment (inset 100m, inset 150m vs full)
    print("  Running internal boundary-cut sensitivity experiment...")
    minlon, minlat, maxlon, maxlat = bbox
    dlon_per_m = 1.0 / (111319.49 * math.cos(math.radians(21.035)))
    dlat_per_m = 1.0 / 110716.0
    boundary_exp = []
    # Map full OSM ID -> idx
    full_osm_to_idx = {node_meta[i][0]: i for i in range(n)}
    for inset_m in (150, 100, 0):
        if inset_m == 0:
            sub_net = net
        else:
            sub_bbox = (
                minlon + inset_m * dlon_per_m,
                minlat + inset_m * dlat_per_m,
                maxlon - inset_m * dlon_per_m,
                maxlat - inset_m * dlat_per_m,
            )
            sub_net = trich.extract(DEMO / "map.osm", bbox_override=sub_bbox, write_exports=False, out_js=None)
        sn = len(sub_net["nodes"])
        sg_sub = nx.DiGraph()
        for eidx, (u, v, _, one) in enumerate(sub_net["edges"]):
            w = sub_net["edgeMeta"][eidx][9]
            sg_sub.add_edge(u, v, weight=w)
            if not one:
                sg_sub.add_edge(v, u, weight=w)
        # Common core nodes (present in inset 150m)
        if inset_m == 150:
            core_osms = [nm[0] for nm in sub_net["nodeMeta"]]
        sub_osm_to_idx = {sub_net["nodeMeta"][i][0]: i for i in range(sn)}
        sub_all = dict(nx.all_pairs_dijkstra_path_length(sg_sub))
        # Compare on core pairs!
        reach_cnt = 0
        core_pairs = 0
        detour_cnt = 0
        detour_extra = []
        for o1 in core_osms:
            i_full = full_osm_to_idx[o1]
            i_sub = sub_osm_to_idx[o1]
            for o2 in core_osms:
                if o1 == o2:
                    continue
                core_pairs += 1
                j_full = full_osm_to_idx[o2]
                j_sub = sub_osm_to_idx[o2]
                df = all_car[i_full].get(j_full)
                ds = sub_all[i_sub].get(j_sub)
                if df is not None and ds is not None:
                    reach_cnt += 1
                    if ds - df > 1e-2:
                        detour_cnt += 1
                        detour_extra.append(ds - df)
        # Full reach count on core pairs
        core_reach_full = sum(
            1 for o1 in core_osms for o2 in core_osms
            if o1 != o2 and full_osm_to_idx[o2] in all_car[full_osm_to_idx[o1]]
        )
        sccs_sub = sorted((len(c) for c in nx.strongly_connected_components(sg_sub)), reverse=True)
        boundary_exp.append({
            "inset_m": inset_m,
            "bbox_w_m": round(sub_net["meta"]["bboxSizeHavM"][0], 1),
            "bbox_h_m": round(sub_net["meta"]["bboxSizeHavM"][1], 1),
            "nodes": sn,
            "segments": len(sub_net["edges"]),
            "boundary_cuts": sub_net["meta"]["funnel"]["boundary_cut_segments"],
            "largest_scc": sccs_sub[0] if sccs_sub else 0,
            "core_nodes": len(core_osms),
            "core_reach_full": core_reach_full,
            "core_reach_here": reach_cnt,
            "lost_pct": round((core_reach_full - reach_cnt) / core_reach_full * 100.0, 2) if core_reach_full else 0.0,
            "detour_cnt": detour_cnt,
            "detour_mean_m": round(st.mean(detour_extra), 2) if detour_extra else 0.0,
            "detour_max_m": round(max(detour_extra), 2) if detour_extra else 0.0,
        })

    # 9. Voronoi (Euclidean) vs Directed Network Service Area (3 landmarks inside largest SCC!)
    print("  Computing Voronoi vs Network Service Area...")
    scc0_nodes = [i for i in range(n) if node_meta[i][6] == 0]
    # Pick 3 well-separated landmarks near NW, NE, S of Phố cổ inside SCC 0
    targets_geo = [
        ("Tây Bắc (gần Hàng Lược)", 105.8470, 21.0372),
        ("Đông Bắc (gần Hàng Buồm)", 105.8528, 21.0365),
        ("Phía Nam (gần Hàng Gai)", 105.8505, 21.0322),
    ]
    facilities = []
    for label, lx, ly in targets_geo:
        best_i = min(scc0_nodes, key=lambda i: trich.haversine_m(nodes[i], (lx, ly)))
        facilities.append({"label": label, "node": best_i, "lon": nodes[best_i][0], "lat": nodes[best_i][1]})
    fac_nodes = [f["node"] for f in facilities]

    # Assign each node to nearest facility (source->node outgoing vs Euclidean vs undirected)
    assign_euc = []
    assign_dir = []
    assign_und = []
    diff_euc_dir = 0
    unreach_from_fac = 0
    for i in range(n):
        ae = min(range(len(fac_nodes)), key=lambda k: trich.haversine_m(nodes[i], nodes[fac_nodes[k]]))
        assign_euc.append(ae)
        au = min(range(len(fac_nodes)), key=lambda k: all_undir[fac_nodes[k]].get(i, math.inf))
        assign_und.append(au)
        dists_d = [all_car[fac_nodes[k]].get(i, math.inf) for k in range(len(fac_nodes))]
        if min(dists_d) == math.inf:
            assign_dir.append(-1)
            unreach_from_fac += 1
        else:
            ad = min(range(len(fac_nodes)), key=lambda k: dists_d[k])
            assign_dir.append(ad)
            if ad != ae:
                diff_euc_dir += 1

    voronoi = {
        "facilities": facilities,
        "total_nodes": n,
        "reachable_from_fac": n - unreach_from_fac,
        "unreach_from_fac": unreach_from_fac,
        "diff_euc_vs_dir_cnt": diff_euc_dir,
        "diff_euc_vs_dir_pct": round(diff_euc_dir / (n - unreach_from_fac) * 100.0, 2),
        "euc_counts": [assign_euc.count(k) for k in range(3)],
        "dir_counts": [assign_dir.count(k) for k in range(3)],
        "undir_counts": [assign_und.count(k) for k in range(3)],
        "assign_euc": assign_euc,
        "assign_dir": assign_dir,
    }

    # 10. All-pairs distribution summaries from existing demo/all.csv (scatter sample, histogram, buckets)
    all_csv_path = DEMO / "all.csv"
    buckets_out = []
    scatter_sample = []
    red_hist = [0] * 10  # 0-10%, 10-20%, ..., 90-100%
    all_pairs_rows = []
    detour_ratios = []
    with open(all_csv_path, encoding="utf-8-sig", newline="") as f:
        rd = csv.reader(f)
        next(rd)
        for i_s, j_s, z_s, a_s, b_s in rd:
            if i_s == j_s:
                continue
            z = float(z_s) if z_s != "" else None
            a, b = int(a_s), int(b_s)
            all_pairs_rows.append((int(i_s), int(j_s), z, a, b))

    for label, lo, hi in [
        ("Dưới 500 m", 0, 500),
        ("500 – dưới 1.000 m", 500, 1000),
        ("1.000 – dưới 1.500 m", 1000, 1500),
        ("Từ 1.500 m", 1500, 1e9),
        ("Tổng có tuyến", 0, 1e9),
        ("Không có tuyến", -1, 0),
    ]:
        vals = [(a, b) for _, _, z, a, b in all_pairs_rows if lo <= (z if z is not None else -1) < hi]
        x, y = zip(*vals)
        pct = 100.0 * (1.0 - sum(y) / sum(x))
        buckets_out.append({
            "label": label, "count": len(vals),
            "a_less": sum(a > b for a, b in vals),
            "a_eq": sum(a == b for a, b in vals),
            "a_more": sum(a < b for a, b in vals),
            "mean_d": round(st.mean(x), 2),
            "mean_a": round(st.mean(y), 2),
            "median_d": round(st.median(x), 1),
            "median_a": round(st.median(y), 1),
            "red_pct": round(pct, 2),
        })

    reach_rows = [(i, j, z, a, b) for i, j, z, a, b in all_pairs_rows if z is not None]
    for i, j, z, a, b in reach_rows:
        red = (a - b) / a * 100.0
        idx_h = min(9, max(0, int(red // 10)))
        red_hist[idx_h] += 1
        straight = trich.haversine_m(nodes[i], nodes[j])
        if straight > 50:
            detour_ratios.append(z / straight)

    rng_sc = random.Random(7)
    for i, j, z, a, b in rng_sc.sample(reach_rows, 1500):
        straight = trich.haversine_m(nodes[i], nodes[j])
        scatter_sample.append([round(straight, 1), round(z, 1), a, b])

    # Heatmap reachable count per node
    out_reach = [len(all_car[i]) - 1 for i in range(n)]

    # 11. Full route 232 -> 404 details
    route_232_detail = []
    cum = 0.0
    for k in range(len(p232) - 1):
        u, v = p232[k], p232[k + 1]
        e_hit = next((eidx for eidx, (eu, ev, _, one) in enumerate(edges) if (eu == u and ev == v) or (not one and eu == v and ev == u)), None)
        w = w_car_map[(u, v)]
        cum += w
        route_232_detail.append({
            "step": k + 1, "u": u, "v": v,
            "name": edges[e_hit][2], "one_car": edges[e_hit][3],
            "spd_kmh": edge_meta[e_hit][2],
            "len_m": round(w, 2), "cum_m": round(cum, 2),
        })

    # 12. Pick curated scenarios verified in data
    curated = {
        "01_232_404": {"s": 232, "t": 404, "car_m": round(all_car[232][404], 2), "undir_m": round(all_undir[232][404], 2), "straight_m": round(hav_fn(232, 404), 2)},
        "02_404_232": {"s": 404, "t": 232, "car_m": round(all_car[404][232], 2), "undir_m": round(all_undir[404][232], 2)},
        "03_0_1": {"s": 0, "t": 1, "car_m": round(all_car[0][1], 2), "moto_m": round(all_moto[0][1], 2)},
        "04_1_0": {"s": 1, "t": 0, "car_m": round(all_car[1][0], 2), "moto_m": round(all_moto[1][0], 2), "undir_m": round(all_undir[1][0], 2)},
        "05_0_2": {"s": 0, "t": 2, "car_reach": len(all_car[0]), "undir_m": round(all_undir[0][2], 2)},
        "06_232_232": {"s": 232, "t": 232},
        "07_8_430": {"s": 8, "t": 430, "bfs_m": round(sum(w_car_map[(all_bfs_paths[8][430][k], all_bfs_paths[8][430][k + 1])] for k in range(len(all_bfs_paths[8][430]) - 1)), 2), "opt_m": round(all_car[8][430], 2)},
        "08_crs_flip": flips_wgs[0] if flips_wgs else None,
        "09_restr_ex": {"s": restr_best_ex[1], "t": restr_best_ex[2], "no_restr_m": round(restr_best_ex[3], 2), "with_restr_m": round(restr_best_ex[4], 2), "extra_m": round(restr_best_ex[0], 2)} if restr_best_ex[1] != -1 else None,
        "10_wknd_ex": {"s": wknd_best_ex[1], "t": wknd_best_ex[2], "weekday_m": round(wknd_best_ex[3], 2), "weekend_m": round(wknd_best_ex[4], 2), "extra_m": round(wknd_best_ex[0], 2)} if wknd_best_ex[1] != -1 else None,
        "11_time_ex": {"s": time_best_ex[1], "t": time_best_ex[2], "dist_opt_m": round(time_best_ex[3], 2), "fast_route_m": round(time_best_ex[4], 2), "dist_opt_s": round(time_best_ex[5], 2), "fast_route_s": round(time_best_ex[6], 2), "save_s": round(time_best_ex[0], 2)} if time_best_ex[1] != -1 else None,
    }

    # Check exact BFS example 8->430 & 0->1 path names
    p10 = nx.dijkstra_path(g_car, 1, 0, weight="weight")
    curated["04_1_0"]["hops"] = len(p10) - 1

    # Also compute tag completeness percentages on kept ways
    f = meta["funnel"]
    kw = f["kept_ways"]
    name_tagged_segs = m - topology["unnamed_segs"]
    quality_matrix = {
        "max_timestamp": meta["maxTimestamp"],
        "bbox_size_hav_m": meta["bboxSizeHavM"],
        "bbox_size_wgs_m": meta["bboxSizeWgsM"],
        "bbox_area_km2": round(meta["bboxSizeWgsM"][0] * meta["bboxSizeWgsM"][1] / 1e6, 3),
        "kept_ways": kw,
        "name_coverage_seg_pct": round(name_tagged_segs / m * 100.0, 2),
        "maxspeed_coverage_way_pct": round(f["maxspeed_present_ways"] / kw * 100.0, 2),
        "oneway_explicit_way_pct": round((kw - f["oneway_tag_counts"].get("<none>", 0)) / kw * 100.0, 2),
        "oneway_moto_no_way_pct": round(f["oneway_moto_no_ways"] / kw * 100.0, 2),
        "weekend_cond_way_pct": round(f["weekend_closed_ways"] / kw * 100.0, 2),
        "bridge_ways": f["bridge_ways"],
        "layer_nonzero_ways": f["layer_nonzero_ways"],
        "circular_ways": f["circular_ways"],
    }

    out = {
        "env": env,
        "meta_funnel": f,
        "quality_matrix": quality_matrix,
        "topology": topology,
        "crs": crs_summary,
        "consistency_ieee754": {
            "arcs_checked": g_car.size(),
            "targets_checked": n,
            "triples_checked": g_car.size() * n,
            "max_violation_m": max_violation,
            "positive_violations_cnt": violation_cnt,
        },
        "all_pairs_buckets": buckets_out,
        "red_hist_10pct": red_hist,
        "detour_ratio_stats": {
            "count": len(detour_ratios),
            "mean": round(st.mean(detour_ratios), 3),
            "median": round(st.median(detour_ratios), 3),
            "p95": round(sorted(detour_ratios)[int(0.95 * len(detour_ratios))], 3),
            "max": round(max(detour_ratios), 3),
        },
        "bfs_full_network": {
            "reachable_distinct_pairs": len(reach_rows),
            "bfs_longer_cnt": bfs_longer_cnt,
            "bfs_longer_pct": round(bfs_longer_cnt / len(reach_rows) * 100.0, 2),
            "bfs_same_cnt": bfs_same_cnt,
            "extra_mean_m": round(st.mean(bfs_extra_m), 2),
            "extra_median_m": round(st.median(bfs_extra_m), 2),
            "extra_max_m": round(max(bfs_extra_m), 2),
            "extra_mean_pct": round(st.mean(bfs_extra_pct), 2),
            "extra_max_pct": round(max(bfs_extra_pct), 2),
            "max_example": bfs_max_ex,
        },
        "policy_full_network": {
            "distinct_pairs": len(all_pairs_rows),
            "undir_changed_cnt": undir_changed,
            "undir_changed_pct_of_reach": round(undir_changed / len(reach_rows) * 100.0, 2),
            "undir_newly_reach_cnt": undir_newly_reach,
            "undir_penalty_mean_m": round(st.mean(undir_penalties_m), 2),
            "undir_penalty_max_m": round(max(undir_penalties_m), 2),
            "undir_ratio_mean": round(st.mean(undir_penalties_ratio), 3),
            "undir_ratio_max": round(max(undir_penalties_ratio), 3),
            "moto_shorter_cnt": moto_shorter,
            "moto_shorter_pct_of_reach": round(moto_shorter / len(reach_rows) * 100.0, 2),
            "moto_newly_reach_cnt": moto_newly_reach,
            "moto_saving_mean_m": round(st.mean(moto_savings_m), 2),
            "moto_saving_max_m": round(max(moto_savings_m), 2),
            "wknd_lost_cnt": wknd_lost,
            "wknd_lost_pct_of_reach": round(wknd_lost / len(reach_rows) * 100.0, 2),
            "wknd_longer_cnt": wknd_longer,
            "wknd_longer_pct_of_reach": round(wknd_longer / len(reach_rows) * 100.0, 2),
            "wknd_extra_mean_m": round(st.mean(wknd_extra_m), 2) if wknd_extra_m else 0.0,
            "wknd_extra_max_m": round(max(wknd_extra_m), 2) if wknd_extra_m else 0.0,
            "restr_sample_tested": restr_total_tested,
            "restr_affected_cnt": restr_affected_pairs,
            "restr_affected_pct": round(restr_affected_pairs / restr_total_tested * 100.0, 2) if restr_total_tested else 0.0,
            "restr_lost_cnt": restr_lost_pairs,
            "restr_lost_pct": round(restr_lost_pairs / restr_total_tested * 100.0, 2) if restr_total_tested else 0.0,
            "restr_extra_mean_m": round(st.mean(restr_extra_m), 2) if restr_extra_m else 0.0,
            "restr_extra_max_m": round(max(restr_extra_m), 2) if restr_extra_m else 0.0,
            "time_sample_sources": len(sampled_src),
            "time_diff_route_cnt": time_diff_route_cnt,
        },
        "ablation_bench": ablation,
        "fractal_ways": fractal_ways,
        "raster_bench": raster_bench,
        "boundary_sensitivity": boundary_exp,
        "voronoi_vs_network": voronoi,
        "curated_scenarios": curated,
        "route_232_404_detail": route_232_detail,
        "scatter_sample": scatter_sample,
        "out_reach_counts": out_reach,
    }

    (WORK / "metrics.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    elapsed = time.perf_counter() - t0
    print(f"=== Done in {elapsed:.1f}s -> work/metrics.json ===")
    print("Key highlights:")
    print(f"  BFS longer: {bfs_longer_cnt}/{len(reach_rows)} ({out['bfs_full_network']['bfs_longer_pct']}%), mean+{out['bfs_full_network']['extra_mean_m']} m, max+{out['bfs_full_network']['extra_max_m']} m")
    print(f"  IEEE-754 max violation: {max_violation:.3e} m (count > 0: {violation_cnt})")
    print(f"  WGS-84 flips (54 src, {total_crs_pairs} pairs): {len(flips_wgs)} -> {flips_wgs[:2]}")
    print(f"  Euclid-deg suboptimal: {flips_deg}/{total_crs_pairs} ({crs_summary['flip_test']['euclid_deg_suboptimal_pct']}%)")
    print(f"  Undir changed: {undir_changed} ({out['policy_full_network']['undir_changed_pct_of_reach']}%), newly reach: {undir_newly_reach}")
    print(f"  Moto shorter: {moto_shorter} ({out['policy_full_network']['moto_shorter_pct_of_reach']}%), newly reach: {moto_newly_reach}")
    print(f"  Weekend lost: {wknd_lost} ({out['policy_full_network']['wknd_lost_pct_of_reach']}%), longer: {wknd_longer}")
    print(f"  Restrictions sample ({restr_total_tested}): affected={restr_affected_pairs}, lost={restr_lost_pairs}")
    print(f"  Curated 09_restr_ex={curated['09_restr_ex']}")
    print(f"  Curated 10_wknd_ex={curated['10_wknd_ex']}")
    print(f"  Curated 11_time_ex={curated['11_time_ex']}")
    print(f"  Voronoi diff Euc vs Dir: {diff_euc_dir}/{n - unreach_from_fac} ({voronoi['diff_euc_vs_dir_pct']}%)")
    print(f"  Boundary: {[(b['inset_m'], b['nodes'], b['lost_pct'], b['detour_cnt']) for b in boundary_exp]}")
    print(f"  Ablation summary:")
    for k, v in ablation.items():
        print(f"    {k:20s}: subopt={v['subopt_pct']:5.2f}%, settled={v['settled_mean']:6.2f}, us={v['per_query_us_median']:6.1f}")


if __name__ == "__main__":
    main()
