"""Trích xuất mạng đường OpenStreetMap (XML) sang dữ liệu GIS & demo ngoại tuyến.

Sử dụng hoàn toàn thư viện chuẩn Python 3.9+.
- Bảo toàn tương thích ngược tuyệt đối với window.NET.nodes và window.NET.edges (chỉ số 0..N-1).
- Bổ sung: siêu dữ liệu nút/đoạn (osm_id, highway, maxspeed, oneway:motorcycle, conditional,
  bridge/tunnel/layer, is_pseudo, WCC/SCC), quan hệ cấm rẽ (type=restriction), lớp nền bản đồ
  ngoại tuyến (công trình, công viên, lối đi bộ, địa danh) và xuất chuẩn GIS (GeoJSON, CSV
  bảng cung-nút có dấu theo giáo trình HTTTKG-04B tr. 23).
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict, deque
from pathlib import Path

BASE = Path(__file__).resolve().parent
R_EARTH = 6371000.0
WGS84_A = 6378137.0
WGS84_F = 1.0 / 298.257223563
WGS84_B = WGS84_A * (1.0 - WGS84_F)

KEEP_HIGHWAYS = [
    "primary", "secondary", "tertiary",
    "residential", "unclassified", "living_street",
    "primary_link", "secondary_link", "tertiary_link",
]
DENY_ACCESS = {"private", "no", "customers", "delivery", "destination"}
FALLBACK_SPEED_KMH = {
    "primary": 50, "primary_link": 40,
    "secondary": 50, "secondary_link": 40,
    "tertiary": 40, "tertiary_link": 35,
    "residential": 30, "unclassified": 30,
    "living_street": 20,
}


def haversine_m(p1: tuple[float, float], p2: tuple[float, float]) -> float:
    lon1, lat1 = map(math.radians, p1)
    lon2, lat2 = map(math.radians, p2)
    dphi = lat2 - lat1
    dlam = lon2 - lon1
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlam / 2.0) ** 2
    )
    return 2.0 * R_EARTH * math.asin(min(1.0, math.sqrt(a)))


def vincenty_wgs84_m(p1: tuple[float, float], p2: tuple[float, float]) -> float:
    """Khoảng cách trắc địa trên ellipsoid WGS-84 theo công thức lặp Vincenty."""
    lon1, lat1 = map(math.radians, p1)
    lon2, lat2 = map(math.radians, p2)
    if lon1 == lon2 and lat1 == lat2:
        return 0.0
    u1 = math.atan((1.0 - WGS84_F) * math.tan(lat1))
    u2 = math.atan((1.0 - WGS84_F) * math.tan(lat2))
    L = lon2 - lon1
    lam = L
    sin_u1, cos_u1 = math.sin(u1), math.cos(u1)
    sin_u2, cos_u2 = math.sin(u2), math.cos(u2)
    for _ in range(100):
        sin_lam, cos_lam = math.sin(lam), math.cos(lam)
        sin_sig = math.hypot(
            cos_u2 * sin_lam,
            cos_u1 * sin_u2 - sin_u1 * cos_u2 * cos_lam,
        )
        if sin_sig == 0.0:
            return 0.0
        cos_sig = sin_u1 * sin_u2 + cos_u1 * cos_u2 * cos_lam
        sig = math.atan2(sin_sig, cos_sig)
        sin_alpha = cos_u1 * cos_u2 * sin_lam / sin_sig
        cos2_alpha = 1.0 - sin_alpha * sin_alpha
        if cos2_alpha == 0.0:
            cos_2sig_m = 0.0
        else:
            cos_2sig_m = cos_sig - 2.0 * sin_u1 * sin_u2 / cos2_alpha
        C = WGS84_F / 16.0 * cos2_alpha * (4.0 + WGS84_F * (4.0 - 3.0 * cos2_alpha))
        lam_prev = lam
        lam = L + (1.0 - C) * WGS84_F * sin_alpha * (
            sig + C * sin_sig * (cos_2sig_m + C * cos_sig * (-1.0 + 2.0 * cos_2sig_m ** 2))
        )
        if abs(lam - lam_prev) < 1e-12:
            break
    u_sq = cos2_alpha * (WGS84_A ** 2 - WGS84_B ** 2) / (WGS84_B ** 2)
    A = 1.0 + u_sq / 16384.0 * (4096.0 + u_sq * (-768.0 + u_sq * (320.0 - 175.0 * u_sq)))
    B = u_sq / 1024.0 * (256.0 + u_sq * (-128.0 + u_sq * (74.0 - 47.0 * u_sq)))
    delta_sig = B * sin_sig * (
        cos_2sig_m
        + B / 4.0 * (
            cos_sig * (-1.0 + 2.0 * cos_2sig_m ** 2)
            - B / 6.0 * cos_2sig_m * (-3.0 + 4.0 * sin_sig ** 2) * (-3.0 + 4.0 * cos_2sig_m ** 2)
        )
    )
    return WGS84_B * A * (sig - delta_sig)


def parse_maxspeed(val: str | None, hw: str) -> tuple[float, bool]:
    if val:
        s = val.strip().lower()
        if s.endswith("km/h"):
            s = s[:-4].strip()
        try:
            v = float(s.replace(",", "."))
            if 5.0 <= v <= 130.0:
                return v, True
        except ValueError:
            pass
    return float(FALLBACK_SPEED_KMH.get(hw, 30)), False


def compute_wcc_scc(n: int, directed_edges: list[tuple[int, int]]) -> tuple[list[int], list[int]]:
    # WCC
    undir = [[] for _ in range(n)]
    adj = [[] for _ in range(n)]
    radj = [[] for _ in range(n)]
    for u, v in directed_edges:
        undir[u].append(v)
        undir[v].append(u)
        adj[u].append(v)
        radj[v].append(u)

    wcc = [-1] * n
    cid = 0
    for i in range(n):
        if wcc[i] != -1:
            continue
        q = deque([i])
        wcc[i] = cid
        while q:
            u = q.popleft()
            for v in undir[u]:
                if wcc[v] == -1:
                    wcc[v] = cid
                    q.append(v)
        cid += 1

    # Kosaraju SCC (iterative to avoid recursion limits on larger maps)
    visited = [False] * n
    order = []
    for s in range(n):
        if visited[s]:
            continue
        stack = [(s, 0)]
        visited[s] = True
        while stack:
            u, idx = stack[-1]
            if idx < len(adj[u]):
                stack[-1] = (u, idx + 1)
                v = adj[u][idx]
                if not visited[v]:
                    visited[v] = True
                    stack.append((v, 0))
            else:
                stack.pop()
                order.append(u)

    scc = [-1] * n
    sid = 0
    for s in reversed(order):
        if scc[s] != -1:
            continue
        stack = [s]
        scc[s] = sid
        while stack:
            u = stack.pop()
            for v in radj[u]:
                if scc[v] == -1:
                    scc[v] = sid
                    stack.append(v)
        sid += 1

    # Remap component IDs so 0 is always the largest component
    wcc_counts = Counter(wcc)
    wcc_remap = {old: new for new, (old, _) in enumerate(wcc_counts.most_common())}
    scc_counts = Counter(scc)
    scc_remap = {old: new for new, (old, _) in enumerate(scc_counts.most_common())}
    return [wcc_remap[c] for c in wcc], [scc_remap[c] for c in scc]


def norm_tags(elem: ET.Element) -> dict[str, str]:
    return {t.attrib["k"].strip(): t.attrib["v"].strip() for t in elem.findall("tag")}


def parse_oneway_flag(tags: dict[str, str]) -> tuple[str, bool, bool]:
    """Trả (raw_direction, is_oneway_car, reverse_refs)."""
    hw = tags.get("highway", "").lower()
    junc = tags.get("junction", "").lower()
    default_ow = "yes" if (junc in ("roundabout", "circular") or hw in ("motorway", "motorway_link")) else "no"
    direction = tags.get("oneway", default_ow).strip().lower()
    if direction in ("yes", "1", "true"):
        return direction, True, False
    if direction == "-1":
        return direction, True, True
    return direction, False, False


def is_weekend_closed(tags: dict[str, str]) -> bool:
    for k in ("motor_vehicle:conditional", "motorcar:conditional", "vehicle:conditional", "access:conditional"):
        v = tags.get(k, "").lower()
        if v.startswith("no") and ("fr" in v or "sa" in v or "su" in v):
            return True
    return False


def quantize_pt(lon: float, lat: float, bbox: tuple[float, float, float, float]) -> tuple[int, int]:
    minlon, minlat, maxlon, maxlat = bbox
    qx = int(round((lon - minlon) / (maxlon - minlon) * 10000))
    qy = int(round((lat - minlat) / (maxlat - minlat) * 10000))
    return qx, qy


def extract(
    osm_path: Path,
    bbox_override: tuple[float, float, float, float] | None = None,
    write_exports: bool = True,
    out_js: Path | None = None,
) -> dict:
    root = ET.parse(osm_path).getroot()
    bounds_el = root.find("bounds")
    if bbox_override is not None:
        bbox = bbox_override
    elif bounds_el is not None:
        bbox = (
            float(bounds_el.attrib["minlon"]),
            float(bounds_el.attrib["minlat"]),
            float(bounds_el.attrib["maxlon"]),
            float(bounds_el.attrib["maxlat"]),
        )
    else:
        raise ValueError("Không tìm thấy thẻ <bounds> trong map.osm và không có --bbox.")
    minlon, minlat, maxlon, maxlat = bbox

    all_nodes: dict[str, tuple[float, float]] = {}
    in_bbox_nodes: dict[str, tuple[float, float]] = {}
    max_ts = ""
    pois = []

    for node in root.findall("node"):
        nid = node.attrib["id"]
        x, y = float(node.attrib["lon"]), float(node.attrib["lat"])
        all_nodes[nid] = (x, y)
        ts = node.attrib.get("timestamp", "")
        if ts > max_ts:
            max_ts = ts
        if minlon <= x <= maxlon and minlat <= y <= maxlat:
            in_bbox_nodes[nid] = (x, y)
            tags = norm_tags(node)
            name = tags.get("name")
            if name:
                kind = (
                    tags.get("historic")
                    or tags.get("tourism")
                    or tags.get("amenity")
                    or tags.get("place")
                )
                if kind in (
                    "marketplace", "townhall", "temple", "place_of_worship",
                    "monument", "memorial", "gate", "city_gate", "attraction",
                    "museum", "theatre", "hospital", "police", "school",
                    "park", "square", "quarter", "neighbourhood",
                ):
                    pois.append([round(x, 6), round(y, 6), kind, name])

    ids: dict[str, int] = {}
    id_to_osm: list[str] = []
    edges: list[list] = []
    edge_meta: list[dict] = []
    way_to_edges: dict[str, list[int]] = defaultdict(list)

    # Funnel counters
    total_ways = 0
    hw_total_counts: Counter = Counter()
    access_dropped: Counter = Counter()
    area_dropped = 0
    kept_ways = 0
    kept_hw_counts: Counter = Counter()
    oneway_tag_counts: Counter = Counter()
    oneway_moto_no = 0
    weekend_closed_ways = 0
    maxspeed_present_ways = 0
    bridge_ways = 0
    tunnel_ways = 0
    layer_nonzero_ways = 0
    circular_ways = 0
    boundary_cut_segments = 0

    # Background context layers (offline cartography)
    buildings: list[list[int]] = []
    parks: list[list[int]] = []
    footways: list[list[int]] = []

    for way in root.findall("way"):
        total_ways += 1
        wid = way.attrib["id"]
        ts = way.attrib.get("timestamp", "")
        if ts > max_ts:
            max_ts = ts
        tags = norm_tags(way)
        refs = [n.attrib["ref"] for n in way.findall("nd")]

        # Context geometry extraction
        in_any = any(r in in_bbox_nodes for r in refs)
        if in_any and len(refs) >= 2:
            if "building" in tags and len(refs) >= 3:
                pts_q: list[int] = []
                last_q = None
                for r in refs:
                    p = all_nodes.get(r)
                    if not p:
                        continue
                    q = quantize_pt(p[0], p[1], bbox)
                    if q != last_q:
                        pts_q.extend(q)
                        last_q = q
                if len(pts_q) >= 6:
                    # Drop duplicate closing point (Canvas closePath handles it)
                    if pts_q[0] == pts_q[-2] and pts_q[1] == pts_q[-1]:
                        pts_q = pts_q[:-2]
                    if len(pts_q) >= 6:
                        buildings.append(pts_q)
            elif (
                tags.get("leisure") in ("park", "garden")
                or tags.get("landuse") in ("grass", "forest", "recreation_ground")
                or tags.get("natural") == "wood"
            ) and len(refs) >= 3:
                pts_q = []
                last_q = None
                for r in refs:
                    p = all_nodes.get(r)
                    if not p:
                        continue
                    q = quantize_pt(p[0], p[1], bbox)
                    if q != last_q:
                        pts_q.extend(q)
                        last_q = q
                if len(pts_q) >= 6:
                    parks.append(pts_q)
            elif tags.get("highway") in ("footway", "pedestrian", "steps", "path"):
                pts_q = []
                last_q = None
                for r in refs:
                    p = all_nodes.get(r)
                    if not p:
                        continue
                    q = quantize_pt(p[0], p[1], bbox)
                    if q != last_q:
                        pts_q.extend(q)
                        last_q = q
                if len(pts_q) >= 4:
                    footways.append(pts_q)

        # Road network extraction
        hw = tags.get("highway", "").lower()
        if not hw:
            continue
        hw_total_counts[hw] += 1
        if hw not in KEEP_HIGHWAYS:
            continue
        if tags.get("area", "").lower() == "yes":
            area_dropped += 1
            continue
        access = next(
            (tags[k].lower() for k in ("motorcar", "motor_vehicle", "vehicle", "access") if k in tags),
            "yes",
        )
        if access in DENY_ACCESS:
            access_dropped[access] += 1
            continue

        raw_dir, is_one_car, rev = parse_oneway_flag(tags)
        junc = tags.get("junction", "").lower()
        if junc == "circular":
            circular_ways += 1
        if rev:
            refs = list(reversed(refs))

        moto_ow_tag = tags.get("oneway:motorcycle", "").lower()
        if moto_ow_tag == "no":
            is_one_moto = False
        elif moto_ow_tag in ("yes", "1", "true"):
            is_one_moto = True
        else:
            is_one_moto = is_one_car

        wk_closed = is_weekend_closed(tags)
        spd_kmh, has_spd = parse_maxspeed(tags.get("maxspeed"), hw)
        is_bridge = tags.get("bridge", "").lower() not in ("", "no")
        is_tunnel = tags.get("tunnel", "").lower() not in ("", "no")
        layer = 0
        try:
            layer = int(tags.get("layer", "0"))
        except ValueError:
            layer = 0

        seg_added = 0
        for a, b in zip(refs, refs[1:]):
            a_in = a in in_bbox_nodes
            b_in = b in in_bbox_nodes
            if a_in != b_in:
                boundary_cut_segments += 1
            if not a_in or not b_in:
                continue
            pa = in_bbox_nodes[a]
            pb = in_bbox_nodes[b]
            if pa == pb:
                continue
            if a not in ids:
                ids[a] = len(ids)
                id_to_osm.append(a)
            if b not in ids:
                ids[b] = len(ids)
                id_to_osm.append(b)
            i, j = ids[a], ids[b]
            name = tags.get("name", "Đường chưa có tên")
            eidx = len(edges)
            edges.append([i, j, name, is_one_car])
            hav = haversine_m(pa, pb)
            wgs = vincenty_wgs84_m(pa, pb)
            edge_meta.append({
                "way": wid,
                "hw": hw,
                "oneCar": is_one_car,
                "oneMoto": is_one_moto,
                "motoNo": moto_ow_tag == "no",
                "oneRaw": tags.get("oneway", ""),
                "junc": junc,
                "spd": spd_kmh,
                "hasSpd": has_spd,
                "wkClosed": wk_closed,
                "condRaw": tags.get("motor_vehicle:conditional", tags.get("motorcar:conditional", "")),
                "bridge": is_bridge,
                "tunnel": is_tunnel,
                "layer": layer,
                "hav": hav,
                "wgs": wgs,
                "timeS": hav / (spd_kmh / 3.6),
                "surface": tags.get("surface", ""),
            })
            way_to_edges[wid].append(eidx)
            seg_added += 1

        if seg_added > 0:
            kept_ways += 1
            kept_hw_counts[hw] += 1
            oneway_tag_counts[tags.get("oneway", "<none>").lower()] += 1
            if moto_ow_tag == "no":
                oneway_moto_no += 1
            if wk_closed:
                weekend_closed_ways += 1
            if has_spd:
                maxspeed_present_ways += 1
            if is_bridge:
                bridge_ways += 1
            if is_tunnel:
                tunnel_ways += 1
            if layer != 0:
                layer_nonzero_ways += 1

    nodes = [[in_bbox_nodes[k][0], in_bbox_nodes[k][1]] for k in id_to_osm]
    n_nodes = len(nodes)
    n_edges = len(edges)

    # Check parallel edges and self-loops
    dir_seen = set()
    undir_seen = set()
    parallel_dir = 0
    parallel_undir = 0
    self_loops = 0
    directed_pairs: list[tuple[int, int]] = []
    in_deg = [0] * n_nodes
    out_deg = [0] * n_nodes
    undir_deg = [0] * n_nodes
    inc_edges: list[list[int]] = [[] for _ in range(n_nodes)]
    for eidx, (u, v, name, one) in enumerate(edges):
        if u == v:
            self_loops += 1
        ukey = (min(u, v), max(u, v))
        if ukey in undir_seen:
            parallel_undir += 1
        undir_seen.add(ukey)
        undir_deg[u] += 1
        undir_deg[v] += 1
        inc_edges[u].append(eidx)
        inc_edges[v].append(eidx)
        for du, dv in ((u, v),) if one else ((u, v), (v, u)):
            if (du, dv) in dir_seen:
                parallel_dir += 1
            dir_seen.add((du, dv))
            directed_pairs.append((du, dv))
            out_deg[du] += 1
            in_deg[dv] += 1

    wcc_ids, scc_ids = compute_wcc_scc(n_nodes, directed_pairs)

    # Pseudo-node classification (for degree == 2 undirected nodes)
    pseudo_pure = 0
    pseudo_way_join = 0
    attr_change_deg2 = 0
    node_meta_rows = []
    for u in range(n_nodes):
        p_kind = 0  # 0=not deg2, 1=pure shape, 2=same attr way-join, 3=attr change
        if undir_deg[u] == 2:
            e0, e1 = inc_edges[u]
            m0, m1 = edge_meta[e0], edge_meta[e1]
            same_attr = (
                m0["hw"] == m1["hw"]
                and edges[e0][2] == edges[e1][2]
                and m0["oneCar"] == m1["oneCar"]
                and m0["oneMoto"] == m1["oneMoto"]
                and m0["wkClosed"] == m1["wkClosed"]
                and m0["spd"] == m1["spd"]
                and m0["bridge"] == m1["bridge"]
                and m0["layer"] == m1["layer"]
            )
            if same_attr and m0["way"] == m1["way"]:
                p_kind = 1
                pseudo_pure += 1
            elif same_attr:
                p_kind = 2
                pseudo_way_join += 1
            else:
                p_kind = 3
                attr_change_deg2 += 1
        node_meta_rows.append([
            id_to_osm[u],
            in_deg[u],
            out_deg[u],
            undir_deg[u],
            p_kind,
            wcc_ids[u],
            scc_ids[u],
        ])

    # Extract turn restrictions touching kept ways
    restrictions_raw = []
    restrictions_mapped = []
    total_restr_rels = 0
    restr_cond_total = 0
    restr_touching_kept = 0
    restr_uncond_active = 0
    restr_cond_active = 0
    restr_moto_exc = 0
    restr_type_counts: Counter = Counter()

    for rel in root.findall("relation"):
        tags = norm_tags(rel)
        if tags.get("type") != "restriction":
            continue
        total_restr_rels += 1
        r_type = tags.get("restriction") or tags.get("restriction:motorcar") or ""
        is_cond = any("conditional" in k for k in tags)
        if is_cond:
            restr_cond_total += 1
        if not r_type:
            # Handle conditional-only restriction: e.g. restriction:conditional = no_right_turn @ (...)
            r_cond_val = tags.get("restriction:conditional", "")
            r_type = r_cond_val.split("@")[0].strip() if r_cond_val else "unknown"
        restr_type_counts[r_type] += 1
        exc_raw = tags.get("except", "").lower()
        exc_set = {x.strip() for x in exc_raw.split(";") if x.strip()}
        exc_moto = "motorcycle" in exc_set or "moped" in exc_set
        from_ways = [m.attrib["ref"] for m in rel.findall("member") if m.attrib.get("role") == "from" and m.attrib.get("type") == "way"]
        via_nodes = [m.attrib["ref"] for m in rel.findall("member") if m.attrib.get("role") == "via" and m.attrib.get("type") == "node"]
        to_ways = [m.attrib["ref"] for m in rel.findall("member") if m.attrib.get("role") == "to" and m.attrib.get("type") == "way"]
        touches = any(w in way_to_edges for w in from_ways) or any(w in way_to_edges for w in to_ways)
        if touches:
            restr_touching_kept += 1
        only_motorcar = "restriction:motorcar" in tags and "restriction" not in tags
        restrictions_raw.append({
            "rel_id": rel.attrib["id"],
            "type": r_type,
            "is_cond": is_cond,
            "cond_raw": tags.get("restriction:conditional", ""),
            "only_motorcar": only_motorcar,
            "except": exc_raw,
            "exc_moto": exc_moto,
            "from_ways": ";".join(from_ways),
            "via_nodes": ";".join(via_nodes),
            "to_ways": ";".join(to_ways),
            "touches_kept": touches,
        })
        if not (from_ways and via_nodes and to_ways):
            continue
        for fw in from_ways:
            for vn in via_nodes:
                if vn not in ids:
                    continue
                vidx = ids[vn]
                for tw in to_ways:
                    f_edges = [e for e in way_to_edges.get(fw, []) if edges[e][0] == vidx or edges[e][1] == vidx]
                    t_edges = [e for e in way_to_edges.get(tw, []) if edges[e][0] == vidx or edges[e][1] == vidx]
                    for fe in f_edges:
                        fu = edges[fe][1] if edges[fe][0] == vidx else edges[fe][0]
                        for te in t_edges:
                            tu = edges[te][1] if edges[te][0] == vidx else edges[te][0]
                            if fu == tu and r_type != "no_u_turn":
                                continue
                            # Check directionality feasibility (at least as undirected edge touch)
                            restrictions_mapped.append([
                                fu, vidx, tu, r_type,
                                1 if is_cond else 0,
                                1 if exc_moto else 0,
                                1 if only_motorcar else 0,
                                rel.attrib["id"],
                            ])
                            if is_cond:
                                restr_cond_active += 1
                            else:
                                restr_uncond_active += 1
                            if exc_moto:
                                restr_moto_exc += 1

    # Deduplicate mapped restrictions cleanly
    dedup_r = {}
    for row in restrictions_mapped:
        key = (row[0], row[1], row[2], row[3], row[4], row[5], row[6])
        if key not in dedup_r:
            dedup_r[key] = row
    restrictions_compact = [r[:7] for r in dedup_r.values()]

    # Compact edgeMeta rows for data.js:
    # [way_id, hw_code, spd_kmh, has_spd(0/1), one_moto(0/1), moto_no(0/1), wk_closed(0/1), layer, bridge(0/1), len_hav, len_wgs]
    hw_codes = {h: idx for idx, h in enumerate(KEEP_HIGHWAYS)}
    edge_meta_rows = [
        [
            m["way"],
            hw_codes[m["hw"]],
            int(m["spd"]) if m["spd"].is_integer() else round(m["spd"], 1),
            1 if m["hasSpd"] else 0,
            1 if m["oneMoto"] else 0,
            1 if m["motoNo"] else 0,
            1 if m["wkClosed"] else 0,
            m["layer"],
            1 if m["bridge"] else 0,
            round(m["hav"], 6),
            round(m["wgs"], 6),
        ]
        for m in edge_meta
    ]

    bbox_w_m = haversine_m((minlon, (minlat + maxlat) / 2), (maxlon, (minlat + maxlat) / 2))
    bbox_h_m = haversine_m(((minlon + maxlon) / 2, minlat), ((minlon + maxlon) / 2, maxlat))
    bbox_w_wgs = vincenty_wgs84_m((minlon, (minlat + maxlat) / 2), (maxlon, (minlat + maxlat) / 2))
    bbox_h_wgs = vincenty_wgs84_m(((minlon + maxlon) / 2, minlat), ((minlon + maxlon) / 2, maxlat))

    meta = {
        "bbox": [minlon, minlat, maxlon, maxlat],
        "bboxSizeHavM": [round(bbox_w_m, 2), round(bbox_h_m, 2)],
        "bboxSizeWgsM": [round(bbox_w_wgs, 2), round(bbox_h_wgs, 2)],
        "maxTimestamp": max_ts,
        "hwClasses": KEEP_HIGHWAYS,
        "nodeMetaCols": ["osm_id", "in_deg", "out_deg", "undir_deg", "pseudo_kind", "wcc_id", "scc_id"],
        "edgeMetaCols": ["way_id", "hw_idx", "spd_kmh", "has_spd", "one_moto", "moto_no", "wk_closed", "layer", "bridge", "hav_m", "wgs_m"],
        "restrCols": ["from_node", "via_node", "to_node", "type", "is_cond", "exc_moto", "only_car"],
        "funnel": {
            "total_nodes": len(all_nodes),
            "in_bbox_nodes": len(in_bbox_nodes),
            "total_ways": total_ways,
            "highway_ways": sum(hw_total_counts.values()),
            "hw_total_counts": dict(hw_total_counts),
            "area_dropped": area_dropped,
            "access_dropped": dict(access_dropped),
            "kept_ways": kept_ways,
            "kept_hw_counts": dict(kept_hw_counts),
            "oneway_tag_counts": dict(oneway_tag_counts),
            "oneway_moto_no_ways": oneway_moto_no,
            "weekend_closed_ways": weekend_closed_ways,
            "maxspeed_present_ways": maxspeed_present_ways,
            "bridge_ways": bridge_ways,
            "tunnel_ways": tunnel_ways,
            "layer_nonzero_ways": layer_nonzero_ways,
            "circular_ways": circular_ways,
            "boundary_cut_segments": boundary_cut_segments,
            "total_restr_rels": total_restr_rels,
            "restr_cond_total": restr_cond_total,
            "restr_touching_kept": restr_touching_kept,
            "restr_active_mapped": len(restrictions_compact),
            "restr_uncond_mapped": sum(1 for r in restrictions_compact if r[4] == 0),
            "restr_cond_mapped": sum(1 for r in restrictions_compact if r[4] == 1),
            "restr_type_counts": dict(restr_type_counts),
            "self_loops": self_loops,
            "parallel_dir": parallel_dir,
            "parallel_undir": parallel_undir,
            "pseudo_pure": pseudo_pure,
            "pseudo_way_join": pseudo_way_join,
            "attr_change_deg2": attr_change_deg2,
            "buildings": len(buildings),
            "parks": len(parks),
            "footways": len(footways),
            "pois": len(pois),
        },
    }

    net = {
        "nodes": nodes,
        "edges": edges,
        "title": "Phố cổ Hà Nội",
        "source": "© OpenStreetMap contributors • ODbL 1.0",
        "meta": meta,
        "nodeMeta": node_meta_rows,
        "edgeMeta": edge_meta_rows,
        "restrictions": restrictions_compact,
        "context": {
            "b": buildings,
            "p": parks,
            "f": footways,
            "pois": pois,
        },
    }

    if out_js is not None:
        out_js.write_text("window.NET=" + json.dumps(net, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")

    if write_exports:
        exp = BASE / "gis_exports"
        exp.mkdir(parents=True, exist_ok=True)
        # 1. GeoJSON Nodes (RFC 7946 WGS 84)
        nodes_fc = {
            "type": "FeatureCollection",
            "name": "hanoi_old_quarter_nodes",
            "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
            "features": [
                {
                    "type": "Feature",
                    "id": i,
                    "geometry": {"type": "Point", "coordinates": nodes[i]},
                    "properties": {
                        "node_id": i,
                        "osm_id": node_meta_rows[i][0],
                        "in_deg": node_meta_rows[i][1],
                        "out_deg": node_meta_rows[i][2],
                        "undir_deg": node_meta_rows[i][3],
                        "pseudo_kind": node_meta_rows[i][4],
                        "wcc_id": node_meta_rows[i][5],
                        "scc_id": node_meta_rows[i][6],
                    },
                }
                for i in range(n_nodes)
            ],
        }
        (exp / "nodes.geojson").write_text(json.dumps(nodes_fc, ensure_ascii=False), encoding="utf-8")

        # 2. GeoJSON Edges
        edges_fc = {
            "type": "FeatureCollection",
            "name": "hanoi_old_quarter_edges",
            "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
            "features": [
                {
                    "type": "Feature",
                    "id": eidx,
                    "geometry": {"type": "LineString", "coordinates": [nodes[edges[eidx][0]], nodes[edges[eidx][1]]]},
                    "properties": {
                        "chain_id": eidx + 1,
                        "from_node": edges[eidx][0],
                        "to_node": edges[eidx][1],
                        "name": edges[eidx][2],
                        "oneway_car": edges[eidx][3],
                        "oneway_moto": edge_meta[eidx]["oneMoto"],
                        "highway": edge_meta[eidx]["hw"],
                        "osm_way_id": edge_meta[eidx]["way"],
                        "maxspeed_kmh": edge_meta[eidx]["spd"],
                        "maxspeed_tagged": edge_meta[eidx]["hasSpd"],
                        "weekend_closed": edge_meta[eidx]["wkClosed"],
                        "bridge": edge_meta[eidx]["bridge"],
                        "layer": edge_meta[eidx]["layer"],
                        "length_haversine_m": round(edge_meta[eidx]["hav"], 4),
                        "length_wgs84_m": round(edge_meta[eidx]["wgs"], 4),
                    },
                }
                for eidx in range(n_edges)
            ],
        }
        (exp / "edges.geojson").write_text(json.dumps(edges_fc, ensure_ascii=False), encoding="utf-8")

        # 3. Signed Arc-Node Tables per HTTTKG-04B p.23 (+ incoming to node, - outgoing from node)
        signed_inc: list[list[str]] = [[] for _ in range(n_nodes)]
        for eidx, (u, v, _, one) in enumerate(edges):
            cid = eidx + 1  # 1-based chain ID so +cid / -cid is unambiguous!
            signed_inc[u].append(f"-{cid}")
            signed_inc[v].append(f"+{cid}")
            if not one:
                signed_inc[v].append(f"-{cid}")
                signed_inc[u].append(f"+{cid}")

        with open(exp / "node_table.csv", "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["node_id", "osm_node_id", "lon_wgs84", "lat_wgs84", "in_deg", "out_deg", "undir_deg", "pseudo_kind", "wcc_id", "scc_id", "incident_chains_signed"])
            for i in range(n_nodes):
                nm = node_meta_rows[i]
                w.writerow([i, nm[0], f"{nodes[i][0]:.7f}", f"{nodes[i][1]:.7f}", nm[1], nm[2], nm[3], nm[4], nm[5], nm[6], " ".join(signed_inc[i])])

        with open(exp / "chain_table.csv", "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["chain_id", "osm_way_id", "from_node", "to_node", "name", "highway", "oneway_car", "oneway_moto", "maxspeed_kmh", "weekend_closed", "bridge", "layer", "len_hav_m", "len_wgs84_m"])
            for eidx, (u, v, name, one) in enumerate(edges):
                m = edge_meta[eidx]
                w.writerow([eidx + 1, m["way"], u, v, name, m["hw"], one, m["oneMoto"], m["spd"], m["wkClosed"], m["bridge"], m["layer"], f"{m['hav']:.4f}", f"{m['wgs']:.4f}"])

        with open(exp / "restrictions.csv", "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["rel_id", "type", "is_cond", "cond_raw", "only_motorcar", "except", "exc_moto", "from_ways", "via_nodes", "to_ways", "touches_kept"])
            for r in restrictions_raw:
                w.writerow([r[k] for k in ["rel_id", "type", "is_cond", "cond_raw", "only_motorcar", "except", "exc_moto", "from_ways", "via_nodes", "to_ways", "touches_kept"]])

    return net


def main() -> None:
    ap = argparse.ArgumentParser(description="Trích xuất mạng đường từ file XML OpenStreetMap.")
    ap.add_argument("--input", type=Path, default=BASE / "map.osm")
    ap.add_argument("--output", type=Path, default=BASE / "data.js")
    ap.add_argument("--bbox", type=float, nargs=4, metavar=("MINLON", "MINLAT", "MAXLON", "MAXLAT"))
    ap.add_argument("--no-exports", action="store_true")
    args = ap.parse_args()

    bbox_ov = tuple(args.bbox) if args.bbox else None
    net = extract(args.input, bbox_override=bbox_ov, write_exports=not args.no_exports, out_js=args.output)
    n = len(net["nodes"])
    m = len(net["edges"])
    one_car = sum(1 for e in net["edges"] if e[3])
    one_moto = sum(1 for em in net["edgeMeta"] if em[4] == 1)
    names = len({e[2] for e in net["edges"]})
    sz_kb = args.output.stat().st_size / 1024.0
    print(f"Nodes={n}, Edges={m}, OneCar={one_car}, TwoCar={m-one_car}, ArcsCar={m+(m-one_car)}, OneMoto={one_moto}, Names={names}")
    print(f"Restrictions mapped={len(net['restrictions'])} (uncond={net['meta']['funnel']['restr_uncond_mapped']}, cond={net['meta']['funnel']['restr_cond_mapped']})")
    print(f"Context: buildings={net['meta']['funnel']['buildings']}, parks={net['meta']['funnel']['parks']}, footways={net['meta']['funnel']['footways']}, pois={net['meta']['funnel']['pois']}")
    print(f"Wrote {args.output.name} ({sz_kb:.1f} KB)")


if __name__ == "__main__":
    main()
