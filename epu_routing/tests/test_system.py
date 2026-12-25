"""Comprehensive unit and integration tests for the EPU OSM routing system."""

from __future__ import annotations

import csv
import json
import random
import sqlite3
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

import networkx as nx

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from algorithms import RoadGraph
from experiments import run_toy_6node_verification
from geo import (
    bbox_area_km2,
    haversine_m,
    latlon_to_utm48n,
    latlon_to_vn2000_hn,
    planar_distance_m,
    vincenty_m,
)
from preprocess import classify_way, normalize_oneway, run_preprocess
from server import create_server


class TestGeo(unittest.TestCase):
    def test_haversine_and_vincenty_consistency(self) -> None:
        p1 = (21.046711, 105.785166)
        p2 = (21.050171, 105.788260)
        self.assertEqual(haversine_m(*p1, *p1), 0.0)
        self.assertEqual(vincenty_m(*p1, *p1), 0.0)

        d_hav = haversine_m(*p1, *p2)
        d_vin = vincenty_m(*p1, *p2)
        self.assertAlmostEqual(d_hav, haversine_m(*p2, *p1), places=9)
        self.assertAlmostEqual(d_vin, vincenty_m(*p2, *p1), places=9)
        self.assertLess(abs(d_hav - d_vin) / d_vin, 0.005)

    def test_projections_preserve_local_scale(self) -> None:
        p1 = (21.046711, 105.785166)
        p2 = (21.045242, 105.794192)
        d_vin = vincenty_m(*p1, *p2)
        d_utm = planar_distance_m(*latlon_to_utm48n(*p1), *latlon_to_utm48n(*p2))
        d_vn2k = planar_distance_m(*latlon_to_vn2000_hn(*p1), *latlon_to_vn2000_hn(*p2))
        self.assertLess(abs(d_utm - d_vin) / d_vin, 0.001)
        self.assertLess(abs(d_vn2k - d_vin) / d_vin, 0.0005)
        self.assertGreater(bbox_area_km2(21.041, 105.781, 21.051, 105.794), 1.4)


