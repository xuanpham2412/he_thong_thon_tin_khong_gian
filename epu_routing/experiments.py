"""Reproducible experimental evaluation and NetworkX cross-validation suite.

Generates and saves all empirical results under results/:
- results/experiment_results.json (full summary for Chapters 2, 3, and 4)
- results/scenarios.csv (explicit routing scenarios 4.8 & comparison 4.9)
- results/benchmark_500.csv (500 random OD pairs verified against NetworkX 4.10)
- results/geodesy_comparison.csv (Chapter 2 geodesic length cross-check)
- results/toy_graph_6nodes.json (Section 3.5 hand-calculable 6-node example)
"""

from __future__ import annotations

import csv
import json
import random
import statistics
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import networkx as nx
import numpy as np

from algorithms import RoadGraph, RouteResult
from geo import haversine_m


def _measure_repeat(fn, repeats: int) -> Tuple[RouteResult, float]:
    """Run fn `repeats` times and return (last_result, mean_elapsed_ms)."""
    result = None
    t0 = time.perf_counter_ns()
    for _ in range(repeats):
        result = fn()
    t1 = time.perf_counter_ns()
    assert result is not None
    return result, (t1 - t0) / 1_000_000.0 / repeats


def run_toy_6node_verification() -> Dict[str, Any]:
    """Verify BFS, Dijkstra, A* (Haversine), Greedy, A* Manhattan counterexample, and reverse oneway F->A
    on a unified 6-node directed graph (A, B, C, D, E, F) placed at WGS-84 coordinates around EPU (Section 3.5).
    """
    import math

    labels = {0: "A", 1: "B", 2: "C", 3: "D", 4: "E", 5: "F"}
    coords = {
        0: (21.0460000, 105.7840000),  # A
        1: (21.0465396, 105.7832291),  # B
        2: (21.0460000, 105.7851563),  # C
        3: (21.0476188, 105.7865054),  # D
        4: (21.0468094, 105.7876617),  # E
        5: (21.0460000, 105.7888180),  # F
    }
    nodes = [(k, lat, lon) for k, (lat, lon) in coords.items()]
    edges = [
        (0, 1, 110.0, "c1"),
        (1, 0, 110.0, "c1_rev"),
        (0, 2, 260.0, "c2"),
        (2, 5, 410.0, "c3"),
        (5, 2, 410.0, "c3_rev"),
        (2, 1, 240.0, "c4"),
        (1, 3, 380.0, "c5"),
        (0, 3, 320.0, "c6"),
        (3, 4, 155.0, "c7"),
        (4, 5, 155.0, "c8"),
    ]
    g = RoadGraph.from_data(nodes, edges)

    # Exact Haversine heuristic h(u, F) using geo.haversine_m
    h_hav = {u: round(haversine_m(*coords[u], *coords[5]), 2) for u in coords}
    consistent = all(
        h_hav[e["from_node"]] <= e["length_m"] + h_hav[e["to_node"]] + 1e-6
        for e in g.edges
    )
    assert consistent, "Toy graph Haversine heuristic must be consistent."

    # Metric-scaled Manhattan distance (reveals Studocu admissibility flaw on diagonal edges D->E->F)
    def manhattan_m(u: int, v: int) -> float:
        lat1, lon1 = coords[u]
        lat2, lon2 = coords[v]
        mean_lat = math.radians(0.5 * (lat1 + lat2))
        d_lat = 6371000.0 * math.radians(abs(lat2 - lat1))
        d_lon = 6371000.0 * math.cos(mean_lat) * math.radians(abs(lon2 - lon1))
        return round(d_lat + d_lon, 2)

    h_man = {u: manhattan_m(u, 5) for u in coords}

    res_bfs = g.bfs(0, 5)
    res_dij = g.dijkstra(0, 5)
    res_astar = g.astar(0, 5, heuristic_fn=lambda u, _g: h_hav[u])
    res_astar_man = g.astar(0, 5, heuristic_fn=lambda u, _g: h_man[u])
    res_greedy = g.greedy_best_first(0, 5, heuristic_fn=lambda u, _g: h_hav[u])
    res_rev = g.dijkstra(5, 0)

    assert [labels[n] for n in res_bfs.path] == ["A", "C", "F"] and res_bfs.total_length_m == 670.0
    assert [labels[n] for n in res_dij.path] == ["A", "D", "E", "F"] and res_dij.total_length_m == 630.0
    assert [labels[n] for n in res_astar.path] == ["A", "D", "E", "F"] and res_astar.total_length_m == 630.0
    assert res_astar.visited_count == 4 and res_dij.visited_count == 6
    assert [labels[n] for n in res_astar_man.path] == ["A", "C", "F"] and res_astar_man.total_length_m == 670.0
    assert [labels[n] for n in res_rev.path] == ["F", "C", "B", "A"] and res_rev.total_length_m == 760.0

    def _fmt(res: RouteResult) -> Dict[str, Any]:
        return {
            "algorithm": res.algorithm,
            "path_labels": [labels[n] for n in res.path],
            "visited_order_labels": [labels[n] for n in res.visited_order],
            "total_length_m": res.total_length_m,
            "segment_count": res.segment_count,
            "visited_count": res.visited_count,
            "generated_count": res.generated_count,
        }

    return {
        "description": "6-node directed graph (A-B-C-D-E-F) verifying BFS, Dijkstra, A* Haversine, A* Manhattan flaw, Greedy, and oneway reverse F->A",
        "nodes": {
            labels[k]: {
                "id": k,
                "lat": coords[k][0],
                "lon": coords[k][1],
                "h_hav_to_F": h_hav[k],
                "h_man_to_F": h_man[k],
            }
            for k in coords
        },
        "edges": [
            {
                "from": labels[u],
                "to": labels[v],
                "weight_m": w,
                "d_hav_m": round(haversine_m(*coords[u], *coords[v]), 2),
                "tag": tag,
            }
            for u, v, w, tag in edges
        ],
        "heuristic_consistent": consistent,
        "results": {
            "bfs": _fmt(res_bfs),
            "dijkstra": _fmt(res_dij),
            "astar": _fmt(res_astar),
            "astar_manhattan_suboptimal": _fmt(res_astar_man),
            "greedy": _fmt(res_greedy),
            "reverse_F_to_A": _fmt(res_rev),
        },
    }


