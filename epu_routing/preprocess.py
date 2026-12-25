"""Preprocess OpenStreetMap XML into a normalized SQLite routing database & exports.

Builds a directed urban road network from epu_area.osm by:
1. Filtering urban drivable highway tags (excluding motorway/elevated, footway,
   steps, construction, proposed, access=private/no, and unnamed/parking service ways).
2. Handling directional tags (oneway=yes/1/true, -1, no).
3. Splitting ways at intersections (nodes appearing > 1 time across filtered ways)
   while preserving full intermediate polyline geometry.
4. Computing Haversine (R = 6,371,000 m), Vincenty WGS-84, UTM Zone 48N, and
   VN-2000 (3-deg Hanoi) lengths/coordinates for geodetic cross-validation.
5. Extracting Weakly Connected Components (retaining WCC-0) and analyzing
   Strongly Connected Components (SCC) within WCC-0.
6. Persisting into a 3NF/BCNF SQLite database (Way, Node, Edge) and CSV/JSON exports.
"""

from __future__ import annotations

import csv
import json
import sqlite3
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

import networkx as nx

from geo import (
    bbox_area_km2,
    haversine_m,
    latlon_to_utm48n,
    latlon_to_vn2000_hn,
    planar_distance_m,
    vincenty_m,
)

PRIMARY_HIGHWAYS = frozenset(
    {
        "primary",
        "secondary",
        "tertiary",
        "residential",
        "unclassified",
        "living_street",
        "primary_link",
        "secondary_link",
        "tertiary_link",
    }
)
EXCLUDED_SERVICE_SUBTYPES = frozenset({"parking_aisle", "driveway", "drive-through"})
EXCLUDED_ACCESS = frozenset({"private", "no"})

DATA_DOWNLOAD_DATE = "2026-12-24"


def classify_way(tags: Dict[str, str]) -> Tuple[bool, str]:
    """Return (keep, reason) for an OSM way's tag dictionary."""
    hw = tags.get("highway", "").strip().lower()
    if not hw:
        return False, "not_highway"

    access = tags.get("access", "").strip().lower()
    if access in EXCLUDED_ACCESS:
        return False, f"access_{access}"

    if hw in PRIMARY_HIGHWAYS:
        return True, f"highway_{hw}"

    if hw == "service":
        svc_type = tags.get("service", "").strip().lower()
        if svc_type in EXCLUDED_SERVICE_SUBTYPES:
            return False, f"service_{svc_type}"
        if "name" in tags and tags["name"].strip():
            return True, "service_named_alley"
        return False, "service_unnamed"

    if hw in {"motorway", "motorway_link"}:
        return False, "highway_motorway"
    if hw in {"footway", "steps", "pedestrian", "path", "corridor", "platform"}:
        return False, "highway_pedestrian"
    if hw in {"construction", "proposed"}:
        return False, f"highway_{hw}"
    return False, f"highway_{hw}"


def normalize_oneway(tags: Dict[str, str]) -> str:
    """Normalize OSM oneway semantics into 'yes', '-1', or 'no'."""
    ow = tags.get("oneway", "").strip().lower()
    if ow in {"yes", "1", "true"}:
        return "yes"
    if ow == "-1":
        return "-1"
    if tags.get("junction", "").strip().lower() == "roundabout" and ow != "no":
        return "yes"
    return "no"


def _polyline_length(
    coords: List[Tuple[float, float]],
    dist_fn: Callable[[float, float, float, float], float],
) -> float:
    total = 0.0
    for idx in range(len(coords) - 1):
        lat1, lon1 = coords[idx]
        lat2, lon2 = coords[idx + 1]
        total += dist_fn(lat1, lon1, lat2, lon2)
    return total


