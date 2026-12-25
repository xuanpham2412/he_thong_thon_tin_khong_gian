"""Kiểm tra nhanh 6 ca cơ bản + 531 lượt truy vấn bằng Playwright (Chrome ngoại tuyến)."""
import csv
import math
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
        p = b.new_page(viewport={"width": 1440, "height": 900}, offline=True)
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto((BASE / "index.html").resolve().as_uri(), wait_until="load")
        net = p.evaluate("NET")
        pts = net["nodes"]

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

        r = p.evaluate("run()")
        s, t = r["s"], r["t"]
        print("Default run:", r)
        p.wait_for_timeout(400)
        p.screenshot(path=str(BASE / "capture.png"), full_page=False)

        d = dict(nx.all_pairs_dijkstra_path_length(sg))
        u, v = max(
            ((i, j) for i, j in sg.edges if i in d[j] and sph_dist(pts[i], pts[j]) > 40),
            key=lambda z: d[z[1]][z[0]] - sph_dist(pts[z[0]], pts[z[1]]),
        )
        pairs = [
            [s, t], [t, s], [u, v], [v, u], [s, s],
            next([i, j] for i in sg for j in sg if j not in d[i]),
        ]
        pairs.extend([[i, (i * 37 + 11) % len(pts)] for i in range(len(pts))])

        res = p.evaluate(
            "pairs => pairs.map(([i, j]) => [solve(i, j, false), solve(i, j, true)])",
            pairs,
        )
        rows = []
        for (i, j), (a, h) in zip(pairs, res):
            ref = d[i].get(j)
            for label, x in (("DJ", a), ("A*", h)):
                path = x["path"]
                assert len(x["order"]) == x["count"] == len(set(x["order"])), f"{label} order mismatch {i}->{j}"
                if ref is None:
                    assert not path and x["distance"] in (None, float("inf")), f"{label} should be unreachable {i}->{j}"
                else:
                    assert path[0] == i and path[-1] == j and x["order"][-1] == j
                    assert abs(x["distance"] - ref) < 1e-5, f"{label} dist {x['distance']} != {ref}"
                    w_sum = sum(min(ed["weight"] for ed in g[m][k].values()) for m, k in zip(path, path[1:]))
                    assert abs(w_sum - ref) < 1e-5
            rows.append([i, j, round(sph_dist(pts[i], pts[j]), 2), round(ref, 2) if ref is not None else "-", a["count"], h["count"]])

        assert not errors, f"Page errors detected: {errors}"
        with open(BASE / "test.csv", "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["A", "B", "Truc tiep m", "NetworkX m", "Dijkstra nodes", "A* nodes"])
            w.writerows(rows)
        print(f"OK! Verified {len(pairs)} queries (0 errors). Top 6:", rows[:6])
        b.close()


if __name__ == "__main__":
    main()