def verify_haversine_consistency(rg: RoadGraph, sample_goals: int = 50) -> Dict[str, Any]:
    """Empirically check triangle inequality h(u,g) <= w(u,v) + h(v,g) across all edges."""
    rng = random.Random(20261224)
    all_nodes = sorted(rg.nodes.keys())
    goals = rng.sample(all_nodes, min(sample_goals, len(all_nodes)))

    checks = 0
    max_violation = 0.0
    violations = 0
    for g in goals:
        for e in rg.edges:
            u = e["from_node"]
            v = e["to_node"]
            w = e["length_m"]
            hu = rg.haversine_heuristic(u, g)
            hv = rg.haversine_heuristic(v, g)
            diff = hu - (w + hv)
            checks += 1
            if diff > 1e-9:
                violations += 1
            if diff > max_violation:
                max_violation = diff

    return {
        "goals_checked": len(goals),
        "edges_per_goal": len(rg.edges),
        "total_edge_checks": checks,
        "violations_gt_1e9": violations,
        "max_excess_m": round(max_violation, 12),
        "is_consistent": violations == 0,
    }


def build_explicit_scenarios() -> List[Dict[str, Any]]:
    """Define explicit, reproducible routing scenarios around EPU (Section 4.8)."""
    return [
        {
            "id": "S1_near",
            "category": "Cặp gần",
            "title": "ĐH Điện lực → Nhà tổ dân phố Hoàng 18",
            "start_node": 5698186533,
            "start_label": "Trường Đại học Điện lực (Hoàng Quốc Việt)",
            "goal_node": 5698186320,
            "goal_label": "Nhà tổ dân phố Hoàng 18 (Ngõ 234 Hoàng Quốc Việt)",
            "note": "Quãng đường ngắn trong nội khu lân cận cổng trường (~309 m).",
        },
        {
            "id": "S2_medium",
            "category": "Cặp trung bình",
            "title": "ĐH Điện lực → Viện Khoa học Đo đạc và Bản đồ",
            "start_node": 5698186533,
            "start_label": "Trường Đại học Điện lực (Hoàng Quốc Việt)",
            "goal_node": 11586645348,
            "goal_label": "Viện Khoa học Đo đạc và Bản đồ",
            "note": "Quãng đường trung bình dọc trục Hoàng Quốc Việt (~759 m).",
        },
        {
            "id": "S3_far",
            "category": "Cặp xa xuyên khu vực",
            "title": "Nhà TDP Hoàng 16 (Tây Bắc) → Trường THCS Nghĩa Tân (Đông Nam)",
            "start_node": 11225148207,
            "start_label": "Nhà tổ dân phố Hoàng 16 (Tây Bắc)",
            "goal_node": 317129311,
            "goal_label": "Trường THCS Nghĩa Tân (Đông Nam)",
            "note": "Cặp xuyên chéo toàn vùng nghiên cứu từ Tây Bắc sang Đông Nam (>2.7 km).",
        },
        {
            "id": "S4a_oneway_forward",
            "category": "Cặp một chiều (chiều thuận)",
            "title": "ĐH Điện lực → Trường CĐ Du lịch Hà Nội (thuận chiều HQV)",
            "start_node": 5698186533,
            "start_label": "Trường Đại học Điện lực",
            "goal_node": 11212782879,
            "goal_label": "Trường Cao đẳng Du lịch Hà Nội",
            "note": "Đi xuôi chiều một chiều trên làn Bắc đường Hoàng Quốc Việt.",
        },
        {
            "id": "S4b_oneway_reverse",
            "category": "Cặp một chiều (chiều ngược)",
            "title": "Trường CĐ Du lịch Hà Nội → ĐH Điện lực (ngược chiều phải đi vòng)",
            "start_node": 11212782879,
            "start_label": "Trường Cao đẳng Du lịch Hà Nội",
            "goal_node": 5698186533,
            "goal_label": "Trường Đại học Điện lực",
            "note": "Chiều ngược lại bị chặn bởi dải phân cách/oneway nên phải đi vòng xa gấp >7 lần.",
        },
        {
            "id": "S5_unreachable",
            "category": "Cặp không có đường đi",
            "title": "Ngõ 641 Phạm Văn Đồng (SCC-1) → Trường ĐH Điện lực",
            "start_node": 11173536562,
            "start_label": "Ngõ 641 Đường Phạm Văn Đồng (SCC-1)",
            "goal_node": 5698186533,
            "goal_label": "Trường Đại học Điện lực",
            "note": "Đồ thị WCC-0 liên thông yếu nhưng Ngõ 641 nối vào làn một chiều hướng ra biên nên không quay về được ĐH Điện lực.",
        },
        {
            "id": "S6_bfs_longer",
            "category": "BFS dài hơn Dijkstra/A*",
            "title": "ĐH Điện lực → Trường Nguyễn Bỉnh Khiêm (Trần Quốc Hoàn)",
            "start_node": 5698186533,
            "start_label": "Trường Đại học Điện lực",
            "goal_node": 1695508239,
            "goal_label": "Trường Nguyễn Bỉnh Khiêm - Cầu Giấy",
            "note": "Chứng minh BFS tối ưu số đoạn (30 đoạn) nhưng đi vòng dài hơn hẳn Dijkstra/A* (35 đoạn).",
        },
        {
            "id": "S7_epu_market",
            "category": "ĐH Điện lực → Chợ Nghĩa Tân",
            "title": "ĐH Điện lực → Chợ Nghĩa Tân (hiệu quả tỉa nhánh của A*)",
            "start_node": 5698186533,
            "start_label": "Trường Đại học Điện lực",
            "goal_node": 1745050334,
            "goal_label": "Chợ Nghĩa Tân",
            "note": "So sánh rõ số nút đã xét: A* giảm ~80% nút xét so với Dijkstra.",
        },
    ]