def _build_sqlite_schema(conn: sqlite3.Connection) -> None:
    """Create 3NF/BCNF relational tables Way, Node, Edge with foreign keys and indexes."""
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(
        """
        DROP TABLE IF EXISTS Edge;
        DROP TABLE IF EXISTS Node;
        DROP TABLE IF EXISTS Way;

        CREATE TABLE Way (
            way_id   INTEGER PRIMARY KEY,
            name     TEXT,
            highway  TEXT NOT NULL,
            oneway   TEXT NOT NULL CHECK (oneway IN ('yes', '-1', 'no')),
            lanes    TEXT,
            maxspeed TEXT,
            surface  TEXT
        );

        CREATE TABLE Node (
            node_id      INTEGER PRIMARY KEY,
            lat          REAL NOT NULL,
            lon          REAL NOT NULL,
            utm_easting  REAL NOT NULL,
            utm_northing REAL NOT NULL,
            vn2000_x     REAL NOT NULL,
            vn2000_y     REAL NOT NULL,
            in_degree    INTEGER NOT NULL CHECK (in_degree >= 0),
            out_degree   INTEGER NOT NULL CHECK (out_degree >= 0),
            scc_id       INTEGER NOT NULL CHECK (scc_id >= 0),
            in_bbox      INTEGER NOT NULL CHECK (in_bbox IN (0, 1))
        );

        CREATE TABLE Edge (
            edge_id       INTEGER PRIMARY KEY AUTOINCREMENT,
            from_node     INTEGER NOT NULL REFERENCES Node(node_id),
            to_node       INTEGER NOT NULL REFERENCES Node(node_id),
            way_id        INTEGER NOT NULL REFERENCES Way(way_id),
            length_m      REAL NOT NULL CHECK (length_m > 0),
            vincenty_m    REAL NOT NULL CHECK (vincenty_m > 0),
            utm_m         REAL NOT NULL CHECK (utm_m > 0),
            vn2000_m      REAL NOT NULL CHECK (vn2000_m > 0),
            is_oneway     INTEGER NOT NULL CHECK (is_oneway IN (0, 1)),
            geometry_json TEXT NOT NULL,
            UNIQUE (from_node, to_node)
        );

        CREATE INDEX idx_edge_from ON Edge(from_node);
        CREATE INDEX idx_edge_to ON Edge(to_node);
        CREATE INDEX idx_edge_way ON Edge(way_id);
        CREATE INDEX idx_node_lat_lon ON Node(lat, lon);
        CREATE INDEX idx_way_highway ON Way(highway);
        """
    )


def _extract_map_context(
    root: ET.Element,
    raw_nodes: Dict[int, Tuple[float, float]],
    bounds: Dict[str, float],
    wcc0_nodes: Dict[int, Dict[str, Any]],
) -> Dict[str, Any]:
    """Extract background buildings, green spaces, and key landmarks for visualization."""
    buildings: List[Dict[str, Any]] = []
    greens: List[Dict[str, Any]] = []
    landmark_candidates: List[Dict[str, Any]] = []

    important_amenities = {
        "university",
        "college",
        "hospital",
        "marketplace",
        "school",
        "research_institute",
        "community_centre",
        "townhall",
        "police",
        "post_office",
        "exhibition_centre",
        "fuel",
    }

    minlat, maxlat = bounds["minlat"], bounds["maxlat"]
    minlon, maxlon = bounds["minlon"], bounds["maxlon"]

    def _in_view_margin(pts: List[Tuple[float, float]], margin: float = 0.0015) -> bool:
        return any(
            (minlat - margin) <= la <= (maxlat + margin)
            and (minlon - margin) <= lo <= (maxlon + margin)
            for la, lo in pts
        )

    for elem in root:
        if elem.tag != "way":
            continue
        tags = {t.attrib["k"]: t.attrib["v"] for t in elem.findall("tag")}
        nd_refs = [int(nd.attrib["ref"]) for nd in elem.findall("nd")]
        pts = [raw_nodes[r] for r in nd_refs if r in raw_nodes]
        if len(pts) < 3:
            continue

        if "leisure" in tags and tags["leisure"] in {"park", "garden", "playground"} or tags.get(
            "landuse"
        ) in {"grass", "forest", "recreation_ground"}:
            if _in_view_margin(pts):
                greens.append(
                    {
                        "id": int(elem.attrib["id"]),
                        "name": tags.get("name", ""),
                        "coords": [[round(la, 6), round(lo, 6)] for la, lo in pts],
                    }
                )

        if "building" in tags and _in_view_margin(pts):
            buildings.append(
                {
                    "id": int(elem.attrib["id"]),
                    "name": tags.get("name", ""),
                    "type": tags.get("amenity") or tags.get("building", "yes"),
                    "coords": [[round(la, 6), round(lo, 6)] for la, lo in pts],
                }
            )

        name = tags.get("name", "").strip()
        amenity = tags.get("amenity", "").strip()
        leisure = tags.get("leisure", "").strip()
        if name and (amenity in important_amenities or leisure == "park"):
            clat = sum(p[0] for p in pts) / len(pts)
            clon = sum(p[1] for p in pts) / len(pts)
            if (minlat - 0.0005) <= clat <= (maxlat + 0.0005) and (
                minlon - 0.0005
            ) <= clon <= (maxlon + 0.0005):
                nearest_id = min(
                    wcc0_nodes,
                    key=lambda nid: haversine_m(
                        clat, clon, wcc0_nodes[nid]["lat"], wcc0_nodes[nid]["lon"]
                    ),
                )
                snap_d = haversine_m(
                    clat,
                    clon,
                    wcc0_nodes[nearest_id]["lat"],
                    wcc0_nodes[nearest_id]["lon"],
                )
                landmark_candidates.append(
                    {
                        "osm_id": int(elem.attrib["id"]),
                        "name": name,
                        "category": amenity or leisure,
                        "lat": round(clat, 7),
                        "lon": round(clon, 7),
                        "nearest_node": nearest_id,
                        "snap_distance_m": round(snap_d, 2),
                    }
                )

    # Sort landmarks putting EPU first, then alphabetically by Vietnamese name
    landmark_candidates.sort(
        key=lambda item: (0 if "điện lực" in item["name"].lower() else 1, item["name"])
    )
    return {
        "bounds": bounds,
        "buildings": buildings,
        "greens": greens,
        "landmarks": landmark_candidates,
    }


