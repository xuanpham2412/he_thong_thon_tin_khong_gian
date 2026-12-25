"""Core shortest-path routing algorithms and spatial node snapping.

Implements from scratch using standard Python data structures (deque, heapq):
- snap_to_nearest_node(lat, lon) via Haversine distance
- bfs(start, goal): unweighted shortest path (minimum number of road segments)
- dijkstra(start, goal): weighted shortest path in meters
- astar(start, goal): A* search with admissible/consistent Haversine heuristic
- greedy_best_first(start, goal): heuristic-only best-first search for comparison
"""

from __future__ import annotations

import heapq
import json
import math
import sqlite3
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from geo import haversine_m

HeuristicFn = Callable[[int, int], float]


@dataclass(frozen=True)
class SnapResult:
    node_id: int
    node_lat: float
    node_lon: float
    click_lat: float
    click_lon: float
    distance_m: float


@dataclass
class RouteResult:
    algorithm: str
    found: bool
    start_node: int
    goal_node: int
    path: List[int] = field(default_factory=list)
    edges: List[Dict[str, Any]] = field(default_factory=list)
    total_length_m: Optional[float] = None
    segment_count: int = 0
    visited_count: int = 0
    generated_count: int = 0
    visited_order: List[int] = field(default_factory=list)
    elapsed_ms: float = 0.0

    def to_dict(self, include_visited_order: bool = True) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "algorithm": self.algorithm,
            "found": self.found,
            "start_node": self.start_node,
            "goal_node": self.goal_node,
            "path": self.path,
            "total_length_m": round(self.total_length_m, 3)
            if self.total_length_m is not None
            else None,
            "segment_count": self.segment_count,
            "visited_count": self.visited_count,
            "generated_count": self.generated_count,
            "elapsed_ms": round(self.elapsed_ms, 4),
            "edges": self.edges,
            "instructions": summarize_route_segments(self.edges),
        }
        if include_visited_order:
            payload["visited_order"] = self.visited_order
        return payload


