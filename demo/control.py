"""Đối chứng mô hình có hướng, vô hướng (bỏ oneway) và tìm ví dụ BFS dài hơn tối ưu."""
from pathlib import Path
import json
import math
import networkx as nx

BASE = Path(__file__).resolve().parent


def load_net(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8").strip()
    if raw.startswith("window.NET="):
        raw = raw[len("window.NET="):]
    elif raw.startswith("window.NET ="):
        raw = raw[len("window.NET ="):]
    if raw.endswith(";"):
        raw = raw[:-1]
    return json.loads(raw)


def haversine_m(p1, p2) -> float:
    a, x = map(math.radians, p1)
    b, y = map(math.radians, p2)
    s = math.sin((x - y) / 2.0) ** 2 + math.cos(x) * math.cos(y) * math.sin((a - b) / 2.0) ** 2
    return 12742000.0 * math.asin(min(1.0, math.sqrt(s)))


def build_multidigraph(net: dict) -> nx.MultiDiGraph:
    g = nx.MultiDiGraph()
    nodes = net["nodes"]
    for i, j, name, one in net["edges"]:
        w = haversine_m(nodes[i], nodes[j])
        g.add_edge(i, j, weight=w, name=name)
        if not one:
            g.add_edge(j, i, weight=w, name=name)
    return g


def main() -> None:
    net = load_net(BASE / "data.js")
    g = build_multidigraph(net)
    # Collapse to simple graph keeping minimum weight for undirected comparison
    sg = nx.DiGraph()
    for u, v, d in g.edges(data=True):
        if not sg.has_edge(u, v) or d["weight"] < sg[u][v]["weight"]:
            sg.add_edge(u, v, weight=d["weight"])
    ug = sg.to_undirected()

    for i, j in [(232, 404), (404, 232), (0, 1), (1, 0), (0, 2), (8, 430)]:
        ud = nx.shortest_path_length(ug, i, j, weight="weight")
        if nx.has_path(sg, i, j):
            bfs_p = nx.single_source_shortest_path(sg, i)[j]
            dj_p = nx.dijkstra_path(sg, i, j, weight="weight")
            print(
                f"{i}->{j} | undir={ud:.2f} m | bfs={len(bfs_p)-1} cung ({nx.path_weight(sg, bfs_p, 'weight'):.2f} m) "
                f"| opt={len(dj_p)-1} cung ({nx.path_weight(sg, dj_p, 'weight'):.2f} m)"
            )
        else:
            print(f"{i}->{j} | undir={ud:.2f} m | directed=Không có tuyến")

    for i in sg:
        for j, bfs_p in nx.single_source_shortest_path(sg, i).items():
            if len(bfs_p) > 8:
                continue
            dj_p = nx.dijkstra_path(sg, i, j, weight="weight")
            bw = nx.path_weight(sg, bfs_p, "weight")
            dw = nx.path_weight(sg, dj_p, "weight")
            if len(dj_p) > len(bfs_p) and bw > 1.4 * dw:
                print(f"Ví dụ BFS dài hơn tối ưu: {bfs_p} ({bw:.2f} m) vs {dj_p} ({dw:.2f} m)")
                return


if __name__ == "__main__":
    main()
