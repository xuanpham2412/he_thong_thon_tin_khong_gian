"""Thống kê phân nhóm kết quả đối chiếu toàn mạng từ demo/all.csv."""
from pathlib import Path
import csv
import statistics as st

BASE = Path(__file__).resolve().parent


def main() -> None:
    with open(BASE / "all.csv", encoding="utf-8-sig", newline="") as f:
        rows = [
            (float(z) if z != "" else None, int(a), int(b))
            for i, j, z, a, b in list(csv.reader(f))[1:]
            if i != j
        ]

    buckets = [
        ("0–<500 m", 0, 500),
        ("500–<1000 m", 500, 1000),
        ("1000–<1500 m", 1000, 1500),
        (">=1500 m", 1500, 1e9),
        ("Có tuyến (tổng)", 0, 1e9),
        ("Không có tuyến", -1, 0),
    ]
    for label, lo, hi in buckets:
        vals = [(a, b) for z, a, b in rows if lo <= (z if z is not None else -1) < hi]
        if not vals:
            print(f"{label}: 0")
            continue
        x, y = zip(*vals)
        pct = 100.0 * (1.0 - sum(y) / sum(x)) if sum(x) else 0.0
        print(
            f"{label:16s} | n={len(vals):6d} | A*<D={sum(a > b for a, b in vals):6d} "
            f"| A*=D={sum(a == b for a, b in vals):5d} | A*>D={sum(a < b for a, b in vals)} "
            f"| meanD={st.mean(x):6.2f} | meanA*={st.mean(y):6.2f} "
            f"| medD={st.median(x):5.1f} | medA*={st.median(y):5.1f} | red={pct:5.2f}%"
        )


if __name__ == "__main__":
    main()
