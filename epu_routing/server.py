"""Lightweight HTTP server exposing the routing API and interactive GIS web UI."""

from __future__ import annotations

import argparse
import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from algorithms import RoadGraph, SnapResult
from experiments import build_explicit_scenarios
from geo import haversine_m


class RoutingAppContext:
    """Shared read-only application state loaded once at server startup."""

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir
        self.web_dir = base_dir / "web"
        self.graph = RoadGraph.from_sqlite(base_dir / "epu_routing.db")

        self.preprocess_stats = json.loads(
            (base_dir / "exports" / "preprocess_stats.json").read_text(encoding="utf-8")
        )
        self.map_context = json.loads(
            (base_dir / "exports" / "map_context.json").read_text(encoding="utf-8")
        )
        self.scenarios = build_explicit_scenarios()
        self.street_labels = self._compute_street_labels()

    def _compute_street_labels(self) -> List[Dict[str, Any]]:
        """Pick one clean midpoint label coordinate per major named street inside bbox."""
        target_highways = {"primary", "secondary", "tertiary", "residential"}
        bounds = self.preprocess_stats["bounds"]
        buckets: Dict[str, List[Dict[str, Any]]] = {}
        for edge in self.graph.edges:
            name = edge["name"].strip()
            hw = edge["highway"]
            if not name or hw not in target_highways:
                continue
            # Prefer main named streets over short sub-alleys
            if hw == "residential" and (
                name.startswith("Ngõ") or name.startswith("Ngách") or name.startswith("Hẻm")
            ):
                continue
            pts = edge["geometry"]
            mid = pts[len(pts) // 2]
            if not (
                bounds["minlat"] <= mid[0] <= bounds["maxlat"]
                and bounds["minlon"] <= mid[1] <= bounds["maxlon"]
            ):
                continue
            buckets.setdefault(name, []).append(
                {"lat": mid[0], "lon": mid[1], "highway": hw, "len": edge["length_m"]}
            )

        labels: List[Dict[str, Any]] = []
        for name, items in sorted(buckets.items()):
            items.sort(key=lambda x: x["len"], reverse=True)
            chosen = items[len(items) // 2] if len(items) > 2 else items[0]
            labels.append(
                {
                    "name": name,
                    "lat": chosen["lat"],
                    "lon": chosen["lon"],
                    "highway": chosen["highway"],
                }
            )
        return labels

    def build_bootstrap_payload(self) -> Dict[str, Any]:
        nodes_compact = [
            {
                "node_id": nid,
                "lat": info["lat"],
                "lon": info["lon"],
                "scc_id": info["scc_id"],
                "in_bbox": info["in_bbox"],
                "in_degree": info["in_degree"],
                "out_degree": info["out_degree"],
            }
            for nid, info in self.graph.nodes.items()
        ]
        edges_compact = [
            {
                "edge_id": e["edge_id"],
                "from_node": e["from_node"],
                "to_node": e["to_node"],
                "name": e["name"],
                "highway": e["highway"],
                "length_m": round(e["length_m"], 2),
                "is_oneway": e["is_oneway"],
                "geometry": e["geometry"],
            }
            for e in self.graph.edges
        ]
        return {
            "bounds": self.preprocess_stats["bounds"],
            "stats": {
                "download_date": self.preprocess_stats["download_date"],
                "bbox_area_km2": self.preprocess_stats["bbox_area_km2"],
                "nodes": self.preprocess_stats["final_graph_wcc0"]["nodes"],
                "directed_edges": self.preprocess_stats["final_graph_wcc0"]["directed_edges"],
                "ways": self.preprocess_stats["final_graph_wcc0"]["ways"],
                "oneway_edges": self.preprocess_stats["final_graph_wcc0"]["oneway_directed_edges"],
                "scc_count": self.preprocess_stats["components"]["scc_count_in_wcc0"],
            },
            "nodes": nodes_compact,
            "edges": edges_compact,
            "buildings": self.map_context["buildings"],
            "greens": self.map_context["greens"],
            "landmarks": self.map_context["landmarks"],
            "scenarios": self.scenarios,
            "street_labels": self.street_labels,
        }


def _resolve_endpoint(
    graph: RoadGraph,
    node_str: Optional[str],
    lat_str: Optional[str],
    lon_str: Optional[str],
    role: str,
) -> Tuple[int, Optional[Dict[str, Any]]]:
    """Resolve either an explicit node_id or snap a clicked (lat, lon) coordinate."""
    if node_str is not None and node_str != "":
        nid = int(node_str)
        if nid not in graph.nodes:
            raise ValueError(f"Unknown {role}_node: {nid}")
        info = graph.nodes[nid]
        return nid, {
            "snapped": False,
            "node_id": nid,
            "node_lat": info["lat"],
            "node_lon": info["lon"],
            "click_lat": info["lat"],
            "click_lon": info["lon"],
            "distance_m": 0.0,
        }

    if lat_str is not None and lon_str is not None:
        lat = float(lat_str)
        lon = float(lon_str)
        snap: SnapResult = graph.snap_to_nearest_node(lat, lon)
        return snap.node_id, {
            "snapped": True,
            "node_id": snap.node_id,
            "node_lat": snap.node_lat,
            "node_lon": snap.node_lon,
            "click_lat": snap.click_lat,
            "click_lon": snap.click_lon,
            "distance_m": round(snap.distance_m, 2),
        }

    raise ValueError(f"Missing {role}_node or ({role}_lat, {role}_lon) parameters.")


def _make_handler(ctx: RoutingAppContext):
    class RoutingHTTPHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            # Keep server stdout concise and clean
            pass

        def _send_json(self, payload: Any, status: HTTPStatus = HTTPStatus.OK) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _serve_static(self, rel_path: str) -> None:
            clean = rel_path.lstrip("/") or "index.html"
            target = (ctx.web_dir / clean).resolve()
            if not str(target).startswith(str(ctx.web_dir.resolve())) or not target.is_file():
                self.send_error(HTTPStatus.NOT_FOUND, "File not found")
                return
            mime, _ = mimetypes.guess_type(str(target))
            data = target.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            params = parse_qs(parsed.query)

            def _get1(name: str) -> Optional[str]:
                vals = params.get(name)
                return vals[0] if vals else None

            if path == "/api/health":
                self._send_json(
                    {
                        "status": "ok",
                        "nodes": len(ctx.graph.nodes),
                        "edges": len(ctx.graph.edges),
                    }
                )
                return

            if path == "/api/bootstrap":
                self._send_json(ctx.build_bootstrap_payload())
                return

            if path == "/api/snap":
                try:
                    lat = float(_get1("lat") or "")
                    lon = float(_get1("lon") or "")
                    snap = ctx.graph.snap_to_nearest_node(lat, lon)
                    self._send_json(
                        {
                            "node_id": snap.node_id,
                            "node_lat": snap.node_lat,
                            "node_lon": snap.node_lon,
                            "click_lat": snap.click_lat,
                            "click_lon": snap.click_lon,
                            "distance_m": round(snap.distance_m, 2),
                        }
                    )
                except Exception as exc:
                    self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                return

            if path == "/api/route":
                try:
                    start_id, snap_start = _resolve_endpoint(
                        ctx.graph,
                        _get1("start_node"),
                        _get1("start_lat"),
                        _get1("start_lon"),
                        "start",
                    )
                    goal_id, snap_goal = _resolve_endpoint(
                        ctx.graph,
                        _get1("end_node"),
                        _get1("end_lat"),
                        _get1("end_lon"),
                        "end",
                    )
                    algo = (_get1("algo") or "compare").strip().lower()
                    algos_to_run = (
                        ["bfs", "dijkstra", "astar"]
                        if algo == "compare"
                        else [algo]
                    )

                    results: Dict[str, Any] = {}
                    for a in algos_to_run:
                        res = ctx.graph.run_algorithm(a, start_id, goal_id)
                        results[res.algorithm] = res.to_dict(include_visited_order=True)

                    s_node = ctx.graph.nodes[start_id]
                    g_node = ctx.graph.nodes[goal_id]
                    straight_m = haversine_m(
                        s_node["lat"], s_node["lon"], g_node["lat"], g_node["lon"]
                    )

                    comparison: Optional[Dict[str, Any]] = None
                    if "dijkstra" in results and "astar" in results:
                        d_vis = results["dijkstra"]["visited_count"]
                        a_vis = results["astar"]["visited_count"]
                        b_vis = results.get("bfs", {}).get("visited_count")
                        reduction_pct = (
                            round(100.0 * (1.0 - a_vis / d_vis), 2) if d_vis > 0 else 0.0
                        )
                        comparison = {
                            "astar_visited_reduction_vs_dijkstra_pct": reduction_pct,
                            "astar_visited_reduction_vs_bfs_pct": (
                                round(100.0 * (1.0 - a_vis / b_vis), 2)
                                if b_vis and b_vis > 0
                                else 0.0
                            ),
                        }

                    self._send_json(
                        {
                            "snap_start": snap_start,
                            "snap_end": snap_goal,
                            "straight_line_m": round(straight_m, 2),
                            "results": results,
                            "comparison": comparison,
                        }
                    )
                except Exception as exc:
                    self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                return

            self._serve_static(path)

    return RoutingHTTPHandler


def create_server(host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    base_dir = Path(__file__).resolve().parent
    ctx = RoutingAppContext(base_dir)
    handler = _make_handler(ctx)
    return ThreadingHTTPServer((host, port), handler)


def main() -> None:
    parser = argparse.ArgumentParser(description="EPU OSM Routing Web Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    srv = create_server(args.host, args.port)
    actual_port = srv.server_address[1]
    print(f"EPU Routing server listening at http://{args.host}:{actual_port}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