def summarize_route_segments(edges: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Group consecutive directed edges sharing the same street name for readable guidance."""
    if not edges:
        return []
    steps: List[Dict[str, Any]] = []
    for edge in edges:
        street = edge.get("name") or f"Đoạn đường ({edge.get('highway', 'road')})"
        hw = edge.get("highway", "")
        is_ow = int(edge.get("is_oneway", 0))
        length_m = float(edge["length_m"])
        if steps and steps[-1]["street"] == street and steps[-1]["is_oneway"] == is_ow:
            steps[-1]["length_m"] = round(steps[-1]["length_m"] + length_m, 2)
            steps[-1]["segment_count"] += 1
            steps[-1]["to_node"] = edge["to_node"]
        else:
            steps.append(
                {
                    "street": street,
                    "highway": hw,
                    "is_oneway": is_ow,
                    "from_node": edge["from_node"],
                    "to_node": edge["to_node"],
                    "segment_count": 1,
                    "length_m": round(length_m, 2),
                }
            )
    return steps


class RoadGraph:
    """In-memory directed road graph backed by SQLite or explicit node/edge collections."""

    def __init__(
        self,
        nodes: Dict[int, Dict[str, Any]],
        edges: List[Dict[str, Any]],
    ) -> None:
        self.nodes: Dict[int, Dict[str, Any]] = nodes
        self.edges: List[Dict[str, Any]] = edges
        self.adj: Dict[int, List[Dict[str, Any]]] = {nid: [] for nid in nodes}
        self.edge_by_pair: Dict[Tuple[int, int], Dict[str, Any]] = {}

        for edge in edges:
            u = int(edge["from_node"])
            v = int(edge["to_node"])
            self.adj.setdefault(u, []).append(edge)
            self.edge_by_pair[(u, v)] = edge

        # Deterministic adjacency ordering by target node_id
        for u in self.adj:
            self.adj[u].sort(key=lambda e: int(e["to_node"]))

        # Precompute flat arrays for fast snapping and heuristic calls
        self._node_coords: List[Tuple[int, float, float]] = [
            (nid, float(info["lat"]), float(info["lon"]))
            for nid, info in sorted(nodes.items())
        ]

    @classmethod
    def from_sqlite(cls, db_path: Path | str) -> "RoadGraph":
        """Load normalized Way/Node/Edge graph from epu_routing.db."""
        conn = sqlite3.connect(str(db_path))
        try:
            node_rows = conn.execute(
                """
                SELECT node_id, lat, lon, utm_easting, utm_northing,
                       vn2000_x, vn2000_y, in_degree, out_degree, scc_id, in_bbox
                FROM Node
                ORDER BY node_id
                """
            ).fetchall()
            nodes: Dict[int, Dict[str, Any]] = {}
            for r in node_rows:
                nodes[int(r[0])] = {
                    "node_id": int(r[0]),
                    "lat": float(r[1]),
                    "lon": float(r[2]),
                    "utm_easting": float(r[3]),
                    "utm_northing": float(r[4]),
                    "vn2000_x": float(r[5]),
                    "vn2000_y": float(r[6]),
                    "in_degree": int(r[7]),
                    "out_degree": int(r[8]),
                    "scc_id": int(r[9]),
                    "in_bbox": int(r[10]),
                }

            edge_rows = conn.execute(
                """
                SELECT e.edge_id, e.from_node, e.to_node, e.way_id,
                       w.name, w.highway, e.length_m, e.vincenty_m,
                       e.utm_m, e.vn2000_m, e.is_oneway, e.geometry_json
                FROM Edge e
                JOIN Way w ON e.way_id = w.way_id
                ORDER BY e.edge_id
                """
            ).fetchall()
            edges: List[Dict[str, Any]] = []
            for r in edge_rows:
                edges.append(
                    {
                        "edge_id": int(r[0]),
                        "from_node": int(r[1]),
                        "to_node": int(r[2]),
                        "way_id": int(r[3]),
                        "name": r[4] or "",
                        "highway": r[5],
                        "length_m": float(r[6]),
                        "vincenty_m": float(r[7]),
                        "utm_m": float(r[8]),
                        "vn2000_m": float(r[9]),
                        "is_oneway": int(r[10]),
                        "geometry": json.loads(r[11]),
                    }
                )
        finally:
            conn.close()
        return cls(nodes=nodes, edges=edges)

    @classmethod
    def from_data(
        cls,
        nodes: Iterable[Tuple[int, float, float]],
        edges: Iterable[Tuple[int, int, float, str]],
    ) -> "RoadGraph":
        """Build a lightweight graph in memory (useful for unit tests and toy examples)."""
        node_dict: Dict[int, Dict[str, Any]] = {}
        for nid, lat, lon in nodes:
            node_dict[int(nid)] = {
                "node_id": int(nid),
                "lat": float(lat),
                "lon": float(lon),
                "in_degree": 0,
                "out_degree": 0,
                "scc_id": 0,
                "in_bbox": 1,
            }
        edge_list: List[Dict[str, Any]] = []
        for idx, (u, v, w, name) in enumerate(edges, start=1):
            u, v = int(u), int(v)
            node_dict[u]["out_degree"] += 1
            node_dict[v]["in_degree"] += 1
            edge_list.append(
                {
                    "edge_id": idx,
                    "from_node": u,
                    "to_node": v,
                    "way_id": idx,
                    "name": name,
                    "highway": "road",
                    "length_m": float(w),
                    "is_oneway": 1,
                    "geometry": [
                        [node_dict[u]["lat"], node_dict[u]["lon"]],
                        [node_dict[v]["lat"], node_dict[v]["lon"]],
                    ],
                }
            )
        return cls(nodes=node_dict, edges=edge_list)

    def _validate_endpoints(self, start: int, goal: int) -> None:
        if start not in self.nodes:
            raise KeyError(f"Start node {start} does not exist in graph.")
        if goal not in self.nodes:
            raise KeyError(f"Goal node {goal} does not exist in graph.")

    def snap_to_nearest_node(self, lat: float, lon: float) -> SnapResult:
        """Snap arbitrary (lat, lon) coordinates to the nearest graph node via Haversine."""
        best_id = -1
        best_lat = 0.0
        best_lon = 0.0
        best_dist = math.inf
        for nid, n_lat, n_lon in self._node_coords:
            d = haversine_m(lat, lon, n_lat, n_lon)
            if d < best_dist:
                best_dist = d
                best_id = nid
                best_lat = n_lat
                best_lon = n_lon
        return SnapResult(
            node_id=best_id,
            node_lat=best_lat,
            node_lon=best_lon,
            click_lat=float(lat),
            click_lon=float(lon),
            distance_m=best_dist,
        )

    def haversine_heuristic(self, u: int, goal: int) -> float:
        """Admissible & consistent spherical straight-line distance from u to goal."""
        nu = self.nodes[u]
        ng = self.nodes[goal]
        return haversine_m(nu["lat"], nu["lon"], ng["lat"], ng["lon"])

    @staticmethod
    def _reconstruct_path(
        start: int,
        goal: int,
        parent_edge: Dict[int, Dict[str, Any]],
    ) -> Tuple[List[int], List[Dict[str, Any]], float]:
        path: List[int] = [goal]
        edges: List[Dict[str, Any]] = []
        curr = goal
        while curr != start:
            edge = parent_edge[curr]
            edges.append(edge)
            curr = int(edge["from_node"])
            path.append(curr)
        path.reverse()
        edges.reverse()
        total_m = sum(float(e["length_m"]) for e in edges)
        return path, edges, total_m

    def bfs(self, start: int, goal: int) -> RouteResult:
        """Unweighted Breadth-First Search minimizing the number of segments/edges."""
        self._validate_endpoints(start, goal)
        t0 = time.perf_counter_ns()

        if start == goal:
            elapsed = (time.perf_counter_ns() - t0) / 1_000_000.0
            return RouteResult(
                algorithm="bfs",
                found=True,
                start_node=start,
                goal_node=goal,
                path=[start],
                edges=[],
                total_length_m=0.0,
                segment_count=0,
                visited_count=1,
                generated_count=1,
                visited_order=[start],
                elapsed_ms=elapsed,
            )

        queue: deque[int] = deque([start])
        discovered = {start}
        parent_edge: Dict[int, Dict[str, Any]] = {}
        visited_order: List[int] = []
        found = False

        while queue:
            u = queue.popleft()
            visited_order.append(u)
            if u == goal:
                found = True
                break
            for edge in self.adj[u]:
                v = int(edge["to_node"])
                if v not in discovered:
                    discovered.add(v)
                    parent_edge[v] = edge
                    queue.append(v)

        elapsed = (time.perf_counter_ns() - t0) / 1_000_000.0
        if not found:
            return RouteResult(
                algorithm="bfs",
                found=False,
                start_node=start,
                goal_node=goal,
                visited_count=len(visited_order),
                generated_count=len(discovered),
                visited_order=visited_order,
                elapsed_ms=elapsed,
            )

        path, edges, total_m = self._reconstruct_path(start, goal, parent_edge)
        return RouteResult(
            algorithm="bfs",
            found=True,
            start_node=start,
            goal_node=goal,
            path=path,
            edges=edges,
            total_length_m=total_m,
            segment_count=len(edges),
            visited_count=len(visited_order),
            generated_count=len(discovered),
            visited_order=visited_order,
            elapsed_ms=elapsed,
        )

    def dijkstra(self, start: int, goal: int) -> RouteResult:
        """Dijkstra's shortest-path algorithm minimizing total metric length."""
        self._validate_endpoints(start, goal)
        t0 = time.perf_counter_ns()

        dist: Dict[int, float] = {start: 0.0}
        discovered = {start}
        closed = set()
        parent_edge: Dict[int, Dict[str, Any]] = {}
        visited_order: List[int] = []
        heap: List[Tuple[float, int]] = [(0.0, start)]
        found = False

        while heap:
            g_u, u = heapq.heappop(heap)
            if u in closed:
                continue
            closed.add(u)
            visited_order.append(u)
            if u == goal:
                found = True
                break
            for edge in self.adj[u]:
                v = int(edge["to_node"])
                if v in closed:
                    continue
                new_g = g_u + float(edge["length_m"])
                if new_g < dist.get(v, math.inf):
                    dist[v] = new_g
                    parent_edge[v] = edge
                    discovered.add(v)
                    heapq.heappush(heap, (new_g, v))

        elapsed = (time.perf_counter_ns() - t0) / 1_000_000.0
        if not found:
            return RouteResult(
                algorithm="dijkstra",
                found=False,
                start_node=start,
                goal_node=goal,
                visited_count=len(visited_order),
                generated_count=len(discovered),
                visited_order=visited_order,
                elapsed_ms=elapsed,
            )

        path, edges, total_m = self._reconstruct_path(start, goal, parent_edge)
        return RouteResult(
            algorithm="dijkstra",
            found=True,
            start_node=start,
            goal_node=goal,
            path=path,
            edges=edges,
            total_length_m=total_m,
            segment_count=len(edges),
            visited_count=len(visited_order),
            generated_count=len(discovered),
            visited_order=visited_order,
            elapsed_ms=elapsed,
        )

    def astar(
        self,
        start: int,
        goal: int,
        heuristic_fn: Optional[HeuristicFn] = None,
    ) -> RouteResult:
        """A* search minimizing total metric length with an admissible/consistent heuristic."""
        self._validate_endpoints(start, goal)
        h_fn = heuristic_fn or self.haversine_heuristic
        t0 = time.perf_counter_ns()

        h_start = h_fn(start, goal)
        g_score: Dict[int, float] = {start: 0.0}
        discovered = {start}
        closed = set()
        parent_edge: Dict[int, Dict[str, Any]] = {}
        visited_order: List[int] = []
        # Priority tuple: (f = g + h, h, node_id) so ties break toward nodes closer to goal
        heap: List[Tuple[float, float, int]] = [(h_start, h_start, start)]
        found = False

        while heap:
            _, _, u = heapq.heappop(heap)
            if u in closed:
                continue
            closed.add(u)
            visited_order.append(u)
            if u == goal:
                found = True
                break
            g_u = g_score[u]
            for edge in self.adj[u]:
                v = int(edge["to_node"])
                if v in closed:
                    continue
                new_g = g_u + float(edge["length_m"])
                if new_g < g_score.get(v, math.inf):
                    g_score[v] = new_g
                    parent_edge[v] = edge
                    discovered.add(v)
                    h_v = h_fn(v, goal)
                    heapq.heappush(heap, (new_g + h_v, h_v, v))

        elapsed = (time.perf_counter_ns() - t0) / 1_000_000.0
        if not found:
            return RouteResult(
                algorithm="astar",
                found=False,
                start_node=start,
                goal_node=goal,
                visited_count=len(visited_order),
                generated_count=len(discovered),
                visited_order=visited_order,
                elapsed_ms=elapsed,
            )

        path, edges, total_m = self._reconstruct_path(start, goal, parent_edge)
        return RouteResult(
            algorithm="astar",
            found=True,
            start_node=start,
            goal_node=goal,
            path=path,
            edges=edges,
            total_length_m=total_m,
            segment_count=len(edges),
            visited_count=len(visited_order),
            generated_count=len(discovered),
            visited_order=visited_order,
            elapsed_ms=elapsed,
        )

    def greedy_best_first(
        self,
        start: int,
        goal: int,
        heuristic_fn: Optional[HeuristicFn] = None,
    ) -> RouteResult:
        """Greedy Best-First Search ordering solely by h(u, goal) (not guaranteed optimal)."""
        self._validate_endpoints(start, goal)
        h_fn = heuristic_fn or self.haversine_heuristic
        t0 = time.perf_counter_ns()

        discovered = {start}
        visited_order: List[int] = []
        parent_edge: Dict[int, Dict[str, Any]] = {}
        heap: List[Tuple[float, int]] = [(h_fn(start, goal), start)]
        found = False

        while heap:
            _, u = heapq.heappop(heap)
            visited_order.append(u)
            if u == goal:
                found = True
                break
            for edge in self.adj[u]:
                v = int(edge["to_node"])
                if v not in discovered:
                    discovered.add(v)
                    parent_edge[v] = edge
                    heapq.heappush(heap, (h_fn(v, goal), v))

        elapsed = (time.perf_counter_ns() - t0) / 1_000_000.0
        if not found:
            return RouteResult(
                algorithm="greedy",
                found=False,
                start_node=start,
                goal_node=goal,
                visited_count=len(visited_order),
                generated_count=len(discovered),
                visited_order=visited_order,
                elapsed_ms=elapsed,
            )

        path, edges, total_m = self._reconstruct_path(start, goal, parent_edge)
        return RouteResult(
            algorithm="greedy",
            found=True,
            start_node=start,
            goal_node=goal,
            path=path,
            edges=edges,
            total_length_m=total_m,
            segment_count=len(edges),
            visited_count=len(visited_order),
            generated_count=len(discovered),
            visited_order=visited_order,
            elapsed_ms=elapsed,
        )

    def run_algorithm(self, algo: str, start: int, goal: int) -> RouteResult:
        key = algo.strip().lower()
        if key == "bfs":
            return self.bfs(start, goal)
        if key == "dijkstra":
            return self.dijkstra(start, goal)
        if key in {"astar", "a*", "a_star"}:
            return self.astar(start, goal)
        if key == "greedy":
            return self.greedy_best_first(start, goal)
        raise ValueError(f"Unsupported routing algorithm: {algo!r}")