class TestPreprocessSynthetic(unittest.TestCase):
    def test_filter_oneway_split_and_wcc(self) -> None:
        self.assertTrue(classify_way({"highway": "primary"})[0])
        self.assertTrue(classify_way({"highway": "service", "name": "Ngõ 106"})[0])
        self.assertFalse(classify_way({"highway": "service"})[0])
        self.assertFalse(classify_way({"highway": "service", "name": "X", "access": "private"})[0])
        self.assertFalse(classify_way({"highway": "motorway"})[0])
        self.assertFalse(classify_way({"highway": "footway"})[0])
        self.assertFalse(classify_way({"highway": "construction"})[0])

        self.assertEqual(normalize_oneway({"oneway": "yes"}), "yes")
        self.assertEqual(normalize_oneway({"oneway": "1"}), "yes")
        self.assertEqual(normalize_oneway({"oneway": "true"}), "yes")
        self.assertEqual(normalize_oneway({"oneway": "-1"}), "-1")
        self.assertEqual(normalize_oneway({"oneway": "no"}), "no")

        # Synthetic OSM with oneway=-1, intersection split, bend point, private way & disconnected island
        osm_xml = """<?xml version="1.0" encoding="UTF-8"?>
        <osm version="0.6">
          <bounds minlat="21.040" minlon="105.780" maxlat="21.050" maxlon="105.790"/>
          <node id="1" lat="21.0450" lon="105.7820"/>
          <node id="2" lat="21.0455" lon="105.7830"/> <!-- bend point only on way 10 -->
          <node id="3" lat="21.0450" lon="105.7840"/> <!-- intersection between way 10 and 20 -->
          <node id="4" lat="21.0450" lon="105.7860"/>
          <node id="5" lat="21.0470" lon="105.7840"/>
          <!-- disconnected island -->
          <node id="6" lat="21.0490" lon="105.7890"/>
          <node id="7" lat="21.0495" lon="105.7895"/>

          <way id="10">
            <nd ref="1"/><nd ref="2"/><nd ref="3"/><nd ref="4"/>
            <tag k="highway" v="primary"/><tag k="name" v="Đường A"/><tag k="oneway" v="1"/>
          </way>
          <way id="20">
            <nd ref="3"/><nd ref="5"/>
            <tag k="highway" v="residential"/><tag k="name" v="Phố B"/><tag k="oneway" v="-1"/>
          </way>
          <way id="30">
            <nd ref="1"/><nd ref="5"/>
            <tag k="highway" v="service"/><tag k="name" v="Ngõ riêng"/><tag k="access" v="private"/>
          </way>
          <way id="40">
            <nd ref="6"/><nd ref="7"/>
            <tag k="highway" v="residential"/><tag k="name" v="Đoạn rời"/>
          </way>
        </osm>
        """
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            osm_file = tmp_dir / "sample.osm"
            db_file = tmp_dir / "sample.db"
            exp_dir = tmp_dir / "exports"
            osm_file.write_text(osm_xml, encoding="utf-8")

            stats = run_preprocess(osm_file, db_file, exp_dir, include_map_context=False)
            self.assertEqual(stats["components"]["wcc_count"], 2)
            self.assertEqual(stats["final_graph_wcc0"]["nodes"], 4)  # 1, 3, 4, 5 (node 2 is bend)
            self.assertEqual(stats["final_graph_wcc0"]["directed_edges"], 3)  # 1->3, 3->4, 5->3

            rg = RoadGraph.from_sqlite(db_file)
            # Way 10 segment 1->3 passes through bend node 2, so length > direct chord 1->3
            e13 = rg.edge_by_pair[(1, 3)]
            self.assertEqual(len(e13["geometry"]), 3)
            self.assertGreater(
                e13["length_m"],
                haversine_m(21.0450, 105.7820, 21.0450, 105.7840) + 10.0,
            )
            # Way 20 has oneway=-1, so directed edge must be 5 -> 3 (not 3 -> 5)
            self.assertIn((5, 3), rg.edge_by_pair)
            self.assertNotIn((3, 5), rg.edge_by_pair)
            # Way 30 (access=private) must be excluded
            self.assertNotIn((1, 5), rg.edge_by_pair)

            # Verify SQLite 3NF foreign key enforcement
            conn = sqlite3.connect(db_file)
            try:
                conn.execute("PRAGMA foreign_keys = ON;")
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(
                        "INSERT INTO Edge (from_node, to_node, way_id, length_m, vincenty_m, utm_m, vn2000_m, is_oneway, geometry_json) "
                        "VALUES (999999, 3, 10, 10.0, 10.0, 10.0, 10.0, 1, '[[0,0],[0,0]]')"
                    )
            finally:
                conn.close()


