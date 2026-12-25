"""Kiểm chứng vét cạn toàn bộ N×N cặp điểm trên trình duyệt Chrome ngoại tuyến so với NetworkX."""
import csv
import math
import platform
from pathlib import Path
import networkx as nx
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parent
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def sph_dist(p1, p2) -> float:
    a, x = map(math.radians, p1)
    c, y = map(math.radians, p2)
    return 6371000.0 * math.atan2(
        math.hypot(
            math.cos(y) * math.sin(c - a),
            math.cos(x) * math.sin(y) - math.sin(x) * math.cos(y) * math.cos(c - a),
        ),
        math.sin(x) * math.sin(y) + math.cos(x) * math.cos(y) * math.cos(c - a),
    )


def main() -> None:
    errors: list[str] = []
    with sync_playwright() as pw:
        launch_kw = {"headless": True}
        if Path(CHROME_PATH).exists():
            launch_kw["executable_path"] = CHROME_PATH
        else:
            launch_kw["channel"] = "chrome"
        b = pw.chromium.launch(**launch_kw)
        p = b.new_page(offline=True)
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto((BASE / "index.html").resolve().as_uri(), wait_until="load")
        net = p.evaluate("NET")
        pts = net["nodes"]
        print(f"Python {platform.python_version()} | NetworkX {nx.__version__} | Chromium {b.version}")

        g = nx.MultiDiGraph()
        for i, j, name, one in net["edges"]:
            w = sph_dist(pts[i], pts[j])
            g.add_edge(i, j, weight=w, name=name)
            if not one:
                g.add_edge(j, i, weight=w, name=name)
        sg = nx.DiGraph()
        for u, v, d in g.edges(data=True):
            if not sg.has_edge(u, v) or d["weight"] < sg[u][v]["weight"]:
                sg.add_edge(u, v, weight=d["weight"])

        sccs = sorted((len(c) for c in nx.strongly_connected_components(sg)), reverse=True)
        print(f"Nodes={len(sg)}, DirectedArcs={g.size()}, TopSCC={sccs[:6]}, WCC={nx.number_weakly_connected_components(sg)}")

        with open(BASE / "all.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["A", "B", "NetworkX_m", "Dijkstra_nodes", "Astar_nodes"])
            for i in range(len(pts)):
                d = nx.single_source_dijkstra_path_length(sg, i)
                reach_cnt = len(d)
                rows = p.evaluate(
                    """({i, reach}) => N.map((_, j) => [false, true].map(flag => {
                        const r = solve(i, j, flag), v = r.path;
                        if (r.order.length !== r.count || new Set(r.order).size !== r.count)
                            throw Error('order');
                        if (i === j && (v.length !== 1 || r.distance !== 0 || r.count !== 1))
                            throw Error('same');
                        if (!v.length) {
                            if (r.distance !== Infinity || r.count !== reach)
                                throw Error('unreachable');
                        } else {
                            if (v[0] !== i || v.at(-1) !== j || r.order.at(-1) !== j)
                                throw Error('ends');
                            const sumW = v.slice(1).reduce((s, u, k) => {
                                const cands = G[v[k]].filter(x => x[0] === u).map(x => x[1]);
                                return s + Math.min(...cands);
                            }, 0);
                            if (Math.abs(sumW - r.distance) > 1e-5)
                                throw Error('path');
                        }
                        return [r.distance, r.count];
                    }))""",
                    {"i": i, "reach": reach_cnt},
                )
                for j, ((a, x), (h, y)) in enumerate(rows):
                    if j in d:
                        assert max(abs(a - d[j]), abs(h - d[j])) < 1e-5, f"Mismatch {i}->{j}"
                    else:
                        assert a in (None, float("inf")) and h in (None, float("inf")), f"Unreachable mismatch {i}->{j}"
                    w.writerow([i, j, round(d[j], 6) if j in d else "", x, y])
        assert not errors, f"Page errors: {errors}"
        print("OK! Exhaustive check passed:", len(pts) * len(pts), "pairs.")
        b.close()


if __name__ == "__main__":
    main()