def run_preprocess(
    osm_path: Path | str,
    db_path: Path | str,
    export_dir: Path | str,
    include_map_context: bool = True,
) -> Dict[str, Any]:
    """Run the full preprocessing pipeline from OSM XML to SQLite and CSV/JSON exports."""
    osm_path = Path(osm_path)
    db_path = Path(db_path)
    export_dir = Path(export_dir)
    export_dir.mkdir(parents=True, exist_ok=True)

    tree = ET.parse(osm_path)
    root = tree.getroot()

    bounds_el = root.find("bounds")
    if bounds_el is not None:
        bounds = {
            "minlat": float(bounds_el.attrib["minlat"]),
            "minlon": float(bounds_el.attrib["minlon"]),
            "maxlat": float(bounds_el.attrib["maxlat"]),
            "maxlon": float(bounds_el.attrib["maxlon"]),
        }
    else:
        bounds = {"minlat": 0.0, "minlon": 0.0, "maxlat": 0.0, "maxlon": 0.0}

    raw_nodes: Dict[int, Tuple[float, float]] = {}
    raw_node_count = 0
    raw_way_count = 0
    raw_relation_count = 0

    raw_highway_counts: Counter[str] = Counter()
    raw_oneway_counts: Counter[str] = Counter()
    excluded_reasons: Counter[str] = Counter()
    kept_reasons: Counter[str] = Counter()

    filtered_ways: List[Dict[str, Any]] = []
    node_freq: Counter[int] = Counter()

    for elem in root:
        if elem.tag == "node":
            raw_node_count += 1
            raw_nodes[int(elem.attrib["id"])] = (
                float(elem.attrib["lat"]),
                float(elem.attrib["lon"]),
            )
        elif elem.tag == "relation":
            raw_relation_count += 1
        elif elem.tag == "way":
            raw_way_count += 1
            tags = {t.attrib["k"]: t.attrib["v"] for t in elem.findall("tag")}
            if "highway" in tags:
                raw_highway_counts[tags["highway"]] += 1
                if "oneway" in tags:
                    raw_oneway_counts[tags["oneway"]] += 1

            keep, reason = classify_way(tags)
            if not keep:
                if "highway" in tags:
                    excluded_reasons[reason] += 1
                continue

            nds = [
                int(nd.attrib["ref"])
                for nd in elem.findall("nd")
                if int(nd.attrib["ref"]) in raw_nodes
            ]
            if len(nds) < 2:
                excluded_reasons["too_few_nodes"] += 1
                continue

            kept_reasons[reason] += 1
            ow = normalize_oneway(tags)
            filtered_ways.append(
                {
                    "way_id": int(elem.attrib["id"]),
                    "name": tags.get("name", "").strip(),
                    "highway": tags.get("highway", "").strip(),
                    "oneway": ow,
                    "lanes": tags.get("lanes"),
                    "maxspeed": tags.get("maxspeed"),
                    "surface": tags.get("surface"),
                    "nds": nds,
                }
            )
            for nid in nds:
                node_freq[nid] += 1

    # Adjust bounds if missing
    if bounds_el is None and raw_nodes:
        lats = [p[0] for p in raw_nodes.values()]
        lons = [p[1] for p in raw_nodes.values()]
        bounds = {
            "minlat": min(lats),
            "minlon": min(lons),
            "maxlat": max(lats),
            "maxlon": max(lons),
        }

    # Precompute UTM and VN-2000 coordinates for nodes referenced in filtered ways
    utm_cache: Dict[int, Tuple[float, float]] = {}
    vn2k_cache: Dict[int, Tuple[float, float]] = {}
    for nid in node_freq:
        lat, lon = raw_nodes[nid]
        utm_cache[nid] = latlon_to_utm48n(lat, lon)
        vn2k_cache[nid] = latlon_to_vn2000_hn(lat, lon)

    # Split ways at intersections (node_freq > 1) and endpoints
    edge_candidates: Dict[Tuple[int, int], List[Dict[str, Any]]] = defaultdict(list)
    raw_segments_count = 0
    self_loops_skipped = 0
    kept_way_oneway_counts: Counter[str] = Counter()

    for way in filtered_ways:
        nds = way["nds"]
        ow = way["oneway"]
        kept_way_oneway_counts[ow] += 1

        split_indices = [0]
        for idx in range(1, len(nds) - 1):
            if node_freq[nds[idx]] > 1:
                split_indices.append(idx)
        split_indices.append(len(nds) - 1)

        for j in range(len(split_indices) - 1):
            a_idx, b_idx = split_indices[j], split_indices[j + 1]
            sub_nds = nds[a_idx : b_idx + 1]
            u, v = sub_nds[0], sub_nds[-1]
            if u == v:
                self_loops_skipped += 1
                continue

            latlon_pts = [raw_nodes[nid] for nid in sub_nds]
            utm_pts = [utm_cache[nid] for nid in sub_nds]
            vn2k_pts = [vn2k_cache[nid] for nid in sub_nds]

            len_hav = _polyline_length(latlon_pts, haversine_m)
            len_vin = _polyline_length(latlon_pts, vincenty_m)
            len_utm = _polyline_length(utm_pts, planar_distance_m)
            len_vn2k = _polyline_length(vn2k_pts, planar_distance_m)

            if len_hav <= 0.0:
                continue

            raw_segments_count += 1
            fwd_geom = [[round(la, 7), round(lo, 7)] for la, lo in latlon_pts]
            rev_geom = list(reversed(fwd_geom))

            def _make_edge(src: int, dst: int, geom: List[List[float]], is_ow: int) -> Dict[str, Any]:
                return {
                    "from_node": src,
                    "to_node": dst,
                    "way_id": way["way_id"],
                    "length_m": len_hav,
                    "vincenty_m": len_vin,
                    "utm_m": len_utm,
                    "vn2000_m": len_vn2k,
                    "is_oneway": is_ow,
                    "geometry": geom,
                }

            if ow == "yes":
                edge_candidates[(u, v)].append(_make_edge(u, v, fwd_geom, 1))
            elif ow == "-1":
                edge_candidates[(v, u)].append(_make_edge(v, u, rev_geom, 1))
            else:
                edge_candidates[(u, v)].append(_make_edge(u, v, fwd_geom, 0))
                edge_candidates[(v, u)].append(_make_edge(v, u, rev_geom, 0))

    # Build full NetworkX DiGraph before WCC filtering (keeping shortest among multi-edges)
    full_graph = nx.DiGraph()
    multi_edges_merged = 0
    selected_edges: Dict[Tuple[int, int], Dict[str, Any]] = {}
    for pair, cand_list in edge_candidates.items():
        if len(cand_list) > 1:
            multi_edges_merged += len(cand_list) - 1
        best_edge = min(cand_list, key=lambda e: e["length_m"])
        selected_edges[pair] = best_edge
        u, v = pair
        full_graph.add_edge(u, v, weight=best_edge["length_m"], way_id=best_edge["way_id"])

    wccs_sorted = sorted(nx.weakly_connected_components(full_graph), key=len, reverse=True)
    if not wccs_sorted:
        raise RuntimeError("No connected road network extracted from OSM file.")

    wcc0_set = set(wccs_sorted[0])
    removed_wcc_details: List[Dict[str, Any]] = []
    way_lookup = {w["way_id"]: w for w in filtered_ways}
    for idx, comp in enumerate(wccs_sorted[1:], start=1):
        comp_edges = [
            selected_edges[(u, v)]
            for u, v in full_graph.subgraph(comp).edges()
        ]
        road_names = sorted(
            {way_lookup[e["way_id"]]["name"] or f"way:{e['way_id']}" for e in comp_edges}
        )
        removed_wcc_details.append(
            {
                "component_index": idx,
                "node_count": len(comp),
                "directed_edge_count": len(comp_edges),
                "node_ids": sorted(comp),
                "road_names": road_names,
            }
        )

    main_graph = full_graph.subgraph(wcc0_set).copy()
    sccs_sorted = sorted(nx.strongly_connected_components(main_graph), key=len, reverse=True)
    node_to_scc: Dict[int, int] = {}
    for scc_idx, comp in enumerate(sccs_sorted):
        for nid in comp:
            node_to_scc[nid] = scc_idx

    # Build final WCC-0 nodes, ways, and directed edges
    wcc0_edges = [
        edge
        for (u, v), edge in selected_edges.items()
        if u in wcc0_set and v in wcc0_set
    ]
    wcc0_edges.sort(key=lambda e: (e["from_node"], e["to_node"]))

    used_way_ids = {e["way_id"] for e in wcc0_edges}
    wcc0_ways = [w for w in filtered_ways if w["way_id"] in used_way_ids]
    wcc0_ways.sort(key=lambda w: w["way_id"])

    wcc0_nodes: Dict[int, Dict[str, Any]] = {}
    for nid in sorted(wcc0_set):
        lat, lon = raw_nodes[nid]
        utm_e, utm_n = utm_cache[nid]
        vn_x, vn_y = vn2k_cache[nid]
        in_box = int(
            bounds["minlat"] <= lat <= bounds["maxlat"]
            and bounds["minlon"] <= lon <= bounds["maxlon"]
        )
        wcc0_nodes[nid] = {
            "node_id": nid,
            "lat": round(lat, 7),
            "lon": round(lon, 7),
            "utm_easting": round(utm_e, 3),
            "utm_northing": round(utm_n, 3),
            "vn2000_x": round(vn_x, 3),
            "vn2000_y": round(vn_y, 3),
            "in_degree": main_graph.in_degree(nid),
            "out_degree": main_graph.out_degree(nid),
            "scc_id": node_to_scc[nid],
            "in_bbox": in_box,
        }

    # Count unreachable ordered pairs in WCC-0 (demonstrating directed asymmetry)
    reach_lengths = dict(nx.all_pairs_shortest_path_length(main_graph))
    n_nodes = main_graph.number_of_nodes()
    total_ordered_pairs = n_nodes * (n_nodes - 1)
    reachable_pairs = sum(len(targets) - 1 for targets in reach_lengths.values())
    unreachable_pairs = total_ordered_pairs - reachable_pairs

    # Persist into SQLite 3NF/BCNF
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    try:
        _build_sqlite_schema(conn)
        conn.executemany(
            """
            INSERT INTO Way (way_id, name, highway, oneway, lanes, maxspeed, surface)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    w["way_id"],
                    w["name"],
                    w["highway"],
                    w["oneway"],
                    w["lanes"],
                    w["maxspeed"],
                    w["surface"],
                )
                for w in wcc0_ways
            ],
        )
        conn.executemany(
            """
            INSERT INTO Node (
                node_id, lat, lon, utm_easting, utm_northing,
                vn2000_x, vn2000_y, in_degree, out_degree, scc_id, in_bbox
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    n["node_id"],
                    n["lat"],
                    n["lon"],
                    n["utm_easting"],
                    n["utm_northing"],
                    n["vn2000_x"],
                    n["vn2000_y"],
                    n["in_degree"],
                    n["out_degree"],
                    n["scc_id"],
                    n["in_bbox"],
                )
                for n in wcc0_nodes.values()
            ],
        )
        conn.executemany(
            """
            INSERT INTO Edge (
                from_node, to_node, way_id, length_m, vincenty_m,
                utm_m, vn2000_m, is_oneway, geometry_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    e["from_node"],
                    e["to_node"],
                    e["way_id"],
                    e["length_m"],
                    e["vincenty_m"],
                    e["utm_m"],
                    e["vn2000_m"],
                    e["is_oneway"],
                    json.dumps(e["geometry"], separators=(",", ":")),
                )
                for e in wcc0_edges
            ],
        )
        conn.commit()

        # Read back edges with assigned edge_id for consistent CSV/JSON exports
        db_edges = conn.execute(
            """
            SELECT e.edge_id, e.from_node, e.to_node, e.way_id, w.name, w.highway,
                   e.length_m, e.vincenty_m, e.utm_m, e.vn2000_m, e.is_oneway, e.geometry_json
            FROM Edge e
            JOIN Way w ON e.way_id = w.way_id
            ORDER BY e.edge_id
            """
        ).fetchall()
    finally:
        conn.close()

    # Export CSVs
    with (export_dir / "ways.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["way_id", "name", "highway", "oneway", "lanes", "maxspeed", "surface"])
        for w in wcc0_ways:
            writer.writerow(
                [w["way_id"], w["name"], w["highway"], w["oneway"], w["lanes"] or "", w["maxspeed"] or "", w["surface"] or ""]
            )

    with (export_dir / "nodes.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "node_id",
                "lat",
                "lon",
                "utm_easting",
                "utm_northing",
                "vn2000_x",
                "vn2000_y",
                "in_degree",
                "out_degree",
                "scc_id",
                "in_bbox",
            ]
        )
        for n in wcc0_nodes.values():
            writer.writerow(
                [
                    n["node_id"],
                    n["lat"],
                    n["lon"],
                    n["utm_easting"],
                    n["utm_northing"],
                    n["vn2000_x"],
                    n["vn2000_y"],
                    n["in_degree"],
                    n["out_degree"],
                    n["scc_id"],
                    n["in_bbox"],
                ]
            )

    with (export_dir / "edges.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "edge_id",
                "from_node",
                "to_node",
                "way_id",
                "name",
                "highway",
                "length_m",
                "vincenty_m",
                "utm_m",
                "vn2000_m",
                "is_oneway",
            ]
        )
        for row in db_edges:
            writer.writerow(row[:-1])

    # Geodetic cross-comparison statistics across all directed edges
    total_hav = sum(r[6] for r in db_edges)
    total_vin = sum(r[7] for r in db_edges)
    total_utm = sum(r[8] for r in db_edges)
    total_vn2k = sum(r[9] for r in db_edges)

    highway_edge_counts = Counter(r[5] for r in db_edges)
    highway_way_counts = Counter(w["highway"] for w in wcc0_ways)
    oneway_edge_count = sum(1 for r in db_edges if r[10] == 1)

    stats: Dict[str, Any] = {
        "download_date": DATA_DOWNLOAD_DATE,
        "source_file": str(osm_path.name),
        "bounds": bounds,
        "bbox_area_km2": round(
            bbox_area_km2(bounds["minlat"], bounds["minlon"], bounds["maxlat"], bounds["maxlon"]),
            4,
        ),
        "raw_osm": {
            "nodes": raw_node_count,
            "ways": raw_way_count,
            "relations": raw_relation_count,
            "highway_ways_total": sum(raw_highway_counts.values()),
            "highway_breakdown": dict(raw_highway_counts.most_common()),
            "oneway_tag_breakdown": dict(raw_oneway_counts.most_common()),
        },
        "filtering": {
            "kept_ways_before_wcc": len(filtered_ways),
            "kept_reasons": dict(kept_reasons.most_common()),
            "excluded_reasons": dict(excluded_reasons.most_common()),
            "way_oneway_after_filter": dict(kept_way_oneway_counts),
        },
        "segmentation_before_wcc": {
            "intersection_and_terminal_nodes": full_graph.number_of_nodes(),
            "raw_segments_split": raw_segments_count,
            "self_loops_skipped": self_loops_skipped,
            "multi_edges_merged": multi_edges_merged,
            "directed_edges_before_wcc": full_graph.number_of_edges(),
        },
        "components": {
            "wcc_count": len(wccs_sorted),
            "wcc_sizes": [len(c) for c in wccs_sorted],
            "removed_wccs": removed_wcc_details,
            "scc_count_in_wcc0": len(sccs_sorted),
            "scc_sizes_in_wcc0": [len(c) for c in sccs_sorted],
            "scc0_ratio_pct": round(100.0 * len(sccs_sorted[0]) / n_nodes, 2),
        },
        "final_graph_wcc0": {
            "nodes": n_nodes,
            "nodes_inside_bbox": sum(1 for n in wcc0_nodes.values() if n["in_bbox"] == 1),
            "directed_edges": len(db_edges),
            "oneway_directed_edges": oneway_edge_count,
            "twoway_directed_edges": len(db_edges) - oneway_edge_count,
            "ways": len(wcc0_ways),
            "way_highway_breakdown": dict(highway_way_counts.most_common()),
            "edge_highway_breakdown": dict(highway_edge_counts.most_common()),
            "total_ordered_pairs": total_ordered_pairs,
            "reachable_ordered_pairs": reachable_pairs,
            "unreachable_ordered_pairs": unreachable_pairs,
        },
        "geodesy_totals": {
            "total_haversine_m": round(total_hav, 3),
            "total_vincenty_m": round(total_vin, 3),
            "total_utm48n_m": round(total_utm, 3),
            "total_vn2000_m": round(total_vn2k, 3),
            "mean_rel_diff_hav_vs_vincenty_pct": round(
                100.0 * abs(total_hav - total_vin) / total_vin, 4
            ),
            "mean_rel_diff_utm_vs_vincenty_pct": round(
                100.0 * abs(total_utm - total_vin) / total_vin, 4
            ),
            "mean_rel_diff_vn2000_vs_vincenty_pct": round(
                100.0 * abs(total_vn2k - total_vin) / total_vin, 4
            ),
        },
    }

    graph_payload = {
        "metadata": stats,
        "nodes": list(wcc0_nodes.values()),
        "edges": [
            {
                "edge_id": r[0],
                "from_node": r[1],
                "to_node": r[2],
                "way_id": r[3],
                "name": r[4],
                "highway": r[5],
                "length_m": round(r[6], 4),
                "vincenty_m": round(r[7], 4),
                "utm_m": round(r[8], 4),
                "vn2000_m": round(r[9], 4),
                "is_oneway": r[10],
                "geometry": json.loads(r[11]),
            }
            for r in db_edges
        ],
    }
    (export_dir / "graph.json").write_text(
        json.dumps(graph_payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (export_dir / "preprocess_stats.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    if include_map_context:
        map_context = _extract_map_context(root, raw_nodes, bounds, wcc0_nodes)
        (export_dir / "map_context.json").write_text(
            json.dumps(map_context, ensure_ascii=False), encoding="utf-8"
        )

    return stats


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    stats = run_preprocess(
        osm_path=base_dir / "epu_area.osm",
        db_path=base_dir / "epu_routing.db",
        export_dir=base_dir / "exports",
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