class TestRealDatabaseAndAlgorithms(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.db_path = ROOT_DIR / "epu_routing.db"
        cls.export_dir = ROOT_DIR / "exports"
        cls.rg = RoadGraph.from_sqlite(cls.db_path)

    def test_database_integrity_and_exports_match(self) -> None:
        conn = sqlite3.connect(self.db_path)
        try:
            self.assertEqual(conn.execute("PRAGMA integrity_check;").fetchone()[0], "ok")
            self.assertEqual(conn.execute("PRAGMA foreign_key_check;").fetchall(), [])
            n_nodes = conn.execute("SELECT COUNT(*) FROM Node;").fetchone()[0]
            n_edges = conn.execute("SELECT COUNT(*) FROM Edge;").fetchone()[0]
            n_ways = conn.execute("SELECT COUNT(*) FROM Way;").fetchone()[0]
        finally:
            conn.close()

        self.assertEqual(n_nodes, len(self.rg.nodes))
        self.assertEqual(n_edges, len(self.rg.edges))

        with (self.export_dir / "nodes.csv").open(encoding="utf-8") as f:
            self.assertEqual(sum(1 for _ in csv.reader(f)) - 1, n_nodes)
        with (self.export_dir / "edges.csv").open(encoding="utf-8") as f:
            self.assertEqual(sum(1 for _ in csv.reader(f)) - 1, n_edges)
        with (self.export_dir / "ways.csv").open(encoding="utf-8") as f:
            self.assertEqual(sum(1 for _ in csv.reader(f)) - 1, n_ways)

        graph_json = json.loads((self.export_dir / "graph.json").read_text(encoding="utf-8"))
        self.assertEqual(len(graph_json["nodes"]), n_nodes)
        self.assertEqual(len(graph_json["edges"]), n_edges)

    def test_toy_6node_matches_hand_calculation(self) -> None:
        toy = run_toy_6node_verification()
        self.assertTrue(toy["heuristic_consistent"])
        self.assertEqual(toy["results"]["bfs"]["total_length_m"], 670.0)
        self.assertEqual(toy["results"]["dijkstra"]["total_length_m"], 630.0)
        self.assertEqual(toy["results"]["astar"]["total_length_m"], 630.0)
        self.assertEqual(toy["results"]["astar_manhattan_suboptimal"]["total_length_m"], 670.0)
        self.assertEqual(toy["results"]["reverse_F_to_A"]["total_length_m"], 760.0)

    def test_snap_and_same_node(self) -> None:
        epu_node = 5698186533
        snap = self.rg.snap_to_nearest_node(21.046711, 105.785166)
        self.assertEqual(snap.node_id, epu_node)
        self.assertGreater(snap.distance_m, 10.0)
        self.assertLess(snap.distance_m, 100.0)

        for algo in ("bfs", "dijkstra", "astar"):
            res = self.rg.run_algorithm(algo, epu_node, epu_node)
            self.assertTrue(res.found)
            self.assertEqual(res.path, [epu_node])
            self.assertEqual(res.total_length_m, 0.0)
            self.assertEqual(res.segment_count, 0)

    def test_key_routing_scenarios(self) -> None:
        # Oneway asymmetry: EPU <-> Hanoi Tourism College
        fwd = self.rg.astar(5698186533, 11212782879)
        rev = self.rg.astar(11212782879, 5698186533)
        self.assertTrue(fwd.found and rev.found)
        self.assertLess(fwd.total_length_m, 200.0)
        self.assertGreater(rev.total_length_m, 900.0)

        # Unreachable directed pair in WCC-0
        unreach = self.rg.astar(11173536562, 5698186533)
        self.assertFalse(unreach.found)
        self.assertEqual(unreach.path, [])

        # BFS shorter segments, longer meters than Dijkstra/A*
        bfs_res = self.rg.bfs(5698186533, 1695508239)
        opt_res = self.rg.astar(5698186533, 1695508239)
        self.assertLess(bfs_res.segment_count, opt_res.segment_count)
        self.assertGreater(bfs_res.total_length_m, opt_res.total_length_m + 1000.0)

    def test_100_random_pairs_against_networkx(self) -> None:
        g_nx = nx.DiGraph()
        for e in self.rg.edges:
            g_nx.add_edge(e["from_node"], e["to_node"], weight=e["length_m"])
        rng = random.Random(42)
        nodes = sorted(self.rg.nodes.keys())
        checked = 0
        while checked < 100:
            u, v = rng.choice(nodes), rng.choice(nodes)
            if u == v or not nx.has_path(g_nx, u, v):
                continue
            nx_len = nx.dijkstra_path_length(g_nx, u, v, weight="weight")
            nx_hops = nx.shortest_path_length(g_nx, u, v)
            rd = self.rg.dijkstra(u, v)
            ra = self.rg.astar(u, v)
            rb = self.rg.bfs(u, v)
            self.assertLess(abs(rd.total_length_m - nx_len), 1e-9)
            self.assertLess(abs(ra.total_length_m - nx_len), 1e-9)
            self.assertEqual(rb.segment_count, nx_hops)
            checked += 1


class TestHTTPServerAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = create_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def test_api_endpoints(self) -> None:
        base = f"http://127.0.0.1:{self.port}"
        health = json.loads(urlopen(f"{base}/api/health").read().decode("utf-8"))
        self.assertEqual(health["status"], "ok")
        self.assertEqual(health["nodes"], 487)

        route = json.loads(
            urlopen(
                f"{base}/api/route?start_lat=21.046711&start_lon=105.785166&end_node=1745050334&algo=compare"
            ).read().decode("utf-8")
        )
        self.assertTrue(route["snap_start"]["snapped"])
        self.assertEqual(route["snap_start"]["node_id"], 5698186533)
        self.assertEqual(
            route["results"]["astar"]["total_length_m"],
            route["results"]["dijkstra"]["total_length_m"],
        )

        with self.assertRaises(HTTPError) as ctx:
            urlopen(f"{base}/api/route?start_node=5698186533")
        self.assertEqual(ctx.exception.code, 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)