def run_scenarios(rg: RoadGraph, repeats: int = 50) -> List[Dict[str, Any]]:
    scenarios = build_explicit_scenarios()
    outputs: List[Dict[str, Any]] = []
    for sc in scenarios:
        s, t = sc["start_node"], sc["goal_node"]
        algo_stats: Dict[str, Any] = {}
        for algo in ("bfs", "dijkstra", "astar"):
            res, avg_ms = _measure_repeat(lambda a=algo: rg.run_algorithm(a, s, t), repeats)
            algo_stats[algo] = {
                "found": res.found,
                "total_length_m": round(res.total_length_m, 3)
                if res.total_length_m is not None
                else None,
                "segment_count": res.segment_count,
                "visited_count": res.visited_count,
                "generated_count": res.generated_count,
                "avg_elapsed_ms": round(avg_ms, 4),
                "street_sequence": [step["street"] for step in res.to_dict(False)["instructions"]],
            }
        outputs.append({**sc, "algorithms": algo_stats})
    return outputs


def run_networkx_500_benchmark(
    rg: RoadGraph,
    n_pairs: int = 500,
    seed: int = 20261224,
    repeats_per_query: int = 5,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Run 500 random reachable OD pairs and cross-check 100% against NetworkX."""
    g_nx = nx.DiGraph()
    for nid in rg.nodes:
        g_nx.add_node(nid)
    for e in rg.edges:
        g_nx.add_edge(e["from_node"], e["to_node"], weight=e["length_m"])

    # Precompute reachable pairs pool (prefer distinct nodes inside main SCC or any reachable pair)
    rng = random.Random(seed)
    all_nodes = sorted(rg.nodes.keys())
    selected_pairs: List[Tuple[int, int]] = []
    seen_pairs = set()

    while len(selected_pairs) < n_pairs:
        u = rng.choice(all_nodes)
        v = rng.choice(all_nodes)
        if u == v or (u, v) in seen_pairs:
            continue
        if nx.has_path(g_nx, u, v):
            seen_pairs.add((u, v))
            selected_pairs.append((u, v))

    rows: List[Dict[str, Any]] = []
    max_err_dij = 0.0
    max_err_astar = 0.0
    max_err_bfs_hops = 0

    for idx, (u, v) in enumerate(selected_pairs, start=1):
        nx_len = float(nx.dijkstra_path_length(g_nx, u, v, weight="weight"))
        nx_hops = int(nx.shortest_path_length(g_nx, u, v))

        rb, tb_ms = _measure_repeat(lambda: rg.bfs(u, v), repeats_per_query)
        rd, td_ms = _measure_repeat(lambda: rg.dijkstra(u, v), repeats_per_query)
        ra, ta_ms = _measure_repeat(lambda: rg.astar(u, v), repeats_per_query)

        assert rb.found and rd.found and ra.found
        assert rd.total_length_m is not None and ra.total_length_m is not None and rb.total_length_m is not None

        err_d = abs(rd.total_length_m - nx_len)
        err_a = abs(ra.total_length_m - nx_len)
        err_b_hops = abs(rb.segment_count - nx_hops)

        max_err_dij = max(max_err_dij, err_d)
        max_err_astar = max(max_err_astar, err_a)
        max_err_bfs_hops = max(max_err_bfs_hops, err_b_hops)

        assert err_d < 1e-9, f"Dijkstra mismatch on ({u}, {v}): {err_d}"
        assert err_a < 1e-9, f"A* mismatch on ({u}, {v}): {err_a}"
        assert err_b_hops == 0, f"BFS hops mismatch on ({u}, {v}): {err_b_hops}"

        rows.append(
            {
                "pair_id": idx,
                "start_node": u,
                "goal_node": v,
                "straight_line_m": round(rg.haversine_heuristic(u, v), 3),
                "nx_optimal_length_m": round(nx_len, 6),
                "nx_min_segments": nx_hops,
                "bfs_length_m": round(rb.total_length_m, 3),
                "bfs_segments": rb.segment_count,
                "bfs_visited": rb.visited_count,
                "bfs_generated": rb.generated_count,
                "bfs_time_ms": round(tb_ms, 4),
                "dijkstra_length_m": round(rd.total_length_m, 6),
                "dijkstra_segments": rd.segment_count,
                "dijkstra_visited": rd.visited_count,
                "dijkstra_generated": rd.generated_count,
                "dijkstra_time_ms": round(td_ms, 4),
                "astar_length_m": round(ra.total_length_m, 6),
                "astar_segments": ra.segment_count,
                "astar_visited": ra.visited_count,
                "astar_generated": ra.generated_count,
                "astar_time_ms": round(ta_ms, 4),
                "bfs_excess_m": round(rb.total_length_m - nx_len, 3),
                "dijkstra_abs_err_m": err_d,
                "astar_abs_err_m": err_a,
            }
        )

    def _agg(col: str) -> Dict[str, float]:
        vals = [float(r[col]) for r in rows]
        return {
            "mean": round(float(np.mean(vals)), 4),
            "median": round(float(np.median(vals)), 4),
            "std": round(float(np.std(vals, ddof=1)), 4),
            "min": round(float(np.min(vals)), 4),
            "max": round(float(np.max(vals)), 4),
            "p95": round(float(np.percentile(vals, 95)), 4),
        }

    mean_vis_bfs = float(np.mean([r["bfs_visited"] for r in rows]))
    mean_vis_dij = float(np.mean([r["dijkstra_visited"] for r in rows]))
    mean_vis_astar = float(np.mean([r["astar_visited"] for r in rows]))

    mean_time_bfs = float(np.mean([r["bfs_time_ms"] for r in rows]))
    mean_time_dij = float(np.mean([r["dijkstra_time_ms"] for r in rows]))
    mean_time_astar = float(np.mean([r["astar_time_ms"] for r in rows]))

    bfs_longer_rows = [r for r in rows if r["bfs_excess_m"] > 1e-6]

    summary = {
        "pair_count": n_pairs,
        "seed": seed,
        "repeats_per_query": repeats_per_query,
        "networkx_validation": {
            "dijkstra_max_abs_error_m": max_err_dij,
            "astar_max_abs_error_m": max_err_astar,
            "bfs_max_segment_error": max_err_bfs_hops,
            "all_pairs_exact_match": (
                max_err_dij < 1e-9 and max_err_astar < 1e-9 and max_err_bfs_hops == 0
            ),
        },
        "metrics": {
            "optimal_length_m": _agg("nx_optimal_length_m"),
            "bfs_length_m": _agg("bfs_length_m"),
            "bfs_segments": _agg("bfs_segments"),
            "optimal_segments": _agg("dijkstra_segments"),
            "bfs_visited": _agg("bfs_visited"),
            "dijkstra_visited": _agg("dijkstra_visited"),
            "astar_visited": _agg("astar_visited"),
            "bfs_generated": _agg("bfs_generated"),
            "dijkstra_generated": _agg("dijkstra_generated"),
            "astar_generated": _agg("astar_generated"),
            "bfs_time_ms": _agg("bfs_time_ms"),
            "dijkstra_time_ms": _agg("dijkstra_time_ms"),
            "astar_time_ms": _agg("astar_time_ms"),
        },
        "efficiency_comparison": {
            "astar_visited_reduction_vs_dijkstra_pct": round(
                100.0 * (1.0 - mean_vis_astar / mean_vis_dij), 2
            ),
            "astar_visited_reduction_vs_bfs_pct": round(
                100.0 * (1.0 - mean_vis_astar / mean_vis_bfs), 2
            ),
            "astar_speedup_vs_dijkstra": round(mean_time_dij / mean_time_astar, 2),
            "bfs_longer_than_optimal_pairs": len(bfs_longer_rows),
            "bfs_longer_than_optimal_pct": round(100.0 * len(bfs_longer_rows) / n_pairs, 2),
            "bfs_excess_mean_all_m": round(
                float(np.mean([r["bfs_excess_m"] for r in rows])), 2
            ),
            "bfs_excess_mean_when_longer_m": round(
                float(np.mean([r["bfs_excess_m"] for r in bfs_longer_rows])), 2
            )
            if bfs_longer_rows
            else 0.0,
            "bfs_excess_max_m": round(
                max(r["bfs_excess_m"] for r in rows), 2
            ),
        },
    }
    return summary, rows


def build_geodesy_sample_rows(rg: RoadGraph) -> List[Dict[str, Any]]:
    """Select representative road segments across highway classes for Chapter 2 comparison."""
    picked: List[Dict[str, Any]] = []
    seen_hw = set()
    # Pick longest edge per distinct highway type first, then top longest named edges
    sorted_edges = sorted(rg.edges, key=lambda e: e["length_m"], reverse=True)
    for e in sorted_edges:
        if e["name"] and e["highway"] not in seen_hw:
            seen_hw.add(e["highway"])
            picked.append(e)
    for e in sorted_edges:
        if len(picked) >= 15:
            break
        if e["name"] and e not in picked and e["from_node"] < e["to_node"]:
            picked.append(e)

    rows: List[Dict[str, Any]] = []
    for e in picked[:15]:
        u_node = rg.nodes[e["from_node"]]
        v_node = rg.nodes[e["to_node"]]
        hav = e["length_m"]
        vin = e["vincenty_m"]
        utm = e["utm_m"]
        vn2k = e["vn2000_m"]
        rows.append(
            {
                "edge_id": e["edge_id"],
                "way_id": e["way_id"],
                "street_name": e["name"],
                "highway": e["highway"],
                "from_node": e["from_node"],
                "to_node": e["to_node"],
                "from_utm_e": u_node["utm_easting"],
                "from_utm_n": u_node["utm_northing"],
                "from_vn2000_x": u_node["vn2000_x"],
                "from_vn2000_y": u_node["vn2000_y"],
                "haversine_m": round(hav, 4),
                "vincenty_m": round(vin, 4),
                "utm48n_m": round(utm, 4),
                "vn2000_m": round(vn2k, 4),
                "diff_hav_vincenty_m": round(hav - vin, 4),
                "diff_utm_vincenty_m": round(utm - vin, 4),
                "diff_vn2000_vincenty_m": round(vn2k - vin, 4),
            }
        )
    return rows


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    results_dir = base_dir / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    stats_path = base_dir / "exports" / "preprocess_stats.json"
    preprocess_stats = json.loads(stats_path.read_text(encoding="utf-8"))
    rg = RoadGraph.from_sqlite(base_dir / "epu_routing.db")

    toy_res = run_toy_6node_verification()
    consistency_res = verify_haversine_consistency(rg, sample_goals=50)
    scenarios_res = run_scenarios(rg, repeats=50)
    bench_summary, bench_rows = run_networkx_500_benchmark(rg, n_pairs=500, seed=20261224, repeats_per_query=5)
    geodesy_rows = build_geodesy_sample_rows(rg)

    full_results = {
        "dataset_statistics": preprocess_stats,
        "toy_6node_verification": toy_res,
        "heuristic_consistency_check": consistency_res,
        "explicit_scenarios": scenarios_res,
        "benchmark_500_pairs": bench_summary,
        "geodesy_sample_segments": geodesy_rows,
    }

    (results_dir / "experiment_results.json").write_text(
        json.dumps(full_results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (results_dir / "toy_graph_6nodes.json").write_text(
        json.dumps(toy_res, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Save scenarios CSV
    with (results_dir / "scenarios.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "scenario_id",
                "category",
                "title",
                "start_node",
                "goal_node",
                "algorithm",
                "found",
                "total_length_m",
                "segment_count",
                "visited_count",
                "generated_count",
                "avg_elapsed_ms",
            ]
        )
        for sc in scenarios_res:
            for algo in ("bfs", "dijkstra", "astar"):
                a = sc["algorithms"][algo]
                writer.writerow(
                    [
                        sc["id"],
                        sc["category"],
                        sc["title"],
                        sc["start_node"],
                        sc["goal_node"],
                        algo,
                        a["found"],
                        a["total_length_m"] if a["total_length_m"] is not None else "",
                        a["segment_count"],
                        a["visited_count"],
                        a["generated_count"],
                        a["avg_elapsed_ms"],
                    ]
                )

    # Save 500-pair benchmark CSV
    with (results_dir / "benchmark_500.csv").open("w", newline="", encoding="utf-8") as f:
        fieldnames = list(bench_rows[0].keys())
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(bench_rows)

    # Save geodesy sample CSV
    with (results_dir / "geodesy_comparison.csv").open("w", newline="", encoding="utf-8") as f:
        fieldnames = list(geodesy_rows[0].keys())
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(geodesy_rows)

    print("=== EXPERIMENT SUMMARY ===")
    print("Toy 6-node verified:", toy_res["heuristic_consistent"])
    print("Heuristic consistency on 50 goals x 1155 edges:", consistency_res)
    print("500-pair NetworkX check:", json.dumps(bench_summary["networkx_validation"], indent=2))
    print("500-pair efficiency:", json.dumps(bench_summary["efficiency_comparison"], indent=2))
    print("\nScenarios:")
    for sc in scenarios_res:
        b = sc["algorithms"]["bfs"]
        d = sc["algorithms"]["dijkstra"]
        a = sc["algorithms"]["astar"]
        print(
            f"  [{sc['id']}] {sc['title']} | "
            f"BFS: found={b['found']} len={b['total_length_m']} seg={b['segment_count']} vis={b['visited_count']} | "
            f"Dij: found={d['found']} len={d['total_length_m']} seg={d['segment_count']} vis={d['visited_count']} | "
            f"A*: found={a['found']} len={a['total_length_m']} seg={a['segment_count']} vis={a['visited_count']}"
        )


if __name__ == "__main__":
    main()
